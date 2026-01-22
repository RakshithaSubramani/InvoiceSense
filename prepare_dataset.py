#!/usr/bin/env python
"""
Auto-annotate invoice images for signature and stamp detection
Generates YOLO format labels from images
Splits into train/val/test folders
"""

import os
from pathlib import Path
import shutil
from ultralytics import YOLO
import cv2
import random
import yaml

def auto_annotate_images(images_folder: str, output_labels_folder: str, use_existing_model: bool = True):
    """
    Auto-generate annotations using pre-trained YOLO model
    Creates YOLO format label files
    """
    print("\n" + "="*60)
    print("AUTO-ANNOTATING IMAGES FOR SIGNATURE/STAMP DETECTION")
    print("="*60)
    
    images_path = Path(images_folder)
    labels_path = Path(output_labels_folder)
    labels_path.mkdir(parents=True, exist_ok=True)
    
    # Load pre-trained YOLO model
    print("\nLoading YOLO model for auto-detection...")
    model = YOLO('yolov8n.pt')  # General detection model
    
    # Get all images
    image_files = list(images_path.glob('*.jpg')) + list(images_path.glob('*.png'))
    print(f"Found {len(image_files)} images")
    
    if len(image_files) == 0:
        print("❌ No images found!")
        return 0
    
    annotated_count = 0
    
    for img_file in image_files:
        try:
            # Read image
            img = cv2.imread(str(img_file))
            if img is None:
                print(f"⚠️  Skipping {img_file.name} - cannot read")
                continue
            
            height, width = img.shape[:2]
            
            # Run detection
            results = model.predict(img, conf=0.3, verbose=False)
            
            # Extract detections and save as YOLO format
            label_file = labels_path / f"{img_file.stem}.txt"
            
            annotations = []
            for result in results:
                if result.boxes is not None:
                    for box in result.boxes:
                        # Extract box coordinates (xyxy format)
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        
                        # Convert to YOLO format (center x, center y, width, height) normalized
                        cx = (x1 + x2) / 2 / width
                        cy = (y1 + y2) / 2 / height
                        w = (x2 - x1) / width
                        h = (y2 - y1) / height
                        
                        # Assume class 0 for all (we'll manually refine later if needed)
                        annotations.append(f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
            
            # Save labels
            if annotations:
                with open(label_file, 'w') as f:
                    f.write('\n'.join(annotations))
                annotated_count += 1
                print(f"✅ {img_file.name}: {len(annotations)} objects")
            else:
                # Create empty label file
                label_file.touch()
                print(f"⚠️  {img_file.name}: No objects detected (empty label)")
                annotated_count += 1
                
        except Exception as e:
            print(f"❌ Error annotating {img_file.name}: {e}")
    
    print(f"\n✅ Auto-annotation complete: {annotated_count}/{len(image_files)} images")
    return annotated_count

def split_dataset(images_folder: str, labels_folder: str, output_root: str, 
                 train_ratio: float = 0.7, val_ratio: float = 0.15, test_ratio: float = 0.15):
    """
    Split dataset into train/val/test folders
    """
    print("\n" + "="*60)
    print("SPLITTING DATASET INTO TRAIN/VAL/TEST")
    print("="*60)
    
    images_path = Path(images_folder)
    labels_path = Path(labels_folder)
    output_path = Path(output_root)
    
    # Create directory structure
    for split in ['train', 'val', 'test']:
        (output_path / split / 'images').mkdir(parents=True, exist_ok=True)
        (output_path / split / 'labels').mkdir(parents=True, exist_ok=True)
    
    # Get all images
    image_files = sorted(list(images_path.glob('*.jpg')) + list(images_path.glob('*.png')))
    
    if not image_files:
        print("❌ No images found!")
        return
    
    # Shuffle and split
    random.shuffle(image_files)
    
    total = len(image_files)
    train_count = int(total * train_ratio)
    val_count = int(total * val_ratio)
    
    train_files = image_files[:train_count]
    val_files = image_files[train_count:train_count + val_count]
    test_files = image_files[train_count + val_count:]
    
    print(f"Total images: {total}")
    print(f"  Train: {len(train_files)} ({train_ratio*100:.0f}%)")
    print(f"  Val:   {len(val_files)} ({val_ratio*100:.0f}%)")
    print(f"  Test:  {len(test_files)} ({test_ratio*100:.0f}%)")
    
    # Copy files
    for split, files in [('train', train_files), ('val', val_files), ('test', test_files)]:
        for img_file in files:
            # Copy image
            dest_img = output_path / split / 'images' / img_file.name
            shutil.copy2(img_file, dest_img)
            
            # Copy label
            label_file = labels_path / f"{img_file.stem}.txt"
            dest_label = output_path / split / 'labels' / f"{img_file.stem}.txt"
            
            if label_file.exists():
                shutil.copy2(label_file, dest_label)
            else:
                # Create empty label file
                dest_label.touch()
        
        print(f"✅ {split}: {len(files)} images copied")

def create_data_yaml(output_root: str):
    """
    Create data.yaml for YOLO training
    """
    print("\n" + "="*60)
    print("CREATING DATA.YAML")
    print("="*60)
    
    yaml_path = Path(output_root) / 'data.yaml'
    
    data = {
        'path': str(Path(output_root).absolute()),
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
        yaml.dump(data, f, default_flow_style=False)
    
    print(f"✅ Created: {yaml_path}")
    print("\nContent:")
    print(open(yaml_path).read())

def main():
    print("🚀 DATASET PREPARATION PIPELINE")
    print("="*60)
    
    # Paths
    source_images = 'submission/models/training_data/train/images'
    temp_labels = 'submission/models/training_data/train/labels_temp'
    output_dataset = 'submission/models/training_data'
    
    # Verify source
    source_path = Path(source_images)
    if not source_path.exists():
        print(f"❌ Source folder not found: {source_images}")
        return
    
    img_count = len(list(source_path.glob('*.jpg'))) + len(list(source_path.glob('*.png')))
    if img_count == 0:
        print(f"❌ No images found in: {source_images}")
        return
    
    print(f"✅ Found {img_count} images in source folder")
    
    # Step 1: Auto-annotate
    annotated = auto_annotate_images(source_images, temp_labels)
    if annotated == 0:
        print("❌ No images were annotated!")
        return
    
    # Step 2: Split dataset
    split_dataset(
        source_images,
        temp_labels,
        output_dataset,
        train_ratio=0.7,
        val_ratio=0.15,
        test_ratio=0.15
    )
    
    # Step 3: Create data.yaml
    create_data_yaml(output_dataset)
    
    # Cleanup temp labels
    import shutil
    shutil.rmtree(temp_labels, ignore_errors=True)
    
    # Summary
    print("\n" + "="*60)
    print("✅ DATASET PREPARATION COMPLETE")
    print("="*60)
    print("\nNext steps:")
    print("1. Review images in:")
    print(f"   - {output_dataset}/train/images")
    print(f"   - {output_dataset}/val/images")
    print(f"   - {output_dataset}/test/images")
    print("\n2. Check annotations in respective labels/ folders")
    print("   (Each .txt file contains: class_id cx cy width height)")
    print("\n3. Run training:")
    print("   python train_yolo_models.py")
    print("="*60)

if __name__ == "__main__":
    main()
