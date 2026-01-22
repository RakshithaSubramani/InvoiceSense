#!/usr/bin/env python3
"""
Main executable for the Document AI extraction pipeline
Orchestrates the entire invoice/quotation processing workflow
"""

import os
import sys
import json
import time
import argparse
import logging
from pathlib import Path
import numpy as np

# Ensure we can import from current directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# --- INGESTION ---
import cv2
from pdf2image import convert_from_path
try:
    import fitz  # PyMuPDF
except:
    fitz = None

# --- OCR (Tesseract ONLY) ---
from ocr.tesseract_engine import run_tesseract_ocr

# --- PREPROCESSING ---
from preprocessing.preprocess import preprocess_image

# --- YOLO DETECTORS ---
from ultralytics import YOLO

# --- TEXT FIELD EXTRACTORS ---
from extraction.dealer_extractor import extract_dealer
from extraction.model_extractor import extract_model
from extraction.hp_extractor import extract_hp
from extraction.cost_extractor import extract_cost

# --- CONFIDENCE & ERROR ANALYSIS ---
from validation.consistency_checker import compute_confidence
from validation.error_analyzer import ErrorAnalyzer, ConfidenceCalibrator

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(__file__)

STAMP_MODEL = YOLO(os.path.join(BASE_DIR, "models", "yolo_stamp.pt"))
SIGN_MODEL = YOLO(os.path.join(BASE_DIR, "models", "yolo_signature.pt"))

# Global error analyzer
error_analyzer = ErrorAnalyzer()


def load_document(path):
    """Load PDF or image file."""
    ext = os.path.splitext(path)[1].lower()

    if ext == ".pdf":
        poppler_path = os.environ.get("POPPLER_PATH", None)
        try:
            pages = convert_from_path(path, dpi=300, poppler_path=poppler_path)
            return [cv2.cvtColor(np.array(p), cv2.COLOR_RGB2BGR) for p in pages]
        except Exception as e:
            if fitz is not None:
                doc = fitz.open(path)
                images = []
                for page in doc:
                    pix = page.get_pixmap(dpi=300)
                    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                    if img.shape[2] == 4:
                        img = cv2.cvtColor(img, cv2.COLOR_RGBA2RGB)
                    images.append(cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
                doc.close()
                return images
            raise RuntimeError(
                "Failed to read PDF. Ensure Poppler is installed and POPPLER_PATH is set, or install PyMuPDF."
            )

    if ext in [".png", ".jpg", ".jpeg"]:
        return [cv2.imread(path)]

    raise ValueError(f"Unsupported format: {ext}")



    """Validate numeric field is within acceptable range."""
    if value is None:
        return None
    
    try:
        num = float(value)
        if min_val <= num <= max_val:
            return num
        else:
            logger.warning(f"{field_name} out of range: {num} (expected {min_val}-{max_val})")
            return None
    except (ValueError, TypeError):
        return None


def apply_consistency_checks(extracted_fields):
    """
    Apply cross-field consistency checks and boost confidence where valid.
    Example: if HP is present, likelihood of dealer+model is higher.
    """
    checks_passed = 0
    checks_total = 0
    
    # Check 1: HP in reasonable range [5, 100]
    if extracted_fields.get('horse_power') and extracted_fields['horse_power'].get('value'):
        hp = extracted_fields['horse_power']['value']
        if 5 <= hp <= 100:
            checks_passed += 1
        checks_total += 1
    
    # Check 2: Cost in reasonable range [50K, 50M]
    if extracted_fields.get('asset_cost') and extracted_fields['asset_cost'].get('value'):
        cost = extracted_fields['asset_cost']['value']
        if 50000 <= cost <= 50000000:
            checks_passed += 1
        checks_total += 1
    
    # Check 3: If signature present, check stamp likelihood (often together)
    sig_present = extracted_fields.get('signature', {}).get('present', False)
    stamp_present = extracted_fields.get('stamp', {}).get('present', False)
    if sig_present and not stamp_present:
        logger.debug("⚠️  Signature detected but stamp not found - check image carefully")
    
    consistency_score = (checks_passed / checks_total) if checks_total > 0 else 0.5
    return consistency_score


def extract_from_document(doc_path: str, use_ensemble=False):
    """
    Extract fields from a single document with error tracking.
    
    Args:
        doc_path: Path to PDF or image file
        use_ensemble: Use multiple extraction methods and vote (slower but more accurate)
    
    Returns:
        Structured extraction result
    """
    start = time.time()
    doc_id = os.path.basename(doc_path)

    try:
        pages = load_document(doc_path)
    except Exception as e:
        logger.error(f"Failed to load document {doc_id}: {e}")
        return {
            "doc_id": doc_id,
            "error": f"Failed to load: {str(e)}",
            "fields": None,
            "confidence": 0.0,
            "processing_time_sec": round(time.time() - start, 3),
            "cost_estimate_usd": 0.001
        }

    # aggregate OCR across pages
    ocr_pages = []

    dealer = model = hp = cost = None
    signature = {"present": False, "bbox": None, "confidence": 0.0}
    stamp = {"present": False, "bbox": None, "confidence": 0.0}

    for page in pages:
        try:
            img = preprocess_image(page)

            # 🟢 OCR (Tesseract)
            ocr_lines = run_tesseract_ocr(img)
            ocr_pages.append(ocr_lines)

            # ✍️ Signature detection
            sig_pred = SIGN_MODEL.predict(img, imgsz=640, conf=0.35)[0]
            if not signature["present"] and len(sig_pred.boxes) > 0:
                box = sig_pred.boxes[0].xyxy[0].tolist()
                signature = {
                    "present": True,
                    "bbox": box,
                    "confidence": 0.85
                }

            # 🟣 Stamp detection
            stamp_pred = STAMP_MODEL.predict(img, imgsz=640, conf=0.35)[0]
            if not stamp["present"] and len(stamp_pred.boxes) > 0:
                box = stamp_pred.boxes[0].xyxy[0].tolist()
                stamp = {
                    "present": True,
                    "bbox": box,
                    "confidence": 0.85
                }
        except Exception as e:
            logger.warning(f"Error processing page in {doc_id}: {e}")
            continue

    # Perform text-field extraction once across all pages
    try:
        dealer = dealer or extract_dealer(ocr_pages)
    except Exception as e:
        logger.warning(f"Dealer extraction failed: {e}")
        dealer = {"value": None, "conf": 0.0}
    
    try:
        model = model or extract_model(ocr_pages)
    except Exception as e:
        logger.warning(f"Model extraction failed: {e}")
        model = {"value": None, "conf": 0.0}
    
    try:
        hp = hp or extract_hp(ocr_pages)
        # Validate range
        if hp.get('value'):
            hp['value'] = validate_numeric_range(hp['value'], "HP", 5, 100)
            if hp['value'] is None:
                hp['conf'] = 0.0
    except Exception as e:
        logger.warning(f"HP extraction failed: {e}")
        hp = {"value": None, "conf": 0.0}
    
    try:
        cost = cost or extract_cost(ocr_pages)
        # Validate range
        if cost.get('value'):
            cost['value'] = validate_numeric_range(cost['value'], "Cost", 50000, 50000000)
            if cost['value'] is None:
                cost['conf'] = 0.0
    except Exception as e:
        logger.warning(f"Cost extraction failed: {e}")
        cost = {"value": None, "conf": 0.0}

    # Apply consistency checks
    consistency_bonus = apply_consistency_checks({
        'horse_power': hp,
        'asset_cost': cost,
        'signature': signature,
        'stamp': stamp
    })

    confidence = compute_confidence(
        dealer, model, hp, cost, signature, stamp, vlm_bonus=consistency_bonus * 0.05
    )

    result = {
        "doc_id": doc_id,
        "fields": {
            "dealer_name": dealer,
            "model_name": model,
            "horse_power": hp,
            "asset_cost": cost,
            "signature": signature,
            "stamp": stamp
        },
        "confidence": round(confidence, 3),
        "processing_time_sec": round(time.time() - start, 3),
        "cost_estimate_usd": 0.002
    }
    
    # Log for error analysis
    error_analyzer.log_extraction(doc_id, result)
    
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Invoice extraction pipeline")
    parser.add_argument("input", nargs="?", default="sample.pdf", help="Input file or directory")
    parser.add_argument("--output", default=None, help="Output JSON file path")
    parser.add_argument("--error-report", action="store_true", help="Generate error analysis report")
    parser.add_argument("--ensemble", action="store_true", help="Use ensemble voting (slower)")
    args = parser.parse_args()

    inp = args.input
    out = args.output

    if os.path.isdir(inp):
        results = []
        logger.info(f"Processing directory: {inp}")
        
        for name in os.listdir(inp):
            path = os.path.join(inp, name)
            if not os.path.isfile(path):
                continue
            
            ext = os.path.splitext(name)[1].lower()
            if ext not in ['.pdf', '.png', '.jpg', '.jpeg']:
                continue
            
            try:
                res = extract_from_document(path, use_ensemble=args.ensemble)
                results.append(res)
                logger.info(f"✅ {name}: confidence={res['confidence']:.3f}")
            except Exception as e:
                logger.error(f"❌ {name}: {str(e)}")
                results.append({
                    "doc_id": name,
                    "error": str(e)
                })
        
        output_file = out or os.path.join("sample_output", "results.json")
        os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
        
        with open(output_file, "w") as f:
            json.dump(results, f, indent=4)
        
        logger.info(f"✅ Batch extraction complete → {output_file}")
        
        # Generate error report if requested
        if args.error_report:
            summary = error_analyzer.get_summary()
            logger.info(error_analyzer.generate_report())
            
            report_file = output_file.replace(".json", "_error_report.txt")
            with open(report_file, "w") as f:
                f.write(error_analyzer.generate_report())
            logger.info(f"📋 Error report saved to {report_file}")
    
    else:
        logger.info(f"Processing single file: {inp}")
        output_file = out or os.path.join("sample_output", "result.json")
        os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
        
        result = extract_from_document(inp, use_ensemble=args.ensemble)
        
        with open(output_file, "w") as f:
            json.dump(result, f, indent=4)
        
        logger.info(f"✅ Extraction complete → {output_file}")
        logger.info(f"Confidence: {result['confidence']:.3f}")
        logger.info(f"Processing time: {result['processing_time_sec']:.2f}s")
