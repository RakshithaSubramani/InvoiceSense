# Dataset Setup & Training Guide

## Dataset Structure

Your team provided invoice dataset should be organized as:

```
dataset_training/  (or your folder name)
├── images/
│   ├── invoice_001.jpg
│   ├── invoice_002.jpg
│   └── ... (all invoice images)
└── labels/
    ├── invoice_001.txt  (YOLO format)
    ├── invoice_002.txt
    └── ... (annotations for each image)
```

## Where to Place the Dataset

**Option 1: Inside submission/ folder (Recommended)**
```
submission/
├── models/
│   ├── yolo_signature.pt
│   ├── yolo_stamp.pt
│   └── training_data/
│       ├── train/
│       │   ├── images/
│       │   └── labels/
│       ├── val/
│       │   ├── images/
│       │   └── labels/
│       └── test/
│           ├── images/
│           └── labels/
```

**Option 2: Separate folder (Alternative)**
```
C:\Users\S Rakshita\Documents\PROJECTS\IITGHACK\
├── submission/
├── dataset_training/
│   ├── train/
│   │   ├── images/
│   │   └── labels/
│   ├── val/
│   │   ├── images/
│   │   └── labels/
│   └── test/
│       ├── images/
│       └── labels/
```

## Annotation Format (YOLO)

Each image needs a corresponding `.txt` file with bounding boxes in YOLO format:
```
<class_id> <x_center> <y_center> <width> <height>
```

For your use case:
- **class_id = 0**: Signature
- **class_id = 1**: Stamp

Example `invoice_001.txt`:
```
0 0.45 0.32 0.15 0.08
1 0.78 0.65 0.12 0.10
```

This means:
- Signature at center (45%, 32%) with size 15% × 8%
- Stamp at center (78%, 65%) with size 12% × 10%

## Dataset Splitting

If you have all images mixed:
1. Split into 80% train, 10% val, 10% test
2. Create data.yaml file

## data.yaml Format

Create `data.yaml` in your dataset root:
```yaml
path: /path/to/dataset  # dataset root
train: train/images
val: val/images
test: test/images
nc: 2  # number of classes
names:
  0: signature
  1: stamp
```

## Steps to Set Up

1. **Create folder structure** in `submission/models/training_data/`
2. **Place your images** in respective train/val/test/images folders
3. **Place annotations** in respective train/val/test/labels folders
4. **Create data.yaml** in training_data root
5. **Run training script** (next section)

## Training Script

Once dataset is ready, use this Python script:

```python
from ultralytics import YOLO

# For Signature Detection
yolo_sig = YOLO('yolov8n.pt')
results = yolo_sig.train(
    data='submission/models/training_data/data.yaml',
    epochs=50,
    imgsz=640,
    device=0,  # GPU device (0 for CPU)
    name='signature_detector'
)

# Save trained model
yolo_sig.save('submission/models/yolo_signature_trained.pt')

# For Stamp Detection
yolo_stamp = YOLO('yolov8n.pt')
results = yolo_stamp.train(
    data='submission/models/training_data/data_stamp.yaml',
    epochs=50,
    imgsz=640,
    device=0,
    name='stamp_detector'
)

yolo_stamp.save('submission/models/yolo_stamp_trained.pt')
```

## Update Models After Training

After training, update [signature_detector.py](submission/vision/signature_detector.py):
```python
self.model = YOLO('submission/models/yolo_signature_trained.pt')
```

And [stamp_detector.py](submission/vision/stamp_detector.py):
```python
self.model = YOLO('submission/models/yolo_stamp_trained.pt')
```

## Verify Setup

Run this command to verify:
```bash
python -c "
from ultralytics import YOLO
from pathlib import Path
yaml_path = Path('submission/models/training_data/data.yaml')
print(f'data.yaml exists: {yaml_path.exists()}')
if yaml_path.exists():
    with open(yaml_path) as f:
        print(f.read())
"
```

## Expected Results After Training

- Signature detection accuracy: 85-95%
- Stamp detection accuracy: 80-92%
- Model size: ~6MB (YOLO Nano)
- Inference time: <100ms per image
