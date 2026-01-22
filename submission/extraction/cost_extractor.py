"""
Asset cost extraction - finds highest valid numeric value
"""

import re
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class CostExtractor:
    """Extract asset cost from invoice text"""
    
    # Patterns for cost extraction
    COST_PATTERNS = [
        r'(?:total|amount|cost|price|value|₹|Rs\.?|INR)\s*[:=]?\s*(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{2})?)',
        r'(?:₹|Rs\.?)\s*([\d,]+(?:\.\d{2})?)',
        r'([\d,]+(?:\.\d{2})?)\s*(?:₹|Rs\.?|INR)',
        r'(?:grand\s*total|net\s*amount)\s*[:=]?\s*(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{2})?)',
    ]
    
    # Keywords that often appear near cost
    COST_KEYWORDS = [
        'total', 'amount', 'cost', 'price', 'value',
        'grand total', 'net amount', 'payable',
        'कुल', 'राशि', 'मूल्य',  # Hindi
        'કુલ', 'રકમ'  # Gujarati
    ]
    
    def __init__(
        self,
        min_cost: float = 10000.0,
        max_cost: float = 50000000.0
    ):
        """
        Initialize cost extractor
        
        Args:
            min_cost: Minimum reasonable cost (default: 10k INR)
            max_cost: Maximum reasonable cost (default: 5 crore INR)
        """
        self.min_cost = min_cost
        self.max_cost = max_cost
        
        # Compile patterns
        self.compiled_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.COST_PATTERNS
        ]
        
        logger.info("CostExtractor initialized")
    
    def extract(
        self, 
        ocr_results: List[Dict],
        return_candidates: bool = False
    ) -> Dict[str, any]:
        """
        Extract asset cost from OCR results
        
        Args:
            ocr_results: List of OCR detections
            return_candidates: Whether to return all candidates
            
        Returns:
            Dictionary with asset_cost, confidence, bbox
        """
        candidates = []
        
        # Extract all numeric values that look like costs
        for result in ocr_results:
            text = result.get('text', '')
            if not text:
                continue
            
            # Try each pattern
            for pattern in self.compiled_patterns:
                matches = pattern.finditer(text)
                
                for match in matches:
                    try:
                        # Extract numeric part and clean it
                        cost_str = match.group(1)
                        cost_value = self._parse_cost(cost_str)
                        
                        # Validate range
                        if self.min_cost <= cost_value <= self.max_cost:
                            # Check if near cost keyword for higher confidence
                            has_keyword = any(
                                keyword in text.lower()
                                for keyword in self.COST_KEYWORDS
                            )
                            
                            confidence_boost = 0.2 if has_keyword else 0.0
                            
                            candidates.append({
                                'asset_cost': cost_value,
                                'bbox': result.get('bbox'),
                                'confidence': min(1.0, result.get('confidence', 0.0) + confidence_boost),
                                'source_text': match.group(0),
                                'has_keyword': has_keyword
                            })
                    except (ValueError, IndexError):
                        continue
        
        # If no candidates, try extracting any large number
        if not candidates:
            candidates = self._extract_large_numbers(ocr_results)
        
        if not candidates:
            logger.warning("No cost value found")
            return {
                'asset_cost': None,
                'confidence': 0.0,
                'bbox': None,
                'extraction_method': 'regex',
                'candidates': [] if return_candidates else None
            }
        
        # Select highest value (usually the total/final amount)
        # But prioritize those with keywords
        keyword_candidates = [c for c in candidates if c.get('has_keyword')]
        
        if keyword_candidates:
            best_candidate = max(keyword_candidates, key=lambda x: x['asset_cost'])
        else:
            best_candidate = max(candidates, key=lambda x: x['asset_cost'])
        
        # Calculate confidence
        from utils.scoring import ConfidenceScorer
        scorer = ConfidenceScorer()
        
        extraction_conf = scorer.regex_confidence(
            pattern_match=True,
            extraction_value=best_candidate['asset_cost']
        )
        
        overall_confidence = scorer.calculate_field_confidence(
            ocr_confidence=best_candidate['confidence'],
            extraction_confidence=extraction_conf
        )
        
        result = {
            'asset_cost': int(best_candidate['asset_cost']),  # Integer value
            'confidence': overall_confidence,
            'bbox': best_candidate['bbox'],
            'extraction_method': 'regex',
            'source_text': best_candidate.get('source_text', ''),
            'ocr_confidence': best_candidate['confidence']
        }
        
        if return_candidates:
            result['candidates'] = candidates
        
        logger.info(f"Extracted cost: ₹{result['asset_cost']:,} (confidence: {overall_confidence:.2f})")
        
        return result
    
    def _parse_cost(self, cost_str: str) -> float:
        """
        Parse cost string to numeric value
        
        Args:
            cost_str: Cost string (may contain commas)
            
        Returns:
            Numeric cost value
        """
        # Remove commas
        cost_str = cost_str.replace(',', '')
        
        # Remove any remaining currency symbols
        cost_str = re.sub(r'[₹Rs\.]', '', cost_str)
        
        # Convert to float
        return float(cost_str.strip())
    
    def _extract_large_numbers(self, ocr_results: List[Dict]) -> List[Dict]:
        """
        Fallback: extract any large numbers that might be costs
        """
        candidates = []
        
        # Pattern for standalone numbers
        number_pattern = re.compile(r'\b([\d,]+)\b')
        
        for result in ocr_results:
            text = result.get('text', '')
            
            matches = number_pattern.finditer(text)
            for match in matches:
                try:
                    value = self._parse_cost(match.group(1))
                    
                    if self.min_cost <= value <= self.max_cost:
                        candidates.append({
                            'asset_cost': value,
                            'bbox': result.get('bbox'),
                            'confidence': result.get('confidence', 0.0) * 0.7,  # Lower confidence
                            'source_text': match.group(0),
                            'has_keyword': False
                        })
                except (ValueError, IndexError):
                    continue
        
        return candidates
    
    def extract_from_text(self, text: str) -> Optional[float]:
        """
        Extract cost from plain text (helper method)
        
        Args:
            text: Input text string
            
        Returns:
            Cost value or None
        """
        for pattern in self.compiled_patterns:
            match = pattern.search(text)
            if match:
                try:
                    cost_value = self._parse_cost(match.group(1))
                    if self.min_cost <= cost_value <= self.max_cost:
                        return cost_value
                except (ValueError, IndexError):
                    continue
        
        return None
