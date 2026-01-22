#!/usr/bin/env python3
"""
Main executable for the Document AI extraction pipeline
Orchestrates the entire invoice/quotation processing workflow
"""

import os
import sys
import json
import time
import logging
import argparse
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np

# Add submission to path for imports
sys.path.insert(0, str(Path(__file__).parent))

# Import all modules
from ingestion.pdf_loader import PDFLoader
from ocr.text_extractor import TextExtractor
from extraction.dealer_extractor import DealerExtractor
from extraction.model_extractor import ModelExtractor
from extraction.hp_extractor import HorsePowerExtractor
from extraction.cost_extractor import CostExtractor
from vision.signature_detector import SignatureDetector
from vision.stamp_detector import StampDetector
from utils.scoring import ConfidenceScorer

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DocumentAIPipeline:
    """Complete end-to-end document extraction pipeline"""
    
    def __init__(
        self,
        dealer_master: Optional[List[str]] = None,
        model_master: Optional[List[str]] = None,
        signature_model_path: Optional[str] = None,
        stamp_model_path: Optional[str] = None
    ):
        """
        Initialize the pipeline
        
        Args:
            dealer_master: List of valid dealer names
            model_master: List of valid model names
            signature_model_path: Path to trained signature detection model
            stamp_model_path: Path to trained stamp detection model
        """
        logger.info("Initializing Document AI Pipeline...")
        
        # Initialize components
        self.pdf_loader = PDFLoader(dpi=300)
        self.text_extractor = TextExtractor(
            use_paddle=False,  # Disable PaddleOCR on Windows due to OneDNN issues
            use_tesseract=True,
            languages=['eng']  # English only to avoid missing language data issues
        )
        self.dealer_extractor = DealerExtractor(
            dealer_master_list=dealer_master,
            fuzzy_threshold=90.0
        )
        self.model_extractor = ModelExtractor(
            model_master_list=model_master
        )
        self.hp_extractor = HorsePowerExtractor(
            min_hp=10.0,
            max_hp=150.0
        )
        self.cost_extractor = CostExtractor(
            min_cost=10000.0,
            max_cost=50000000.0
        )
        self.signature_detector = SignatureDetector(
            model_path=signature_model_path,
            confidence_threshold=0.4
        )
        self.stamp_detector = StampDetector(
            model_path=stamp_model_path,
            confidence_threshold=0.4
        )
        self.confidence_scorer = ConfidenceScorer()
        
        logger.info("Pipeline initialized successfully")
    
    def process_document(
        self,
        pdf_path: str,
        doc_id: Optional[str] = None,
        use_both_ocr: bool = False
    ) -> Dict:
        """
        Process a single invoice/quotation PDF
        
        Args:
            pdf_path: Path to PDF file
            doc_id: Document identifier (default: filename)
            use_both_ocr: Use both PaddleOCR and Tesseract for consistency
            
        Returns:
            Extracted data in required JSON format
        """
        start_time = time.time()
        
        # Generate doc_id if not provided
        if doc_id is None:
            doc_id = Path(pdf_path).stem
        
        logger.info(f"Processing document: {doc_id}")
        
        try:
            # Step 1: Convert PDF to images
            logger.info("Step 1: Converting PDF to images...")
            images = self.pdf_loader.load_pdf(pdf_path)
            
            if not images:
                raise ValueError("No images extracted from PDF")
            
            # Process first page (or combine multi-page if needed)
            image = images[0]
            logger.info(f"Processing image of size: {image.shape}")
            
            # Step 2: Extract text using OCR
            logger.info("Step 2: Performing OCR text extraction...")
            ocr_result = self.text_extractor.extract(
                image,
                use_both=use_both_ocr
            )
            
            ocr_detections = ocr_result['combined_results']
            ocr_confidence = ocr_result['ocr_confidence']
            
            logger.info(f"Extracted {len(ocr_detections)} text regions")
            
            # Step 3: Extract text fields
            logger.info("Step 3: Extracting dealer name...")
            dealer_result = self.dealer_extractor.extract(ocr_detections)
            
            logger.info("Step 4: Extracting model name...")
            model_result = self.model_extractor.extract(ocr_detections)
            
            logger.info("Step 5: Extracting horse power...")
            hp_result = self.hp_extractor.extract(ocr_detections)
            
            logger.info("Step 6: Extracting asset cost...")
            cost_result = self.cost_extractor.extract(ocr_detections)
            
            # Step 4: Detect signature and stamp
            logger.info("Step 7: Detecting signature...")
            signature_result = self.signature_detector.detect(image)
            
            logger.info("Step 8: Detecting stamp...")
            stamp_result = self.stamp_detector.detect(image)
            
            # Step 5: Calculate overall confidence
            field_confidences = {
                'dealer_name': dealer_result['confidence'],
                'model_name': model_result['confidence'],
                'horse_power': hp_result['confidence'],
                'asset_cost': cost_result['confidence'],
                'signature': signature_result['confidence'],
                'stamp': stamp_result['confidence']
            }
            
            overall_confidence = self.confidence_scorer.calculate_document_confidence(
                field_confidences
            )
            
            # Step 6: Calculate processing time
            processing_time = time.time() - start_time
            
            # Step 7: Estimate cost (placeholder - would be based on actual API usage)
            cost_estimate = self._estimate_cost(processing_time, len(ocr_detections))
            
            # Step 8: Build output JSON
            output = {
                "doc_id": doc_id,
                "fields": {
                    "dealer_name": {
                        "value": dealer_result['dealer_name'],
                        "conf": dealer_result['confidence']
                    },
                    "model_name": {
                        "value": model_result['model_name'],
                        "conf": model_result['confidence']
                    },
                    "horse_power": {
                        "value": hp_result['horse_power'],
                        "conf": hp_result['confidence']
                    },
                    "asset_cost": {
                        "value": cost_result['asset_cost'],
                        "conf": cost_result['confidence']
                    },
                    "signature": {
                        "present": signature_result['present'],
                        "bbox": signature_result['bbox'],
                        "conf": signature_result['confidence']
                    },
                    "stamp": {
                        "present": stamp_result['present'],
                        "bbox": stamp_result['bbox'],
                        "conf": stamp_result['confidence']
                    }
                },
                "confidence": round(overall_confidence, 2),
                "processing_time_sec": round(processing_time, 2),
                "cost_estimate_usd": round(cost_estimate, 6)
            }
            
            logger.info(f"Document processed successfully in {processing_time:.2f}s")
            logger.info(f"Overall confidence: {overall_confidence:.2f}")
            
            return output
            
        except Exception as e:
            logger.error(f"Error processing document: {e}", exc_info=True)
            
            # Return error structure
            processing_time = time.time() - start_time
            return {
                "doc_id": doc_id,
                "error": str(e),
                "fields": {
                    "dealer_name": {"value": None, "conf": 0.0},
                    "model_name": {"value": None, "conf": 0.0},
                    "horse_power": {"value": None, "conf": 0.0},
                    "asset_cost": {"value": None, "conf": 0.0},
                    "signature": {"present": False, "bbox": None, "conf": 0.0},
                    "stamp": {"present": False, "bbox": None, "conf": 0.0}
                },
                "confidence": 0.0,
                "processing_time_sec": round(processing_time, 2),
                "cost_estimate_usd": 0.0
            }
    
    def process_batch(
        self,
        pdf_directory: str,
        output_directory: str,
        pattern: str = "*.pdf"
    ) -> List[Dict]:
        """
        Process multiple PDF files
        
        Args:
            pdf_directory: Directory containing PDF files
            output_directory: Directory to save output JSON files
            pattern: File pattern to match (default: *.pdf)
            
        Returns:
            List of processing results
        """
        pdf_dir = Path(pdf_directory)
        output_dir = Path(output_directory)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Find all PDF files
        pdf_files = list(pdf_dir.glob(pattern))
        logger.info(f"Found {len(pdf_files)} PDF files to process")
        
        results = []
        
        for pdf_file in pdf_files:
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing: {pdf_file.name}")
            logger.info(f"{'='*60}")
            
            # Process document
            result = self.process_document(str(pdf_file))
            results.append(result)
            
            # Save individual result
            output_file = output_dir / f"{result['doc_id']}.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved result to: {output_file}")
        
        # Save batch summary
        summary_file = output_dir / "batch_summary.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump({
                'total_documents': len(results),
                'successful': sum(1 for r in results if 'error' not in r),
                'failed': sum(1 for r in results if 'error' in r),
                'average_confidence': np.mean([r['confidence'] for r in results]),
                'total_processing_time': sum(r['processing_time_sec'] for r in results),
                'results': results
            }, f, indent=2, ensure_ascii=False)
        
        logger.info(f"\nBatch processing complete. Summary saved to: {summary_file}")
        
        return results
    
    def _estimate_cost(
        self,
        processing_time: float,
        num_ocr_detections: int
    ) -> float:
        """
        Estimate processing cost (placeholder)
        
        Args:
            processing_time: Processing time in seconds
            num_ocr_detections: Number of OCR text detections
            
        Returns:
            Estimated cost in USD
        """
        # Cost factors (example):
        # - OCR: $0.001 per page
        # - Vision model inference: $0.001 per image
        # These are placeholder values
        
        ocr_cost = 0.001
        vision_cost = 0.001
        
        return ocr_cost + vision_cost


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Document AI Extraction Pipeline for Invoice/Quotation Processing'
    )
    parser.add_argument(
        'input',
        type=str,
        help='Path to PDF file or directory containing PDFs'
    )
    parser.add_argument(
        '-o', '--output',
        type=str,
        default='output',
        help='Output directory for results (default: output)'
    )
    parser.add_argument(
        '--batch',
        action='store_true',
        help='Process directory in batch mode'
    )
    parser.add_argument(
        '--both-ocr',
        action='store_true',
        help='Use both PaddleOCR and Tesseract for consistency'
    )
    parser.add_argument(
        '--dealer-master',
        type=str,
        help='Path to JSON file containing dealer master list'
    )
    parser.add_argument(
        '--model-master',
        type=str,
        help='Path to JSON file containing model master list'
    )
    parser.add_argument(
        '--signature-model',
        type=str,
        help='Path to trained signature detection model'
    )
    parser.add_argument(
        '--stamp-model',
        type=str,
        help='Path to trained stamp detection model'
    )
    
    args = parser.parse_args()
    
    # Load master lists if provided
    dealer_master = None
    if args.dealer_master:
        with open(args.dealer_master, 'r') as f:
            dealer_master = json.load(f)
    
    model_master = None
    if args.model_master:
        with open(args.model_master, 'r') as f:
            model_master = json.load(f)
    
    # Initialize pipeline
    pipeline = DocumentAIPipeline(
        dealer_master=dealer_master,
        model_master=model_master,
        signature_model_path=args.signature_model,
        stamp_model_path=args.stamp_model
    )
    
    # Process
    if args.batch:
        # Batch processing
        pipeline.process_batch(
            pdf_directory=args.input,
            output_directory=args.output
        )
    else:
        # Single file processing
        result = pipeline.process_document(
            pdf_path=args.input,
            use_both_ocr=args.both_ocr
        )
        
        # Save result
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / f"{result['doc_id']}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        
        # Print to console
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print(f"\nResult saved to: {output_file}")


if __name__ == "__main__":
    main()
