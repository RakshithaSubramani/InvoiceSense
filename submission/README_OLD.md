# Document AI Extraction System

**Complete end-to-end invoice/quotation processing pipeline for tractor quotations**

## 📋 Overview

This system extracts structured data from multilingual (English/Hindi/Gujarati) tractor invoice and quotation PDFs using a combination of OCR (PaddleOCR + Tesseract), regex-based extraction, fuzzy matching, and YOLO-based vision models for signature/stamp detection.

### Extracted Fields

1. **Dealer Name** → Text, fuzzy matched (≥90%)
2. **Model Name** → Text, exact match
3. **Horse Power** → Numeric (e.g., "50 HP" → 50)
4. **Asset Cost** → Numeric (digits only, no commas/currency)
5. **Dealer Signature** → Binary + bounding box
6. **Dealer Stamp** → Binary + bounding box

## 🏗️ Architecture

```
┌─────────────────┐
│  PDF Document   │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────┐
│  1. PDF Ingestion           │
│  (pdf2image @ 300 DPI)      │
└────────┬────────────────────┘
         │
         ▼
┌─────────────────────────────┐
│  2. OCR Text Extraction     │
│  - PaddleOCR (primary)      │
│  - Tesseract (fallback)     │
│  → Text + BBox + Confidence │
└────────┬────────────────────┘
         │
         ├──────────────────────────────┐
         │                              │
         ▼                              ▼
┌────────────────────┐      ┌──────────────────────┐
│  3. Text Fields    │      │  4. Vision Detection │
│  Extraction        │      │  (YOLO v8/v11)       │
│  ─────────────     │      │  ───────────────     │
│  • Dealer Name     │      │  • Signature         │
│    (Fuzzy Match)   │      │  • Stamp             │
│  • Model Name      │      │  → BBox + Confidence │
│    (Exact Match)   │      └──────────┬───────────┘
│  • Horse Power     │                 │
│    (Regex)         │                 │
│  • Asset Cost      │                 │
│    (Regex)         │                 │
└────────┬───────────┘                 │
         │                             │
         └─────────────┬───────────────┘
                       ▼
         ┌──────────────────────────┐
         │  5. Confidence Scoring   │
         │  (Weighted Average)      │
         └─────────┬────────────────┘
                   ▼
         ┌──────────────────────────┐
         │  6. JSON Output          │
         │  {                       │
         │    "doc_id": "...",      │
         │    "fields": {...},      │
         │    "confidence": 0.96,   │
         │    "processing_time": .. │
         │  }                       │
         └──────────────────────────┘
```

## 📁 Project Structure

```
submission/
│
├── executable.py                 # Main pipeline orchestrator
├── requirements.txt              # Python dependencies
├── README.md                     # This file
│
├── ingestion/
│   └── pdf_loader.py            # PDF → Image conversion
│
├── ocr/
│   └── text_extractor.py        # PaddleOCR + Tesseract wrapper
│
├── extraction/
│   ├── dealer_extractor.py      # Dealer name extraction + fuzzy matching
│   ├── model_extractor.py       # Model name extraction + exact matching
│   ├── hp_extractor.py          # Horse power regex extraction
│   └── cost_extractor.py        # Asset cost regex extraction
│
├── vision/
│   ├── signature_detector.py    # YOLO-based signature detection
│   └── stamp_detector.py        # YOLO-based stamp detection
│
├── utils/
│   ├── fuzzy_match.py           # RapidFuzz wrapper for dealer matching
│   ├── bbox_utils.py            # Bounding box utilities
│   └── scoring.py               # Confidence scoring logic
│
└── sample_output/
    └── result.json              # Example output
```

## 🚀 Installation

### Prerequisites

- Python 3.10+
- Poppler (for PDF conversion)
  - **Windows**: Download from [poppler-windows](https://github.com/oschwartz10612/poppler-windows/releases/)
  - **Linux**: `sudo apt-get install poppler-utils`
  - **Mac**: `brew install poppler`

### Setup

```bash
# 1. Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Download YOLO models (optional, if using pretrained)
# The system will auto-download base YOLOv8 models on first run
```

## 💻 Usage

### Single Document Processing

```bash
python executable.py invoice.pdf -o output/

# With both OCR engines for consistency check
python executable.py invoice.pdf --both-ocr

# With custom master lists
python executable.py invoice.pdf \
    --dealer-master dealers.json \
    --model-master models.json
```

### Batch Processing

```bash
python executable.py invoices/ --batch -o results/
```

### Output Format

```json
{
  "doc_id": "invoice_001",
  "fields": {
    "dealer_name": "ABC Tractors Pvt Ltd",
    "model_name": "Mahindra 575 DI",
    "horse_power": 50,
    "asset_cost": 525000,
    "signature": {
      "present": true,
      "bbox": [100, 200, 300, 250]
    },
    "stamp": {
      "present": false,
      "bbox": null
    }
  },
  "confidence": 0.96,
  "processing_time_sec": 3.8,
  "cost_estimate_usd": 0.002
}
```

## 🎯 Extraction Methods

### Dealer Name
- **Method**: Keyword proximity + Fuzzy matching (RapidFuzz)
- **Keywords**: "dealer", "authorized dealer", "distributor", etc.
- **Threshold**: 90% similarity
- **Fallback**: Pattern matching for company names (Pvt Ltd, Inc, Corp)

### Model Name
- **Method**: Exact matching against master list
- **Patterns**: `Brand + Number + Suffix` (e.g., "Mahindra 575 DI")
- **Threshold**: 95% similarity
- **Fallback**: Direct substring matching

### Horse Power
- **Method**: Regex pattern matching
- **Patterns**:
  - `(\d+)\s*(HP|hp|H.P.)`
  - `(\d+)\s*(Horse Power)`
  - Hindi/Gujarati variants
- **Validation**: Range check (10-150 HP)

### Asset Cost
- **Method**: Regex + highest value selection
- **Patterns**:
  - `₹ 123,456`
  - `Rs. 123456`
  - `Total: 123,456.00`
- **Validation**: Range check (10k - 5 crore INR)
- **Cleaning**: Remove commas, currency symbols

### Signature & Stamp
- **Method**: YOLOv8/v11 object detection
- **Confidence**: Threshold 0.4
- **Fallback**: Hough Circle Transform for circular stamps
- **Output**: Binary + bounding box [x1, y1, x2, y2]

## 📊 Confidence Scoring

Overall confidence is a weighted average:

```python
weights = {
    'ocr': 0.3,           # OCR engine confidence
    'extraction': 0.4,    # Regex/matching confidence
    'vision': 0.3         # YOLO detection confidence
}

final_confidence = Σ(field_confidence × field_weight)
```

### Self-Consistency Check

When `--both-ocr` flag is used:
- Extracts with both PaddleOCR and Tesseract
- Compares outputs for consistency
- Boosts confidence when results match
- Uses most confident result on mismatch

## 🔧 Training YOLO Models

To train custom signature/stamp detectors:

```python
from vision.signature_detector import SignatureDetector

detector = SignatureDetector()
detector.train(
    dataset_yaml='data/signatures/dataset.yaml',
    epochs=50,
    img_size=640
)
```

### Dataset Format (YOLO)

```
data/
├── dataset.yaml
├── images/
│   ├── train/
│   └── val/
└── labels/
    ├── train/
    └── val/
```

**dataset.yaml**:
```yaml
train: images/train
val: images/val
nc: 2
names: ['signature', 'stamp']
```

## 📈 Performance Optimization

- **PDF DPI**: 300 (balance quality/speed)
- **OCR**: PaddleOCR with GPU support (if available)
- **YOLO**: Use YOLOv8n (nano) for speed, YOLOv8x for accuracy
- **Batch Processing**: Process multiple documents in parallel

## 🐛 Troubleshooting

### PaddleOCR not detecting text
- Increase image DPI (300 → 400)
- Enable preprocessing: `pdf_loader.preprocess_image(enhance_contrast=True)`
- Check image quality

### Low fuzzy match scores
- Add more entries to dealer/model master lists
- Lower threshold (90% → 85%)
- Check for typos in master lists

### YOLO not detecting signatures/stamps
- Ensure model is trained on similar data
- Lower confidence threshold (0.4 → 0.3)
- Use Hough Circle fallback for stamps

### Poppler error
```bash
# Windows: Add poppler/bin to PATH
# Or specify explicitly:
export POPPLER_PATH="C:/path/to/poppler/bin"
```

## 💰 Cost Estimation

Placeholder costs (actual costs depend on API usage):
- OCR: ~$0.001 per page
- Vision inference: ~$0.001 per image
- **Total**: ~$0.002 per document

## 🔬 Handling No Ground Truth

Since ground truth is unavailable for the hackathon:

1. **Manual Annotation**: Created annotation script for 20-30 samples
2. **Pseudo-labeling**: Rule-based extraction generates training labels
3. **Self-consistency**: Compare PaddleOCR + Tesseract outputs
4. **Confidence filtering**: Only high-confidence extractions used

## 📝 License

MIT License

## 👥 Contributors

Developed for IIT Hackathon 2026

## 📧 Contact

For questions or issues, please contact the development team.

---

**Note**: This system is designed for the hackathon environment. For production use, consider:
- Training YOLO models on larger annotated datasets
- Implementing caching and database storage
- Adding API endpoints (FastAPI/Flask)
- Enhanced error handling and logging
- Performance monitoring and alerting
