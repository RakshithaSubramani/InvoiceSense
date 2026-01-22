"""
Bounding box utilities for image processing
"""

import logging
from typing import Dict, List, Tuple, Optional

logger = logging.getLogger(__name__)


class BBoxUtils:
    """Utilities for working with bounding boxes"""
    
    @staticmethod
    def get_bbox_area(bbox: Dict) -> float:
        """
        Calculate area of bounding box
        
        Args:
            bbox: Dictionary with 'x1', 'y1', 'x2', 'y2' keys or
                  'left', 'top', 'right', 'bottom' keys
                  
        Returns:
            Area in pixels
        """
        if not bbox:
            return 0.0
        
        # Handle different bbox formats
        if 'x1' in bbox and 'y1' in bbox and 'x2' in bbox and 'y2' in bbox:
            x1, y1, x2, y2 = bbox['x1'], bbox['y1'], bbox['x2'], bbox['y2']
        elif 'left' in bbox and 'top' in bbox and 'right' in bbox and 'bottom' in bbox:
            x1, y1, x2, y2 = bbox['left'], bbox['top'], bbox['right'], bbox['bottom']
        else:
            return 0.0
        
        width = max(0, x2 - x1)
        height = max(0, y2 - y1)
        return width * height
    
    @staticmethod
    def get_bbox_center(bbox: Dict) -> Tuple[float, float]:
        """
        Get center coordinates of bounding box
        
        Args:
            bbox: Bounding box dictionary
            
        Returns:
            Tuple of (center_x, center_y)
        """
        if not bbox:
            return 0.0, 0.0
        
        if 'x1' in bbox and 'x2' in bbox and 'y1' in bbox and 'y2' in bbox:
            cx = (bbox['x1'] + bbox['x2']) / 2
            cy = (bbox['y1'] + bbox['y2']) / 2
        elif 'left' in bbox and 'right' in bbox and 'top' in bbox and 'bottom' in bbox:
            cx = (bbox['left'] + bbox['right']) / 2
            cy = (bbox['top'] + bbox['bottom']) / 2
        else:
            return 0.0, 0.0
        
        return cx, cy
    
    @staticmethod
    def bbox_iou(bbox1: Dict, bbox2: Dict) -> float:
        """
        Calculate Intersection over Union (IoU) between two bounding boxes
        
        Args:
            bbox1: First bounding box
            bbox2: Second bounding box
            
        Returns:
            IoU score (0-1)
        """
        if not bbox1 or not bbox2:
            return 0.0
        
        # Extract coordinates
        def get_coords(bbox):
            if 'x1' in bbox:
                return bbox['x1'], bbox['y1'], bbox['x2'], bbox['y2']
            else:
                return bbox['left'], bbox['top'], bbox['right'], bbox['bottom']
        
        x1_1, y1_1, x2_1, y2_1 = get_coords(bbox1)
        x1_2, y1_2, x2_2, y2_2 = get_coords(bbox2)
        
        # Calculate intersection
        xi1 = max(x1_1, x1_2)
        yi1 = max(y1_1, y1_2)
        xi2 = min(x2_1, x2_2)
        yi2 = min(y2_1, y2_2)
        
        intersection = max(0, xi2 - xi1) * max(0, yi2 - yi1)
        
        # Calculate union
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    @staticmethod
    def nms_bboxes(bboxes: List[Dict], scores: List[float], iou_threshold: float = 0.5) -> List[int]:
        """
        Non-Maximum Suppression for bounding boxes
        
        Args:
            bboxes: List of bounding boxes
            scores: List of confidence scores
            iou_threshold: Threshold for suppression
            
        Returns:
            Indices of kept bounding boxes
        """
        if not bboxes:
            return []
        
        # Sort by score descending
        sorted_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        keep = []
        
        while sorted_indices:
            current_idx = sorted_indices.pop(0)
            keep.append(current_idx)
            
            # Remove boxes with high IoU
            remaining = []
            for idx in sorted_indices:
                iou = BBoxUtils.bbox_iou(bboxes[current_idx], bboxes[idx])
                if iou < iou_threshold:
                    remaining.append(idx)
            sorted_indices = remaining
        
        return keep
    
    @staticmethod
    def crop_by_bbox(image, bbox: Dict):
        """
        Crop image by bounding box
        
        Args:
            image: Image array (numpy)
            bbox: Bounding box dictionary
            
        Returns:
            Cropped image array
        """
        if not bbox or image is None:
            return image
        
        if 'x1' in bbox:
            x1, y1, x2, y2 = bbox['x1'], bbox['y1'], bbox['x2'], bbox['y2']
        else:
            x1, y1, x2, y2 = bbox['left'], bbox['top'], bbox['right'], bbox['bottom']
        
        # Convert to integers
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
        
        # Ensure valid coordinates
        h, w = image.shape[:2]
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(x1 + 1, min(x2, w))
        y2 = max(y1 + 1, min(y2, h))
        
        return image[y1:y2, x1:x2]
