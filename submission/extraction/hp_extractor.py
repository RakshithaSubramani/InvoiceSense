"""
Horse Power (HP) extraction using regex patterns
"""

import re
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class HorsePowerExtractor:
    """Extract horse power value from invoice text"""
    
    # Regex patterns for HP extraction
    HP_PATTERNS = [
        r'(\d+\.?\d*)\s*(?:HP|hp|Hp|H\.P\.|h\.p\.)',  # Number followed by HP
        r'(\d+\.?\d*)\s*(?:Horse\s*Power|horse\s*power)',  # Horse power spelled out
        r'(\d+\.?\d*)\s*(?:हॉर्स\s*पावर|एचपी)',  # Hindi
        r'(?:HP|hp|H\.P\.)\s*[:=]?\s*(\d+\.?\d*)',  # HP: number or HP=number
        r'(?:Power|power)\s*[:=]?\s*(\d+\.?\d*)\s*(?:HP|hp)',  # Power = number HP
        r'(?:Rated\s*)?(?:Power|Capacity)\s*[:=]?\s*(\d+\.?\d*)\s*(?:HP|hp)',  # Rated Power / Capacity
        r'(\d+\.?\d*)\s*(?:Bhp|bhp)',  # Brake Horse Power variant
        r'(?:Engine|Motor|Pump)\s*(?:Power|Capacity)\s*[:=]?\s*(\d+\.?\d*)',  # Engine power
    ]
    
    def __init__(
        self,
        min_hp: float = 5.0,
        max_hp: float = 150.0
    ):
        """
        Initialize HP extractor
        
        Args:
            min_hp: Minimum reasonable HP value
            max_hp: Maximum reasonable HP value
        """
        self.min_hp = min_hp
        self.max_hp = max_hp
        
        # Compile regex patterns
        self.compiled_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in self.HP_PATTERNS
        ]
        
        logger.info("HorsePowerExtractor initialized")
    
    def extract(
        self, 
        ocr_results: List[Dict],
        return_candidates: bool = False
    ) -> Dict[str, any]:
        """
        Extract horse power from OCR results
        
        Args:
            ocr_results: List of OCR detections
            return_candidates: Whether to return all candidates
            
        Returns:
            Dictionary with horse_power, confidence, bbox
        """
        candidates = []
        
        # Try each OCR text result
        for result in ocr_results:
            text = result.get('text', '')
            if not text:
                continue
            
            # Try all patterns
            for pattern in self.compiled_patterns:
                matches = pattern.finditer(text)
                
                for match in matches:
                    try:
                        hp_value = float(match.group(1))
                        
                        # Validate range
                        if self.min_hp <= hp_value <= self.max_hp:
                            candidates.append({
                                'horse_power': hp_value,
                                'bbox': result.get('bbox'),
                                'confidence': result.get('confidence', 0.0),
                                'source_text': match.group(0),
                                'pattern': pattern.pattern
                            })
                    except (ValueError, IndexError):
                        continue
        
        # Select best candidate
        if not candidates:
            logger.warning("No HP value found via regex patterns, trying fallback")
            # Fallback: look for any 2-3 digit number near HP keywords
            fallback_candidates = self._extract_hp_fallback(ocr_results)
            if fallback_candidates:
                candidates = fallback_candidates
            else:
                logger.warning("No HP value found")
                return {
                    'horse_power': None,
                    'confidence': 0.0,
                    'bbox': None,
                    'extraction_method': 'regex',
                    'candidates': [] if return_candidates else None
                }
        
        # Prefer candidates with higher OCR confidence
        best_candidate = max(candidates, key=lambda x: x['confidence'])
        
        # Calculate extraction confidence
        from utils.scoring import ConfidenceScorer
        scorer = ConfidenceScorer()
        
        extraction_conf = scorer.regex_confidence(
            pattern_match=True,
            extraction_value=best_candidate['horse_power']
        )
        
        overall_confidence = scorer.calculate_field_confidence(
            ocr_confidence=best_candidate['confidence'],
            extraction_confidence=extraction_conf
        )
        
        result = {
            'horse_power': int(best_candidate['horse_power']),  # Convert to int
            'confidence': overall_confidence,
            'bbox': best_candidate['bbox'],
            'extraction_method': 'regex',
            'source_text': best_candidate['source_text'],
            'ocr_confidence': best_candidate['confidence']
        }
        
        if return_candidates:
            result['candidates'] = candidates
        
        logger.info(f"Extracted HP: {result['horse_power']} (confidence: {overall_confidence:.2f})")
        
        return result
    
    def extract_from_text(self, text: str) -> Optional[float]:
        """
        Extract HP from plain text (helper method)
        
        Args:
            text: Input text string
            
        Returns:
            Horse power value or None
        """
        for pattern in self.compiled_patterns:
            match = pattern.search(text)
            if match:
                try:
                    hp_value = float(match.group(1))
                    if self.min_hp <= hp_value <= self.max_hp:
                        return hp_value
                except (ValueError, IndexError):
                    continue
        
        return None
    
    def _extract_hp_fallback(self, ocr_results: List[Dict]) -> List[Dict]:
        """
        Fallback: look for 1-3 digit numbers that appear near HP keywords
        More aggressive search including broader keyword context
        Prefer round numbers (multiples of 5) which are typical for tractor HP
        
        Args:
            ocr_results: List of OCR results
            
        Returns:
            List of fallback HP candidates
        """
        candidates = []
        hp_keywords = ['hp', 'horse power', 'power', 'bhp', 'engine', 'capacity', 'rating', 'rated', 'nominal']
        
        # First pass: Look for numbers near HP keywords, prefer multiples of 5
        for i, result in enumerate(ocr_results):
            text = result.get('text', '').lower()
            
            # Check if this line has HP keywords
            has_hp_keyword = any(keyword in text for keyword in hp_keywords)
            
            if has_hp_keyword:
                # Look for 1-3 digit numbers in this line and nearby lines (±2 lines)
                for j in range(max(0, i - 2), min(len(ocr_results), i + 3)):
                    search_text = ocr_results[j].get('text', '')
                    
                    # Find 1-3 digit numbers
                    number_matches = re.finditer(r'\b(\d{1,3})\b', search_text)
                    for match in number_matches:
                        try:
                            hp_value = float(match.group(1))
                            if self.min_hp <= hp_value <= self.max_hp:
                                # Prefer multiples of 5 (typical HP values: 35, 40, 45, 50, 55, etc.)
                                confidence = 0.6
                                if hp_value % 5 == 0:  # Round number
                                    confidence = 0.7
                                
                                candidates.append({
                                    'horse_power': hp_value,
                                    'bbox': ocr_results[j].get('bbox'),
                                    'confidence': ocr_results[j].get('confidence', 0.5) * confidence,
                                    'source_text': f"{text} ... {match.group(0)}",
                                    'pattern': 'fallback_keyword_proximity'
                                })
                        except ValueError:
                            continue
        
        # Second pass: If still no candidates, look for numbers in any line (very aggressive)
        if not candidates:
            for result in ocr_results:
                search_text = result.get('text', '')
                number_matches = re.finditer(r'\b(\d{1,3})\b', search_text)
                for match in number_matches:
                    try:
                        hp_value = float(match.group(1))
                        if self.min_hp <= hp_value <= self.max_hp:
                            # Prefer multiples of 5
                            confidence = 0.4
                            if hp_value % 5 == 0:
                                confidence = 0.5
                            
                            candidates.append({
                                'horse_power': hp_value,
                                'bbox': result.get('bbox'),
                                'confidence': result.get('confidence', 0.3) * confidence,
                                'source_text': match.group(0),
                                'pattern': 'fallback_aggressive'
                            })
                    except ValueError:
                        continue
        
        # Sort by confidence, with bonus for multiples of 5
        candidates.sort(key=lambda x: (x['confidence'] + (0.1 if x['horse_power'] % 5 == 0 else 0)), reverse=True)
        
        return candidates
