#!/usr/bin/env python
"""
Train YOLO models for signature and stamp detection
Uses dataset provided by team
"""

import os
from pathlib import Path
from ultralytics import YOLO

def train_signature_model(data_yaml: str, epochs: int = 50, device: int = 0):
    """Train signature detection model"""
    print("\n" + "="*60)
    print("TRAINING SIGNATURE DETECTION MODEL")
    print("="*60)
    
    model = YOLO('yolov8n.pt')
    
    results = model.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=640,
        batch=16,  # Adjust based on GPU memory
        device=device,
        patience=20,
        save=True,
        name='signature_detector',
        project='submission/models/runs'
    )
    
    # Save the trained model
    output_path = 'submission/models/yolo_signature_trained.pt'
    model.save(output_path)
    print(f"\n✅ Signature model saved to: {output_path}")
    
    return model

def train_stamp_model(data_yaml: str, epochs: int = 50, device: int = 0):
    """Train stamp detection model"""
    print("\n" + "="*60)
    print("TRAINING STAMP DETECTION MODEL")
    print("="*60)
    
    model = YOLO('yolov8n.pt')
    
    results = model.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=640,
        batch=8,  # Reduced from 16 to avoid GPU memory error
        device=device,
        patience=20,
        save=True,
        name='stamp_detector',
        project='submission/models/runs'
    )
    
    # Save the trained model
    output_path = 'submission/models/yolo_stamp_trained.pt'
    model.save(output_path)
    print(f"\n✅ Stamp model saved to: {output_path}")
    
    return model

def verify_dataset(dataset_root: str):
    """Verify dataset structure"""
    print("\n" + "="*60)
    print("VERIFYING DATASET STRUCTURE")
    print("="*60)
    
    root = Path(dataset_root)
    
    # Check main structure
    required_dirs = ['train/images', 'train/labels', 'val/images', 'val/labels']
    
    for dir_path in required_dirs:
        full_path = root / dir_path
        if not full_path.exists():
            print(f"❌ Missing directory: {dir_path}")
            return False
        
        files = list(full_path.glob('*'))
        print(f"✅ {dir_path}: {len(files)} files")
    
    # Check data.yaml
    yaml_path = root / 'data.yaml'
    if not yaml_path.exists():
        print(f"❌ Missing: data.yaml")
        print("   Create it with:")
        print("""
path: {dataset_path}
train: train/images
val: val/images
nc: 2
names:
  0: signature
  1: stamp
""")
        return False
    
    print(f"✅ data.yaml found")
    return True

def main():
    print("🚀 YOLO Model Training Pipeline")
    print("="*60)
    
    # Configuration
    dataset_root = 'submission/models/training_data'
    use_gpu = input("Use GPU? (y/n, default=n): ").lower() == 'y'
    device = 0 if use_gpu else 'cpu'
    epochs = int(input("Number of epochs (default=50): ") or 50)
    
    # Verify dataset
    if not verify_dataset(dataset_root):
        print("\n❌ Dataset verification failed!")
        print(f"Please set up dataset in: {dataset_root}")
        print("See DATASET_INSTRUCTIONS.md for details")
        return
    
    data_yaml = os.path.join(dataset_root, 'data.yaml')
    
    # Train signature model
    try:
        sig_model = train_signature_model(data_yaml, epochs=epochs, device=device)
        print("✅ Signature model training complete!")
    except Exception as e:
        print(f"❌ Signature model training failed: {e}")
        return
    
    # Train stamp model
    try:
        stamp_model = train_stamp_model(data_yaml, epochs=epochs, device=device)
        print("✅ Stamp model training complete!")
    except Exception as e:
        print(f"❌ Stamp model training failed: {e}")
        return
    
    # Summary
    print("\n" + "="*60)
    print("✅ TRAINING COMPLETE")
    print("="*60)
    print("\nNext steps:")
    print("1. Models saved to submission/models/")
    print("2. Update signature_detector.py to use: submission/models/yolo_signature_trained.pt")
    print("3. Update stamp_detector.py to use: submission/models/yolo_stamp_trained.pt")
    print("4. Test: streamlit run streamlit_app.py")
    print("="*60)

if __name__ == "__main__":
    main()
