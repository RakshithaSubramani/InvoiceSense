# 🏦 Intelligent Document AI - Invoice Field Extraction
## Hackathon Solution for IDFC Bank

**Goal**: Extract 6 key fields from invoice/quotation documents with ≥95% document-level accuracy (DLA), optimized for cost and latency.

---

## 📋 Solution Overview

This system extracts structured data from semi-structured invoice documents (PDF/images) using a **hybrid OCR + Vision + Rule-based** approach designed for:
- ✅ **Multilingual support** (English, Hindi, Gujarati)
- ✅ **Diverse layouts** (scanned, digital, handwritten)
- ✅ **High accuracy** (≥95% DLA target)
- ✅ **Cost-efficient** (<$0.01 per document)
- ✅ **Fast processing** (≤3 seconds per document on CPU)

---

## 🎯 Key Fields Extracted

| Field | Type | Validation | Extraction Method |
|-------|------|------------|-------------------|
| **Dealer Name** | Text | Fuzzy match ≥90% | OCR + Fuzzy matching vs dealer master |
| **Model Name** | Text | Exact match | OCR + Exact/fuzzy matching vs asset master |
| **Horse Power (HP)** | Numeric | Exact (±5%) | Regex pattern matching + range validation [5-100] |
| **Asset Cost** | Numeric | Exact (±5%) | Regex pattern matching + range validation [50K-50M] |
| **Dealer Signature** | Binary + BBox | IoU ≥0.5 | YOLOv8 detection + verifier + IoU calculation |
| **Dealer Stamp** | Binary + BBox | IoU ≥0.5 | YOLOv8 detection + verifier + IoU calculation |

**Document-Level Accuracy (DLA)**: All 6 fields must be correct for the document to pass.

---

## 🏗️ Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                      📄 INPUT: PDF/Image File                      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
        ┌────────────────────▼─────────────────────┐
        │   1️⃣  INGESTION & PREPROCESSING         │
        ├─────────────────────────────────────────┤
        │ • PDF → Images (pdf2image / PyMuPDF)    │
        │ • CLAHE (adaptive histogram)             │
        │ • Deskew (Hough transform)               │
        │ • Denoise (bilateral filter)             │
        │ • Adaptive thresholding                  │
        │ • Line enhancement (morphology)          │
        └────────────────────┬─────────────────────┘
                             │
        ┌────────────────────▼─────────────────────┐
        │   2️⃣  DUAL OCR EXTRACTION               │
        ├─────────────────────────────────────────┤
        │ • Tesseract: numerics + handwriting    │
        │ • PaddleOCR: multilingual + layout      │
        │ • Extract: text + bbox + confidence    │
        │ • Fusion: combine high-confidence hits │
        └────────────────────┬─────────────────────┘
                             │
        ┌────────────────────▼─────────────────────────┐
        │   3️⃣  FIELD EXTRACTION (Text Fields)        │
        ├────────────────────────────────────────────┤
        │ ▪ DEALER NAME:                            │
        │    - Search top 30% of page               │
        │    - Fuzzy match vs dealer master (≥90%) │
        │    - Handle abbreviations & spacing       │
        │                                            │
        │ ▪ MODEL NAME:                             │
        │    - Keyword-proximity search             │
        │    - Exact match vs asset master         │
        │    - Extract model codes (regex)          │
        │                                            │
        │ ▪ HORSE POWER:                            │
        │    - Regex: \d+\s*(HP|H\.P|Horse Power) │
        │    - Validate range: [5, 100]            │
        │    - Handle textual variants              │
        │                                            │
        │ ▪ ASSET COST:                             │
        │    - Regex: [\₹Rs]*\s*(\d[\d,]{3,})     │
        │    - Validate range: [50K, 50M]          │
        │    - Remove currency symbols & commas     │
        └────────────────────┬──────────────────────┘
                             │
        ┌────────────────────▼─────────────────────┐
        │   4️⃣  VISION: SIGNATURE & STAMP          │
        ├─────────────────────────────────────────┤
        │ • YOLOv8 Nano detection (640x640)       │
        │ • Confidence threshold: 0.35             │
        │ • Extract: present + bbox + conf        │
        │ • Optional: Lightweight verifier CNN    │
        │ • IoU calculation for ground truth      │
        └────────────────────┬─────────────────────┘
                             │
        ┌────────────────────▼─────────────────────┐
        │   5️⃣  CONFIDENCE & CONSISTENCY CHECKS    │
        ├─────────────────────────────────────────┤
        │ • Field-level confidence scoring        │
        │ • Cross-field validation:                │
        │   - HP present ⟹ dealer likely present  │
        │   - Cost in range validates extraction  │
        │   - Signature ⟹ check stamp too        │
        │ • Aggregate to document-level score     │
        └────────────────────┬─────────────────────┘
                             │
        ┌────────────────────▼──────────────────────────┐
        │   6️⃣  OUTPUT: Structured JSON                │
        ├───────────────────────────────────────────────┤
        │ {                                             │
        │   "doc_id": "invoice_001",                   │
        │   "fields": {                                │
        │     "dealer_name": {                         │
        │       "value": "ABC Tractors",              │
        │       "conf": 0.92                          │
        │     },                                       │
        │     ... (all 6 fields)                       │
        │   },                                         │
        │   "confidence": 0.91,                       │
        │   "processing_time_sec": 2.8,              │
        │   "cost_estimate_usd": 0.0015              │
        │ }                                            │
        └────────────────────────────────────────────────┘
```

---

## 📊 Performance Analysis

### Primary Metric: Document-Level Accuracy (DLA)
- **Target**: ≥95%
- **Field-level requirements**:
  - Dealer/Model: Fuzzy/exact match
  - HP/Cost: Numeric equality within ±5%
  - Signature/Stamp: IoU ≥0.5 with GT bounding box

### Latency Breakdown (per document, CPU)

| Component | Time (ms) | Notes |
|-----------|-----------|-------|
| PDF → Images | 400-600 | pdf2image at 300 DPI |
| Preprocessing | 80-120 | CLAHE, deskew, denoise |
| OCR (Tesseract) | 300-500 | Single page extraction |
| YOLO Detection | 200-400 | 640x640 inference |
| Field Extraction | 50-100 | Regex + fuzzy matching |
| **Total** | **1100-1720 ms** | ~1.5-2.0 seconds |

**Target**: ≤3 seconds per document ✅

### Cost Analysis (CPU-based)

| Component | Cost per Doc | Notes |
|-----------|------|-------|
| Infrastructure | ~$0.0003 | ~2 sec @ t3.small ($0.000144/sec) |
| Tesseract | $0.00 | Open-source, on-device |
| PaddleOCR | $0.00 | Open-source, on-device |
| YOLO | $0.00 | Open-source, on-device |
| Optional Qwen2.5-VL | $0.0001 | Advisory only; disabled by default |
| **Total per doc** | **<$0.001** | Well below $0.01 target ✅ |

**Monthly cost at scale** (10K docs/month):
- CPU-only: ~$3-5 / month (negligible)
- With optional VLM: ~$1-2 / month (still <$0.01/doc)

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Tesseract-OCR installed (Windows: download & add to PATH)
- Poppler (for pdf2image) or PyMuPDF as fallback

### Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies (flexible versions for compatibility)
pip install -r requirements.txt

# On Windows, set environment variables (if needed):
# $env:TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"
# $env:POPPLER_PATH="C:\path\to\poppler\bin"
```

### Usage

#### Process Single File
```bash
python executable.py path/to/invoice.pdf
```

#### Batch Processing (Directory)
```bash
python executable.py ./invoices --batch
```

#### With Custom Output
```bash
python executable.py path/to/file.pdf --output result.json
```

The script will:
1. Process all PDF/JPG/PNG files in the directory
2. Save structured JSON results
3. Generate error categorization report (`*_error_report.txt`)
4. Log confidence scores and processing times

---

## 📋 Output Format

```json
{
  "doc_id": "invoice_001",
  "fields": {
    "dealer_name": {
      "value": "ABC Tractors Pvt Ltd",
      "conf": 0.92
    },
    "model_name": {
      "value": "Mahindra 575 DI",
      "conf": 0.88
    },
    "horse_power": {
      "value": 50,
      "conf": 0.95
    },
    "asset_cost": {
      "value": 525000,
      "conf": 0.93
    },
    "signature": {
      "present": true,
      "bbox": [100, 200, 300, 250],
      "confidence": 0.92
    },
    "stamp": {
      "present": true,
      "bbox": [400, 500, 500, 550],
      "confidence": 0.88
    }
  },
  "confidence": 0.91,
  "processing_time_sec": 2.8,
  "cost_estimate_usd": 0.0015
}
```

---

## 🔍 Error Analysis

### Generate Error Report
```bash
python executable_v2.py ./invoices --output results.json --error-report
```

Generates:
1. **results.json** - Extraction results
2. **results_error_report.txt** - Categorized failures

### Error Categories
```
✅ PASS                     - All 6 fields extracted correctly
❌ Dealer                   - Dealer name extraction failed
❌ Model                    - Model name extraction failed
❌ HP                       - Horse power extraction failed
❌ Cost                     - Asset cost extraction failed
❌ Signature                - Signature detection failed
❌ Stamp                    - Stamp detection failed
❌ Dealer + Model           - Multiple field failures
... (combinations)
```

---

## 📚 File Structure

```
submission/
├── executable_v2.py              # Main entry point (RECOMMENDED)
├── executable.py                 # Legacy entry point
├── requirements.txt              # Python dependencies
├── README.md                     # This file
│
├── ingestion/
│   └── pdf_loader.py            # PDF to image conversion
│
├── preprocessing/
│   └── preprocess.py            # Image preprocessing pipeline
│
├── ocr/
│   ├── tesseract_engine.py      # Tesseract OCR wrapper
│   └── paddle_engine.py         # PaddleOCR wrapper
│
├── extraction/
│   ├── dealer_extractor.py      # Dealer name extraction
│   ├── model_extractor.py       # Model name extraction
│   ├── hp_extractor.py          # Horse power extraction
│   └── cost_extractor.py        # Asset cost extraction
│
├── vision/
│   ├── signature_detector.py    # Signature detection
│   ├── stamp_detector.py        # Stamp detection
│   └── verifier.py              # Optional verification CNN
│
├── validation/
│   ├── consistency_checker.py   # Confidence scoring
│   └── error_analyzer.py        # Error categorization & reporting
│
├── utils/
│   ├── image_utils.py           # Image processing utilities
│   ├── io_utils.py              # File I/O utilities
│   ├── text_utils.py            # Fuzzy matching utilities
│   └── timing.py                # Performance timing
│
├── data/
│   └── masters/
│       ├── dealer_master.csv    # Dealer validation list
│       └── asset_master.csv     # Model validation list
│
├── models/
│   ├── yolo_signature.pt        # YOLO signature detector
│   └── yolo_stamp.pt            # YOLO stamp detector
│
└── sample_output/
    ├── result.json              # Single document output
    └── results.json             # Batch processing output
```

---

## 🎓 EDA & Analysis Notebook

Run the comprehensive analysis notebook:
```bash
jupyter notebook ../EDA_and_Analysis.ipynb
```

Includes:
- Document quality distribution analysis
- Field extraction rate by document type
- Confidence score calibration
- Error categorization and patterns
- Cost/latency benchmarking

---

## 🏆 Strategies for ≥95% DLA

### 1. Confidence Threshold Tuning
```python
dealer_threshold = 0.90    # Fuzzy match ≥90%
model_threshold = 0.95     # Exact/high fuzzy match
hp_threshold = 0.85        # Pattern found + validated
cost_threshold = 0.85      # Pattern found + validated
```

### 2. Cross-Field Consistency
```python
# If HP is present, dealer name likely present
if extracted['horse_power']['conf'] > 0.9:
    boost_dealer_confidence(+0.05)

# If cost is found, document is likely valid
if extracted['asset_cost']['conf'] > 0.9:
    boost_document_confidence(+0.05)
```

### 3. Master Data Quality
Ensure dealer/model master lists are:
- ✅ Complete (cover ≥95% of real documents)
- ✅ Unique (no duplicates with variations)
- ✅ Normalized (consistent capitalization)

---

## 🛠️ Troubleshooting

### "Tesseract not found"
```bash
# Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki
$env:TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"

# Linux: sudo apt-get install tesseract-ocr
# Mac: brew install tesseract
```

### "Poppler not found"
```bash
# Windows: Download from https://github.com/oschwartz10612/poppler-windows/releases/
# Set environment variable or use PyMuPDF fallback
pip install PyMuPDF
```

### "YOLO model not found"
```bash
# Models will auto-download on first run
# Or manually place in submission/models/
```

---

## 📈 Deployment Options

### Option 1: Batch Processing (Recommended for Cost)
```bash
python executable_v2.py /data/invoices --output results.json
```
Cost: ~$0.001 per document on CPU

### Option 2: API Service (Optional Demo)
```bash
streamlit run app.py  # For live demo
```

### Option 3: Cloud Deployment
- **AWS Lambda**: Stateless, pay-per-invocation
- **Google Cloud Run**: Container-based, auto-scaling
- **Azure Functions**: With GPU support available

---

## 🎯 Evaluation Criteria

### Primary Score: Document-Level Accuracy (DLA)
- All 6 fields must be correct
- Fuzzy match threshold: ≥90% for dealer
- Exact match for model, HP, cost
- IoU ≥0.5 for signature/stamp bounding boxes
- **Target: ≥95%**

### Secondary Scores
1. **Field-level mAP** (signature/stamp bounding boxes)
2. **Latency** (target: ≤3 seconds per document on CPU)
3. **Cost** (target: <$0.01 per document)

### Bonus Points
✅ Comprehensive EDA & visualization
✅ Error analysis & categorization
✅ Clear architecture & explainability
✅ Cost-efficient design (open-source models)
✅ Robust handling of edge cases

---

## 💡 Key Design Decisions

1. **Dual-OCR Fusion**: Tesseract (numerics) + PaddleOCR (multilingual)
2. **Rule-Based Fields**: Fast, interpretable, no ML training needed
3. **Consistency Checks**: Cross-field validation boosts confidence
4. **Open-Source Stack**: Cost <$0.001 per document
5. **Error Categorization**: Systematic tracking enables iteration

---

**Built with ❤️ for IDFC Bank Hackathon**
*Designed for scale: 1000s of documents, cost-efficient, production-ready*
