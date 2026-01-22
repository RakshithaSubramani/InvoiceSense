"""
Streamlit Web App for Document AI Invoice Extraction
Demo interface for processing and visualizing invoice field extraction
"""

import streamlit as st
import json
import os
import sys
from pathlib import Path
import tempfile
import time

# Add submission to path
sys.path.insert(0, str(Path(__file__).parent / 'submission'))

import cv2
import numpy as np
from PIL import Image, ImageDraw

# Import pipeline components
from submission.executable import DocumentAIPipeline

# Page configuration
st.set_page_config(
    page_title="Document AI - Invoice Extraction",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom styling
st.markdown("""
<style>
    .main {
        padding: 2rem;
    }
    .success-box {
        background-color: #d4edda;
        border: 2px solid #28a745;
        border-radius: 5px;
        padding: 1rem;
        margin: 1rem 0;
    }
    .warning-box {
        background-color: #fff3cd;
        border: 2px solid #ffc107;
        border-radius: 5px;
        padding: 1rem;
        margin: 1rem 0;
    }
    .error-box {
        background-color: #f8d7da;
        border: 2px solid #dc3545;
        border-radius: 5px;
        padding: 1rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Title
st.title("🏦 Intelligent Document AI")
st.write("**Invoice Field Extraction System**")

# Sidebar navigation
st.sidebar.header("Navigation")
page = st.sidebar.radio(
    "Select Page:",
    ["📤 Upload & Extract", "📊 Analysis Dashboard", "📖 Documentation"]
)

if page == "📤 Upload & Extract":
    st.header("📤 Invoice Upload & Extraction")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        uploaded_file = st.file_uploader(
            "Upload PDF or Image",
            type=["pdf", "jpg", "jpeg", "png"],
            help="Supported formats: PDF, JPG, PNG"
        )
    
    with col2:
        processing_type = st.radio(
            "Processing Type:",
            ["Single Document", "Batch Upload"],
            help="Process one file or multiple files"
        )
    
    # Single document processing
    if processing_type == "Single Document" and uploaded_file:
        st.info("Processing single document...")
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
            tmp.write(uploaded_file.getbuffer())
            tmp_path = tmp.name
        
        try:
            # Initialize pipeline
            pipeline = DocumentAIPipeline()
            
            # Process document
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            status_text.text("🔄 Processing document...")
            start_time = time.time()
            result = pipeline.process_document(tmp_path)
            process_time = time.time() - start_time
            progress_bar.progress(100)
            
            if "error" in result:
                st.error(f"❌ Processing Failed: {result['error']}")
            else:
                # Display results
                st.success("✅ Extraction Complete!")
                
                # Create tabs for different view types
                tab1, tab2, tab3, tab4 = st.tabs(
                    ["📋 Extracted Fields", "🖼️ Visualization", "📊 Confidence Scores", "📥 JSON Output"]
                )
                
                with tab1:
                    st.subheader("Extracted Fields")
                    
                    fields = result.get("fields", {})
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("#### Text Fields")
                        
                        dealer = fields.get("dealer_name", {})
                        st.write(f"**Dealer Name**: {dealer.get('value', 'N/A')}")
                        st.write(f"  Confidence: {dealer.get('conf', 0):.1%}")
                        
                        model = fields.get("model_name", {})
                        st.write(f"**Model Name**: {model.get('value', 'N/A')}")
                        st.write(f"  Confidence: {model.get('conf', 0):.1%}")
                    
                    with col2:
                        st.markdown("#### Numeric Fields")
                        
                        hp = fields.get("horse_power", {})
                        hp_val = hp.get('value')
                        hp_display = f"{hp_val} HP" if hp_val is not None else "None HP"
                        st.write(f"**Horse Power**: {hp_display}")
                        st.write(f"  Confidence: {hp.get('conf', 0):.1%}")
                        
                        cost = fields.get("asset_cost", {})
                        cost_val = cost.get('value')
                        cost_display = f"₹{cost_val:,}" if cost_val is not None else "N/A"
                        st.write(f"**Asset Cost**: {cost_display}")
                        st.write(f"  Confidence: {cost.get('conf', 0):.1%}")
                    
                    st.markdown("#### Vision Fields")
                    
                    sig_col, stamp_col = st.columns(2)
                    
                    with sig_col:
                        sig = fields.get("signature", {})
                        sig_status = "✅ Present" if sig.get("present") else "❌ Not Found"
                        st.write(f"**Signature**: {sig_status}")
                        if sig.get("bbox"):
                            st.write(f"  BBox: {sig.get('bbox')}")
                        st.write(f"  Confidence: {sig.get('conf', 0):.1%}")
                    
                    with stamp_col:
                        stamp = fields.get("stamp", {})
                        stamp_status = "✅ Present" if stamp.get("present") else "❌ Not Found"
                        st.write(f"**Stamp**: {stamp_status}")
                        if stamp.get("bbox"):
                            st.write(f"  BBox: {stamp.get('bbox')}")
                        st.write(f"  Confidence: {stamp.get('conf', 0):.1%}")
                
                with tab2:
                    st.subheader("Document Visualization")
                    
                    # Display document image with bounding boxes
                    try:
                        # Load image based on file type
                        if uploaded_file.type == "application/pdf":
                            # For PDF, convert to image using the pipeline's PDF loader
                            from submission.ingestion.pdf_loader import PDFLoader
                            pdf_loader = PDFLoader()
                            images = pdf_loader.load_pdf(tmp_path)
                            if images:
                                img = Image.fromarray(images[0])
                            else:
                                st.error("Could not load PDF as image")
                                img = None
                        else:
                            # For image files, load directly
                            img = Image.open(uploaded_file)
                        
                        if img:
                            # Draw bounding boxes if available
                            sig_bbox = fields.get("signature", {}).get("bbox")
                            stamp_bbox = fields.get("stamp", {}).get("bbox")
                            
                            if sig_bbox or stamp_bbox:
                                img_with_boxes = img.copy()
                                draw = ImageDraw.Draw(img_with_boxes, 'RGBA')
                                
                                # Draw signature bbox
                                if sig_bbox:
                                    x1, y1, x2, y2 = sig_bbox[0], sig_bbox[1], sig_bbox[2], sig_bbox[3]
                                    draw.rectangle([(x1, y1), (x2, y2)], outline=(0, 255, 0, 255), width=5)
                                    try:
                                        draw.text((x1, max(0, y1-15)), "Signature", fill=(0, 255, 0, 255))
                                    except:
                                        pass  # Skip text if encoding fails
                                
                                # Draw stamp bbox
                                if stamp_bbox:
                                    x1, y1, x2, y2 = stamp_bbox[0], stamp_bbox[1], stamp_bbox[2], stamp_bbox[3]
                                    draw.rectangle([(x1, y1), (x2, y2)], outline=(255, 0, 0, 255), width=5)
                                    try:
                                        draw.text((x1, max(0, y1-15)), "Stamp", fill=(255, 0, 0, 255))
                                    except:
                                        pass  # Skip text if encoding fails
                                
                                st.image(img_with_boxes, caption="Document with Detection Bounding Boxes", use_container_width=True)
                            else:
                                st.image(img, caption="Uploaded Document", use_container_width=True)
                    except Exception as e:
                        st.warning(f"Could not load visualization: {str(e)}")
                        st.info("PDF files are processed internally. Extraction results are available in other tabs.")
                
                with tab3:
                    st.subheader("Confidence Score Breakdown")
                    
                    # Overall confidence
                    overall_conf = result.get("confidence", 0)
                    st.metric("Document-Level Confidence", f"{overall_conf:.1%}")
                    
                    # Field confidences
                    st.markdown("#### Field-Level Scores")
                    
                    field_scores = {
                        "Dealer Name": fields.get("dealer_name", {}).get("conf", 0),
                        "Model Name": fields.get("model_name", {}).get("conf", 0),
                        "Horse Power": fields.get("horse_power", {}).get("conf", 0),
                        "Asset Cost": fields.get("asset_cost", {}).get("conf", 0),
                        "Signature": fields.get("signature", {}).get("conf", 0),
                        "Stamp": fields.get("stamp", {}).get("conf", 0),
                    }

                    # Normalize any scores mistakenly in 0-100 scale
                    def _normalize(v: float) -> float:
                        try:
                            return float(v) / 100.0 if float(v) > 1.0 else float(v)
                        except Exception:
                            return 0.0

                    for field_name, score in field_scores.items():
                        norm_score = _normalize(score)
                        col1, col2 = st.columns([3, 1])
                        with col1:
                            st.progress(norm_score)
                        with col2:
                            st.write(f"{norm_score:.1%}")
                    
                    # Processing metrics
                    st.markdown("#### Performance Metrics")
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Processing Time", f"{result.get('processing_time_sec', 0):.2f}s", help="Actual processing duration")
                    with col2:
                        st.metric("Cost Estimate", f"${result.get('cost_estimate_usd', 0):.4f}", help="Estimated per-document cost")
                    with col3:
                        st.metric("Document ID", result.get('doc_id', 'N/A')[:15])
                
                with tab4:
                    st.subheader("JSON Output")
                    st.json(result)
                    
                    # Download button
                    json_str = json.dumps(result, indent=2)
                    st.download_button(
                        label="📥 Download JSON",
                        data=json_str,
                        file_name=f"{result.get('doc_id', 'result')}.json",
                        mime="application/json"
                    )
        
        finally:
            os.unlink(tmp_path)

elif page == "📊 Analysis Dashboard":
    st.header("📊 Analysis Dashboard")
    
    st.info("Upload batch results JSON to view analytics and error patterns.")
    
    uploaded_results = st.file_uploader(
        "Upload Results JSON",
        type="json",
        help="Results.json from batch processing"
    )
    
    if uploaded_results:
        results = json.load(uploaded_results)
        
        if not isinstance(results, list):
            st.error("Invalid results format. Expected list of extraction results.")
        else:
            # Calculate statistics
            total_docs = len(results)
            successful = sum(1 for r in results if "error" not in r)
            failed = total_docs - successful
            
            # Confidence statistics
            confidences = [r.get("confidence", 0) for r in results if "error" not in r]
            avg_confidence = np.mean(confidences) if confidences else 0
            
            # Display metrics
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Documents", total_docs)
            with col2:
                st.metric("Successful", successful, f"{successful/total_docs:.1%}")
            with col3:
                st.metric("Failed", failed)
            with col4:
                st.metric("Avg Confidence", f"{avg_confidence:.1%}")
            
            # Error analysis
            if failed > 0:
                st.subheader("Error Analysis")
                
                error_types = {}
                for r in results:
                    if "error" in r:
                        error_types[r["error"]] = error_types.get(r["error"], 0) + 1
                
                # Display errors
                for error_type, count in sorted(error_types.items(), key=lambda x: -x[1]):
                    st.write(f"❌ {error_type}: {count} documents")
            
            # Field extraction rates
            st.subheader("Field Extraction Rates")
            
            field_rates = {}
            for field_name in ["dealer_name", "model_name", "horse_power", "asset_cost", "signature", "stamp"]:
                count = sum(1 for r in results if "error" not in r and r.get("fields", {}).get(field_name))
                field_rates[field_name.replace("_", " ").title()] = count / successful if successful > 0 else 0
            
            col1, col2, col3 = st.columns(3)
            for i, (field, rate) in enumerate(field_rates.items()):
                if i % 3 == 0:
                    col1.metric(field, f"{rate:.1%}")
                elif i % 3 == 1:
                    col2.metric(field, f"{rate:.1%}")
                else:
                    col3.metric(field, f"{rate:.1%}")

elif page == "📖 Documentation":
    st.header("📖 Documentation & Architecture")
    
    st.markdown("""
    ### System Architecture
    
    The extraction pipeline consists of 6 main stages:
    
    1. **Ingestion & Preprocessing**
       - Convert PDF to images (300 DPI)
       - Apply CLAHE, deskewing, denoising
       - Enhance contrast for OCR readability
    
    2. **Dual OCR Extraction**
       - Tesseract for numeric and handwritten text
       - PaddleOCR for multilingual support
       - Combine results using IoU-based fusion
    
    3. **Text Field Extraction**
       - Dealer Name: Fuzzy matching vs master list (≥90%)
       - Model Name: Exact matching vs asset master
       - Horse Power: Regex pattern + range validation
       - Asset Cost: Regex pattern + range validation
    
    4. **Vision Detection**
       - YOLOv8 detection for signatures and stamps
       - Bounding box extraction and IoU calculation
       - Confidence scoring for presence detection
    
    5. **Confidence Scoring**
       - Field-level scoring (OCR conf, extraction conf)
       - Cross-field consistency checks
       - Aggregate to document-level confidence
    
    6. **Output Generation**
       - Structured JSON with all extracted fields
       - Confidence scores per field
       - Processing metrics and cost estimation
    
    ### Performance Targets
    
    - **Document-Level Accuracy**: ≥95%
    - **Latency**: ≤3 seconds per document (CPU)
    - **Cost**: <$0.01 per document
    
    ### Input/Output Format
    
    **Input**: PDF or Image (JPG, PNG)
    
    **Output**:
    ```json
    {
      "doc_id": "invoice_001",
      "fields": {
        "dealer_name": {"value": "...", "conf": 0.9},
        "model_name": {"value": "...", "conf": 0.9},
        "horse_power": {"value": 50, "conf": 0.95},
        "asset_cost": {"value": 525000, "conf": 0.93},
        "signature": {"present": true, "bbox": [...], "confidence": 0.92},
        "stamp": {"present": true, "bbox": [...], "confidence": 0.88}
      },
      "confidence": 0.91,
      "processing_time_sec": 2.8,
      "cost_estimate_usd": 0.0015
    }
    ```
    """)

# Footer
st.markdown("---")
st.markdown("🏦 **Intelligent Document AI** | Designed for Scale & Cost-Efficiency")
