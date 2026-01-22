#!/usr/bin/env python
"""
Restore dataset from backup and complete the split
"""

import shutil
from pathlib import Path

base_folder = 'submission/models/training_data'
base_path = Path(base_folder)

backup_images = base_path / 'train_images_backup'
backup_labels = base_path / 'train_labels_backup'

print("🔄 RESTORING FROM BACKUP...")

if backup_images.exists():
    # Remove incomplete train folder
    train_images = base_path / 'train' / 'images'
    if train_images.exists():
        shutil.rmtree(train_images)
    
    # Restore from backup
    shutil.copytree(backup_images, train_images)
    print(f"✅ Restored {len(list(train_images.glob('*')))} images from backup")
else:
    print("❌ Backup not found!")
    exit(1)

if backup_labels.exists():
    train_labels = base_path / 'train' / 'labels'
    if train_labels.exists():
        shutil.rmtree(train_labels)
    
    shutil.copytree(backup_labels, train_labels)
    print(f"✅ Restored {len(list(train_labels.glob('*')))} labels from backup")

print("\n✅ RESTORE COMPLETE")
print("Now run: python fix_dataset.py")
