"""
Confidence scoring module for extracted fields
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class ConfidenceScorer:
    """Calculate confidence scores for extracted fields"""
    
    def __init__(self):
        """Initialize confidence scorer"""
        pass
    
    def score_extraction(
        self,
        field_name: str,
        extraction_result: Dict,
        ocr_confidence: float = 1.0,
        validation_passed: bool = True
    ) -> float:
        """
        Calculate confidence score for an extraction
        
        Args:
            field_name: Name of the field extracted
            extraction_result: Dictionary with extraction details
            ocr_confidence: Base OCR confidence (0-1)
            validation_passed: Whether field passed validation
            
        Returns:
            Confidence score (0-1)
        """
        if not extraction_result:
            return 0.0
        
        # Base score from OCR
        base_score = extraction_result.get('confidence', ocr_confidence)
        
        # Apply validation boost
        if validation_passed:
            base_score = min(1.0, base_score * 1.1)
        
        # Fuzzy match score for dealer/model
        if 'fuzzy_score' in extraction_result:
            fuzzy_score = extraction_result['fuzzy_score'] / 100.0
            base_score = (base_score + fuzzy_score) / 2
        
        # Vision detection confidence for signature/stamp
        if 'detection_confidence' in extraction_result:
            base_score = extraction_result['detection_confidence']
        
        return min(1.0, max(0.0, base_score))
    
    def calculate_document_confidence(
        self,
        field_scores: Dict[str, float],
        weights: Optional[Dict[str, float]] = None
    ) -> float:
        """
        Calculate overall document confidence from field scores
        
        Args:
            field_scores: Dictionary of field names to confidence scores
            weights: Optional weights for each field (defaults to equal)
            
        Returns:
            Overall document confidence score (0-1)
        """
        return self.aggregate_confidence(field_scores, weights)

    def calculate_field_confidence(
        self,
        ocr_confidence: float,
        extraction_confidence: float,
        weights: Optional[Dict[str, float]] = None
    ) -> float:
        """
        Combine OCR confidence and extraction confidence into a single score.

        Args:
            ocr_confidence: Confidence from OCR engine (0-1)
            extraction_confidence: Confidence from extraction logic (0-1)
            weights: Optional weights dict with keys 'ocr' and 'extraction'

        Returns:
            Combined confidence score (0-1)
        """
        ocr_confidence = max(0.0, min(1.0, ocr_confidence or 0.0))
        extraction_confidence = max(0.0, min(1.0, extraction_confidence or 0.0))

        if weights is None:
            weights = {'ocr': 0.4, 'extraction': 0.6}

        total_weight = (weights.get('ocr', 0.4) + weights.get('extraction', 0.6)) or 1.0
        combined = (
            ocr_confidence * weights.get('ocr', 0.4) +
            extraction_confidence * weights.get('extraction', 0.6)
        ) / total_weight

        return max(0.0, min(1.0, combined))

    def regex_confidence(
        self,
        pattern_match: bool,
        extraction_value: Optional[float] = None
    ) -> float:
        """
        Confidence heuristic for regex-based extractions.

        Args:
            pattern_match: Whether the regex pattern matched
            extraction_value: Optional numeric value extracted (used for plausibility)

        Returns:
            Confidence score (0-1)
        """
        # Base confidence on whether a pattern matched
        base = 0.8 if pattern_match else 0.4

        # Light plausibility adjustment if numeric value given
        try:
            if extraction_value is not None:
                # Favor values within a typical numeric range without assuming field type
                # Scale boost between 0 and 0.2
                val = float(extraction_value)
                if 0 < val < 1e7:
                    boost = 0.2
                else:
                    boost = 0.0
                base = min(1.0, base + boost)
        except Exception:
            pass

        return max(0.0, min(1.0, base))
    
    def aggregate_confidence(
        self,
        field_scores: Dict[str, float],
        weights: Optional[Dict[str, float]] = None
    ) -> float:
        """
        Aggregate multiple field scores into overall confidence
        
        Args:
            field_scores: Dictionary of field names to scores
            weights: Optional weights for each field (defaults to equal)
            
        Returns:
            Aggregated confidence score (0-1)
        """
        if not field_scores:
            return 0.0
        
        if weights is None:
            weights = {field: 1.0 / len(field_scores) for field in field_scores}
        
        total_score = 0.0
        total_weight = 0.0
        
        for field, score in field_scores.items():
            weight = weights.get(field, 1.0 / len(field_scores))
            total_score += score * weight
            total_weight += weight
        
        return total_score / total_weight if total_weight > 0 else 0.0

    def vision_detection_confidence(
        self,
        raw_confidence: float,
        bbox_area: float,
        img_area: float
    ) -> float:
        """
        Adjust vision detection confidence using bbox area as a weak prior.

        Args:
            raw_confidence: Detector-reported confidence (0-1)
            bbox_area: Area of detected box in pixels
            img_area: Area of image in pixels

        Returns:
            Adjusted confidence (0-1)
        """
        raw_confidence = max(0.0, min(1.0, raw_confidence or 0.0))

        # Area fraction capped to 0.25 to avoid penalizing small objects too much
        area_frac = 0.0
        try:
            if img_area > 0 and bbox_area > 0:
                area_frac = min(0.25, (bbox_area / img_area))
        except Exception:
            area_frac = 0.0

        # Weighted blend: mostly rely on detector confidence, with light area prior
        adjusted = raw_confidence * 0.85 + area_frac * 0.15
        return max(0.0, min(1.0, adjusted))
    
    def calibrate_threshold(
        self,
        predictions: List[Dict],
        ground_truth: List[bool],
        metric: str = 'f1'
    ) -> float:
        """
        Find optimal confidence threshold for a field
        
        Args:
            predictions: List of prediction dictionaries with 'confidence' key
            ground_truth: List of boolean ground truth values
            metric: Metric to optimize ('f1', 'precision', 'recall')
            
        Returns:
            Optimal threshold (0-1)
        """
        if not predictions or not ground_truth:
            return 0.5
        
        thresholds = [0.1 * i for i in range(11)]  # 0.0 to 1.0
        best_threshold = 0.5
        best_score = 0.0
        
        for threshold in thresholds:
            predicted = [
                p.get('confidence', 0.0) >= threshold 
                for p in predictions
            ]
            
            if metric == 'f1':
                score = self._calculate_f1(predicted, ground_truth)
            elif metric == 'precision':
                score = self._calculate_precision(predicted, ground_truth)
            else:  # recall
                score = self._calculate_recall(predicted, ground_truth)
            
            if score > best_score:
                best_score = score
                best_threshold = threshold
        
        return best_threshold
    
    @staticmethod
    def _calculate_f1(predicted: List[bool], ground_truth: List[bool]) -> float:
        """Calculate F1 score"""
        tp = sum(p and g for p, g in zip(predicted, ground_truth))
        fp = sum(p and not g for p, g in zip(predicted, ground_truth))
        fn = sum(not p and g for p, g in zip(predicted, ground_truth))
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        return f1
    
    @staticmethod
    def _calculate_precision(predicted: List[bool], ground_truth: List[bool]) -> float:
        """Calculate precision"""
        tp = sum(p and g for p, g in zip(predicted, ground_truth))
        fp = sum(p and not g for p, g in zip(predicted, ground_truth))
        
        return tp / (tp + fp) if (tp + fp) > 0 else 0.0
    
    @staticmethod
    def _calculate_recall(predicted: List[bool], ground_truth: List[bool]) -> float:
        """Calculate recall"""
        tp = sum(p and g for p, g in zip(predicted, ground_truth))
        fn = sum(not p and g for p, g in zip(predicted, ground_truth))
        
        return tp / (tp + fn) if (tp + fn) > 0 else 0.0
