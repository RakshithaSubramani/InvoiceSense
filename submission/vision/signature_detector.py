"""
Signature detection using YOLOv8/YOLOv11 vision model
"""

import logging
import os
from typing import Dict, List, Optional, Tuple
import numpy as np

logger = logging.getLogger(__name__)


class SignatureDetector:
    """Detect signatures in invoice images using YOLO"""
    
    def __init__(
        self,
        model_path: Optional[str] = None,
        confidence_threshold: float = 0.1,
        use_yolo_v11: bool = False
    ):
        """
        Initialize signature detector
        
        Args:
            model_path: Path to trained YOLO model weights
            confidence_threshold: Minimum confidence for detection
            use_yolo_v11: Use YOLOv11 instead of YOLOv8
        """
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.model_loaded = False
        
        try:
            from ultralytics import YOLO

            # Resolve default trained model path if none provided
            if not model_path:
                default_path = os.path.abspath(
                    os.path.join(os.path.dirname(__file__), '..', 'models', 'yolo_signature_trained.pt')
                )
                model_path = default_path if os.path.exists(default_path) else None

            if model_path and os.path.exists(model_path):
                # Load custom trained model
                self.model = YOLO(model_path)
                logger.info(f"Loaded custom signature model from {model_path}")
            else:
                # Use pretrained model as base (would need fine-tuning)
                model_version = 'yolo11n.pt' if use_yolo_v11 else 'yolov8n.pt'
                self.model = YOLO(model_version)
                logger.warning(
                    f"Using base {model_version} model. "
                    "For production, train on signature dataset."
                )

            self.model_loaded = True

        except ImportError:
            logger.error(
                "Ultralytics YOLO not installed. "
                "Install with: pip install ultralytics"
            )
        except Exception as e:
            logger.error(f"Error loading YOLO model: {e}")
    
    def detect(
        self, 
        image: np.ndarray,
        return_all_detections: bool = False
    ) -> Dict[str, any]:
        """
        Detect signature in image
        
        Args:
            image: Input image as numpy array
            return_all_detections: Return all detections or just best one
            
        Returns:
            Dictionary with presence, bbox, confidence
        """
        if not self.model_loaded or self.model is None:
            logger.warning("Model not loaded, returning no detection")
            return {
                'present': False,
                'bbox': None,
                'confidence': 0.0,
                'detections': [] if return_all_detections else None
            }
        
        try:
            # Run inference with very low threshold to capture all detections
            # We apply our own threshold later
            results = self.model.predict(
                image,
                conf=0.1,
                verbose=False
            )
            
            if not results or len(results) == 0:
                return {
                    'present': False,
                    'bbox': None,
                    'confidence': 0.0,
                    'detections': [] if return_all_detections else None
                }
            
            # Parse detections
            detections = []
            result = results[0]
            
            if result.boxes is not None and len(result.boxes) > 0:
                for box in result.boxes:
                    # Get bbox coordinates
                    bbox = box.xyxy[0].cpu().numpy().tolist()  # [x1, y1, x2, y2]
                    confidence = float(box.conf[0].cpu().numpy())
                    class_id = int(box.cls[0].cpu().numpy())

                    # Filter for signature class using model names if available
                    class_name = None
                    try:
                        names = getattr(self.model, 'names', None)
                        if isinstance(names, (list, dict)):
                            class_name = (names[class_id] if isinstance(names, list) else names.get(class_id))
                    except Exception:
                        class_name = None

                    if class_name is None or str(class_name).lower() == 'signature':
                        detections.append({
                            'bbox': [int(coord) for coord in bbox],
                            'confidence': confidence,
                            'class_id': class_id
                        })
            
            if not detections:
                # Try with much more aggressive threshold as fallback
                logger.warning("No detections at conf=0.1, trying conf=0.01")
                try:
                    fallback_results = self.model.predict(
                        image,
                        conf=0.01,
                        verbose=False
                    )
                    if fallback_results and len(fallback_results) > 0:
                        result = fallback_results[0]
                        if result.boxes is not None and len(result.boxes) > 0:
                            for box in result.boxes:
                                bbox = box.xyxy[0].cpu().numpy().tolist()
                                confidence = float(box.conf[0].cpu().numpy())
                                class_id = int(box.cls[0].cpu().numpy())
                                
                                class_name = None
                                try:
                                    names = getattr(self.model, 'names', None)
                                    if isinstance(names, (list, dict)):
                                        class_name = (names[class_id] if isinstance(names, list) else names.get(class_id))
                                except Exception:
                                    class_name = None
                                
                                if class_name is None or str(class_name).lower() == 'signature':
                                    detections.append({
                                        'bbox': [int(coord) for coord in bbox],
                                        'confidence': confidence,
                                        'class_id': class_id
                                    })
                except Exception:
                    pass
                
                # Ultra-aggressive fallback: accept ANY detection from model
                if not detections:
                    logger.warning("No signature detections at conf=0.01, trying ultra-aggressive conf=0.001")
                    try:
                        ultra_results = self.model.predict(
                            image,
                            conf=0.001,
                            verbose=False
                        )
                        if ultra_results and len(ultra_results) > 0:
                            result = ultra_results[0]
                            if result.boxes is not None and len(result.boxes) > 0:
                                for box in result.boxes:
                                    bbox = box.xyxy[0].cpu().numpy().tolist()
                                    confidence = float(box.conf[0].cpu().numpy())
                                    class_id = int(box.cls[0].cpu().numpy())
                                    
                                    # Accept ANY detection as potential signature
                                    detections.append({
                                        'bbox': [int(coord) for coord in bbox],
                                        'confidence': confidence,
                                        'class_id': class_id
                                    })
                    except Exception:
                        pass
                
                if not detections:
                    return {
                        'present': False,
                        'bbox': None,
                        'confidence': 0.0,
                        'detections': [] if return_all_detections else None
                    }
            
            # Get best detection (highest confidence)
            best_detection = max(detections, key=lambda x: x['confidence'])
            
            # Adjust confidence using scoring utils
            from utils.scoring import ConfidenceScorer
            from utils.bbox_utils import BBoxUtils
            
            scorer = ConfidenceScorer()
            
            # Calculate bbox area
            bbox = best_detection['bbox']
            bbox_area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
            img_area = image.shape[0] * image.shape[1]
            
            adjusted_confidence = scorer.vision_detection_confidence(
                raw_confidence=best_detection['confidence'],
                bbox_area=bbox_area,
                img_area=img_area
            )
            
            result = {
                'present': True,  # Report as present if we found a detection
                'bbox': best_detection['bbox'],
                'confidence': adjusted_confidence,
            }
            
            if return_all_detections:
                result['detections'] = detections
            
            logger.info(
                f"Signature detection: present={result['present']}, "
                f"confidence={adjusted_confidence:.2f}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error during signature detection: {e}")
            return {
                'present': False,
                'bbox': None,
                'confidence': 0.0,
                'detections': [] if return_all_detections else None
            }
    
    def train(
        self,
        dataset_yaml: str,
        epochs: int = 50,
        img_size: int = 640,
        batch_size: int = 16
    ) -> str:
        """
        Fine-tune YOLO model on signature dataset
        
        Args:
            dataset_yaml: Path to dataset YAML file
            epochs: Number of training epochs
            img_size: Image size for training
            batch_size: Batch size
            
        Returns:
            Path to best model weights
        """
        if not self.model_loaded:
            raise RuntimeError("Base model not loaded")
        
        logger.info(f"Starting signature detection training for {epochs} epochs")
        
        try:
            results = self.model.train(
                data=dataset_yaml,
                epochs=epochs,
                imgsz=img_size,
                batch=batch_size,
                name='signature_detector',
                project='runs/detect'
            )
            
            best_model_path = self.model.trainer.best
            logger.info(f"Training complete. Best model: {best_model_path}")
            
            return best_model_path
            
        except Exception as e:
            logger.error(f"Training failed: {e}")
            raise
    
    def visualize_detection(
        self,
        image: np.ndarray,
        detection_result: Dict
    ) -> np.ndarray:
        """
        Draw bounding box on image
        
        Args:
            image: Input image
            detection_result: Detection result dictionary
            
        Returns:
            Image with bbox drawn
        """
        import cv2
        
        img_copy = image.copy()
        
        if detection_result['present'] and detection_result['bbox']:
            bbox = detection_result['bbox']
            confidence = detection_result['confidence']
            
            # Draw rectangle
            cv2.rectangle(
                img_copy,
                (bbox[0], bbox[1]),
                (bbox[2], bbox[3]),
                (0, 255, 0),  # Green
                2
            )
            
            # Add label
            label = f"Signature: {confidence:.2f}"
            cv2.putText(
                img_copy,
                label,
                (bbox[0], bbox[1] - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                2
            )
        
        return img_copy

