# 📁 COMPLETE FILE LISTING - IITGHACK Document AI System

## Project Structure Overview

```
submission/
│
├── executable.py                      # Main pipeline runner
├── requirements.txt                   # Python dependencies
├── README.md                          # Documentation
│
├── ingestion/
│   ├── __init__.py                   # Package initializer
│   └── pdf_loader.py                 # PDF → Image conversion
│
├── ocr/
│   ├── __init__.py                   # Package initializer
│   └── text_extractor.py             # PaddleOCR + Tesseract wrapper
│
├── extraction/
│   ├── __init__.py                   # Package initializer
│   ├── dealer_extractor.py           # Dealer name extraction
│   ├── model_extractor.py            # Model name extraction
│   ├── hp_extractor.py               # Horse power extraction
│   └── cost_extractor.py             # Asset cost extraction
│
├── vision/
│   ├── __init__.py                   # Package initializer
│   ├── signature_detector.py         # YOLO signature detection
│   └── stamp_detector.py             # YOLO stamp detection
│
├── utils/
│   ├── __init__.py                   # Package initializer
│   ├── fuzzy_match.py                # Fuzzy string matching
│   ├── bbox_utils.py                 # Bounding box utilities
│   └── scoring.py                    # Confidence scoring
│
└── sample_output/
    └── result.json                    # Example output
```

---

## 📄 File Locations & Full Paths

### Root Files

1. **executable.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\executable.py`
   - Purpose: Main orchestrator for the entire extraction pipeline
   - Entry point: `python executable.py <pdf_file>`

2. **requirements.txt**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\requirements.txt`
   - Purpose: Python package dependencies
   - Install: `pip install -r requirements.txt`

3. **README.md**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\README.md`
   - Purpose: Complete documentation with architecture, usage, and troubleshooting

---

### Ingestion Module

4. **ingestion/__init__.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\ingestion\__init__.py`
   - Purpose: Package initializer for ingestion module

5. **ingestion/pdf_loader.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\ingestion\pdf_loader.py`
   - Purpose: PDF to image conversion using pdf2image
   - Key Class: `PDFLoader`
   - Features:
     - Convert PDF pages to images at 300 DPI
     - Single/multi-page support
     - Image preprocessing (contrast enhancement, denoising)
     - Save images to disk

---

### OCR Module

6. **ocr/__init__.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\ocr\__init__.py`
   - Purpose: Package initializer for OCR module

7. **ocr/text_extractor.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\ocr\text_extractor.py`
   - Purpose: Multilingual OCR text extraction
   - Key Class: `TextExtractor`
   - Features:
     - PaddleOCR (primary engine) with multilingual support
     - Tesseract (fallback/consistency check)
     - Returns text, bounding boxes, confidence scores
     - Self-consistency validation

---

### Extraction Module

8. **extraction/__init__.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\extraction\__init__.py`
   - Purpose: Package initializer for extraction module

9. **extraction/dealer_extractor.py**
   - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\extraction\dealer_extractor.py`
   - Purpose: Extract dealer name with fuzzy matching
   - Key Class: `DealerExtractor`
   - Features:
     - Keyword proximity search ("dealer", "authorized dealer", etc.)
     - Fuzzy matching against master list (≥90% threshold)
     - Pattern matching for company names (Pvt Ltd, Inc)
     - Default dealer master list included

10. **extraction/model_extractor.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\extraction\model_extractor.py`
    - Purpose: Extract tractor model name with exact matching
    - Key Class: `ModelExtractor`
    - Features:
      - Exact matching against asset master list
      - Pattern matching (e.g., "Mahindra 575 DI")
      - Keyword proximity search
      - Default model master list with 25+ models

11. **extraction/hp_extractor.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\extraction\hp_extractor.py`
    - Purpose: Extract horse power using regex
    - Key Class: `HorsePowerExtractor`
    - Features:
      - Multiple regex patterns (HP, H.P., Horse Power)
      - Hindi/Gujarati support
      - Range validation (10-150 HP)
      - Returns integer value

12. **extraction/cost_extractor.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\extraction\cost_extractor.py`
    - Purpose: Extract asset cost (highest valid number)
    - Key Class: `CostExtractor`
    - Features:
      - Currency symbol removal (₹, Rs, INR)
      - Comma removal
      - Keyword-aware extraction
      - Range validation (10k - 5 crore INR)
      - Returns integer value

---

### Vision Module

13. **vision/__init__.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\vision\__init__.py`
    - Purpose: Package initializer for vision module

14. **vision/signature_detector.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\vision\signature_detector.py`
    - Purpose: Detect signatures using YOLO
    - Key Class: `SignatureDetector`
    - Features:
      - YOLOv8/v11 object detection
      - Confidence threshold 0.4
      - Training method for custom datasets
      - Visualization support
      - Returns bbox [x1, y1, x2, y2]

15. **vision/stamp_detector.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\vision\stamp_detector.py`
    - Purpose: Detect stamps/seals using YOLO
    - Key Class: `StampDetector`
    - Features:
      - YOLOv8/v11 object detection
      - Confidence threshold 0.4
      - Hough Circle Transform fallback for circular stamps
      - Training method for custom datasets
      - Returns bbox [x1, y1, x2, y2]

---

### Utils Module

16. **utils/__init__.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\utils\__init__.py`
    - Purpose: Package initializer for utils module

17. **utils/fuzzy_match.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\utils\fuzzy_match.py`
    - Purpose: Fuzzy string matching utilities
    - Key Class: `FuzzyMatcher`
    - Features:
      - RapidFuzz wrapper
      - Token set ratio for dealer matching
      - Exact ratio for model matching
      - Batch matching support
      - Text cleaning and normalization

18. **utils/bbox_utils.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\utils\bbox_utils.py`
    - Purpose: Bounding box manipulation utilities
    - Key Class: `BBoxUtils`
    - Features:
      - Normalize/denormalize coordinates
      - IoU calculation
      - Merge nearby boxes
      - Extract text from regions
      - Expand bounding boxes

19. **utils/scoring.py**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\utils\scoring.py`
    - Purpose: Confidence scoring calculations
    - Key Class: `ConfidenceScorer`
    - Features:
      - Weighted confidence calculation
      - OCR + Extraction + Vision score combination
      - Self-consistency scoring
      - Regex confidence calculation
      - Vision detection confidence adjustment

---

### Sample Output

20. **sample_output/result.json**
    - Path: `c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\sample_output\result.json`
    - Purpose: Example output format
    - Contains:
      - doc_id
      - Extracted fields (dealer, model, HP, cost, signature, stamp)
      - Overall confidence
      - Processing time
      - Cost estimate

---

## 🚀 Quick Start Commands

```bash
# Navigate to project directory
cd "c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK"

# Activate virtual environment (if exists)
venv\Scripts\activate

# Install dependencies
pip install -r submission\requirements.txt

# Process a single invoice
python submission\executable.py path\to\invoice.pdf -o output\

# Process batch of invoices
python submission\executable.py path\to\invoices\ --batch -o results\

# Use both OCR engines for consistency
python submission\executable.py invoice.pdf --both-ocr

# With custom master lists
python submission\executable.py invoice.pdf ^
    --dealer-master dealers.json ^
    --model-master models.json
```

---

## 📊 Module Dependencies

```
executable.py
    ├── ingestion.pdf_loader
    ├── ocr.text_extractor
    ├── extraction.dealer_extractor
    │       └── utils.fuzzy_match
    ├── extraction.model_extractor
    │       └── utils.fuzzy_match
    ├── extraction.hp_extractor
    │       └── utils.scoring
    ├── extraction.cost_extractor
    │       └── utils.scoring
    ├── vision.signature_detector
    │       ├── utils.scoring
    │       └── utils.bbox_utils
    ├── vision.stamp_detector
    │       └── utils.scoring
    └── utils.scoring
```

---

## 📦 Total File Count: 20 Files

- **Python Modules**: 15 files
- **Documentation**: 1 file (README.md)
- **Configuration**: 1 file (requirements.txt)
- **Sample Output**: 1 file (result.json)
- **Package Initializers**: 5 files (__init__.py)

---

## ✅ All Files Successfully Created

All 20 files have been generated and are located in:
```
c:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\submission\
```

The system is ready to use!
