#!/usr/bin/env python
"""
Fix dataset preparation - create labels, split train/val/test, and generate data.yaml
"""

import os
from pathlib import Path
import shutil
import random
import yaml
from ultralytics import YOLO
import cv2

def create_labels_for_images(images_folder: str, labels_folder: str):
    """Create label files for all images using YOLO auto-detection"""
    print("\n" + "="*60)
    print("CREATING LABELS FOR ALL IMAGES")
    print("="*60)
    
    images_path = Path(images_folder)
    labels_path = Path(labels_folder)
    labels_path.mkdir(parents=True, exist_ok=True)
    
    # Load pre-trained YOLO
    model = YOLO('yolov8n.pt')
    
    image_files = sorted(list(images_path.glob('*.jpg')) + list(images_path.glob('*.png')))
    print(f"Found {len(image_files)} images")
    
    if len(image_files) == 0:
        return 0
    
    created_count = 0
    for i, img_file in enumerate(image_files):
        if (i + 1) % 50 == 0:
            print(f"Processing {i + 1}/{len(image_files)}...")
        
        try:
            img = cv2.imread(str(img_file))
            if img is None:
                continue
            
            height, width = img.shape[:2]
            
            # Run detection
            results = model.predict(img, conf=0.3, verbose=False)
            
            label_file = labels_path / f"{img_file.stem}.txt"
            annotations = []
            
            for result in results:
                if result.boxes is not None:
                    for box in result.boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        cx = (x1 + x2) / 2 / width
                        cy = (y1 + y2) / 2 / height
                        w = (x2 - x1) / width
                        h = (y2 - y1) / height
                        annotations.append(f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
            
            # Write label file (even if empty)
            with open(label_file, 'w') as f:
                if annotations:
                    f.write('\n'.join(annotations))
            
            created_count += 1
            
        except Exception as e:
            print(f"Error processing {img_file.name}: {e}")
    
    print(f"✅ Created {created_count} label files")
    return created_count

def split_and_organize_dataset(base_folder: str, train_ratio: float = 0.7, val_ratio: float = 0.15):
    """Split images into train/val/test folders"""
    print("\n" + "="*60)
    print("SPLITTING DATASET INTO TRAIN/VAL/TEST")
    print("="*60)
    
    base_path = Path(base_folder)
    temp_images = base_path / 'train' / 'images'
    temp_labels = base_path / 'train' / 'labels'
    
    if not temp_images.exists():
        print(f"❌ Source folder not found: {temp_images}")
        return False
    
    # Get all image files
    image_files = sorted(list(temp_images.glob('*.jpg')) + list(temp_images.glob('*.png')))
    print(f"Total images: {len(image_files)}")
    
    # Backup original images and labels
    backup_images = base_path / 'train_images_backup'
    backup_labels = base_path / 'train_labels_backup'
    
    if backup_images.exists():
        shutil.rmtree(backup_images)
    if backup_labels.exists():
        shutil.rmtree(backup_labels)
    
    shutil.copytree(temp_images, backup_images)
    if temp_labels.exists():
        shutil.copytree(temp_labels, backup_labels)
    
    print("✅ Backup created")
    
    # Clear original folders
    shutil.rmtree(temp_images)
    if temp_labels.exists():
        shutil.rmtree(temp_labels)
    
    # Create new split structure
    splits = ['train', 'val', 'test']
    for split in splits:
        (base_path / split / 'images').mkdir(parents=True, exist_ok=True)
        (base_path / split / 'labels').mkdir(parents=True, exist_ok=True)
    
    # Shuffle and split
    random.shuffle(image_files)
    
    total = len(image_files)
    train_count = int(total * train_ratio)
    val_count = int(total * val_ratio)
    
    train_files = image_files[:train_count]
    val_files = image_files[train_count:train_count + val_count]
    test_files = image_files[train_count + val_count:]
    
    print(f"  Train: {len(train_files)} images ({train_ratio*100:.0f}%)")
    print(f"  Val:   {len(val_files)} images ({val_ratio*100:.0f}%)")
    print(f"  Test:  {len(test_files)} images ({(1-train_ratio-val_ratio)*100:.0f}%)")
    
    # Copy files to split folders
    for split, files in [('train', train_files), ('val', val_files), ('test', test_files)]:
        for img_file in files:
            # Get image from backup folder
            backup_img = backup_images / img_file.name
            
            # Copy image
            dest_img = base_path / split / 'images' / img_file.name
            shutil.copy2(backup_img, dest_img)
            
            # Copy label if exists
            label_file = backup_labels / f"{img_file.stem}.txt"
            dest_label = base_path / split / 'labels' / f"{img_file.stem}.txt"
            
            if label_file.exists():
                shutil.copy2(label_file, dest_label)
            else:
                # Create empty label file
                dest_label.touch()
        
        print(f"✅ {split}: {len(files)} images copied")
    
    return True

def create_data_yaml(base_folder: str):
    """Create data.yaml for YOLO training"""
    print("\n" + "="*60)
    print("CREATING DATA.YAML")
    print("="*60)
    
    yaml_path = Path(base_folder) / 'data.yaml'
    
    data = {
        'path': str(Path(base_folder).absolute()),
        'train': 'train/images',
        'val': 'val/images',
        'test': 'test/images',
        'nc': 2,
        'names': {
            0: 'signature',
            1: 'stamp'
        }
    }
    
    with open(yaml_path, 'w') as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
    
    print(f"✅ Created: {yaml_path}")
    with open(yaml_path) as f:
        print("\nContent:")
        print(f.read())
    
    return True

def main():
    print("🔧 FIXING DATASET PREPARATION")
    print("="*60)
    
    base_folder = 'submission/models/training_data'
    images_folder = f'{base_folder}/train/images'
    labels_folder = f'{base_folder}/train/labels'
    
    # Step 1: Create labels
    if not create_labels_for_images(images_folder, labels_folder):
        print("❌ Failed to create labels!")
        return
    
    # Step 2: Split dataset
    if not split_and_organize_dataset(base_folder):
        print("❌ Failed to split dataset!")
        return
    
    # Step 3: Create data.yaml
    if not create_data_yaml(base_folder):
        print("❌ Failed to create data.yaml!")
        return
    
    # Summary
    print("\n" + "="*60)
    print("✅ DATASET FIXED AND READY FOR TRAINING")
    print("="*60)
    print("\nStructure created:")
    print(f"{base_folder}/")
    print("├── train/ (70% of images)")
    print("│   ├── images/")
    print("│   └── labels/")
    print("├── val/ (15% of images)")
    print("│   ├── images/")
    print("│   └── labels/")
    print("├── test/ (15% of images)")
    print("│   ├── images/")
    print("│   └── labels/")
    print("└── data.yaml")
    print("\nNext step: python train_yolo_models.py")
    print("="*60)

if __name__ == "__main__":
    main()
