"""
Model name extraction with exact matching against asset master list
"""

import re
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class ModelExtractor:
    """Extract and match tractor model names from invoice text"""
    
    # Keywords that often appear near model names
    MODEL_KEYWORDS = [
        'model', 'type', 'variant', 'series',
        'मॉडल', 'प्रकार',  # Hindi
        'મોડેલ'  # Gujarati
    ]
    
    # Common tractor brands to aid synthesis when numbers are missing
    BRAND_NAMES = [
        'John Deere', 'Mahindra', 'Swaraj', 'New Holland', 'TAFE',
        'Kubota', 'Escorts', 'Sonalika', 'Farmtrac', 'VST',
        'Indo Farm', 'Preet', 'Captain'
    ]
    
    def __init__(
        self, 
        model_master_list: Optional[List[str]] = None
    ):
        """
        Initialize model extractor
        
        Args:
            model_master_list: List of valid model names for exact matching
        """
        from utils.fuzzy_match import FuzzyMatcher
        
        self.model_master_list = model_master_list or self._get_default_models()
        # Slightly lower threshold to allow near-exact matches; confidence is normalized to 0-1 later
        self.fuzzy_matcher = FuzzyMatcher(threshold=90.0)
        
        logger.info(f"ModelExtractor initialized with {len(self.model_master_list)} models")
    
    def extract(
        self, 
        ocr_results: List[Dict],
        return_candidates: bool = False
    ) -> Dict[str, any]:
        """
        Extract model name from OCR results
        
        Args:
            ocr_results: List of OCR detections
            return_candidates: Whether to return all candidates
            
        Returns:
            Dictionary with model_name, confidence, bbox
        """
        # Find candidate model names
        candidates = self._find_model_candidates(ocr_results)
        
        if not candidates:
            logger.warning("No model candidates found")
            return {
                'model_name': None,
                'confidence': 0.0,
                'bbox': None,
                'extraction_method': 'keyword_search',
                'candidates': [] if return_candidates else None
            }
        
        # Match against master list (exact matching preferred)
        best_match = None
        best_score = 0.0
        best_candidate = None
        best_candidate_text = None
        
        for candidate in candidates:
            matched_model, score = self.fuzzy_matcher.match_model_name(
                candidate['text'],
                self.model_master_list
            )
            
            if score > best_score:
                best_score = score
                best_match = matched_model
                best_candidate = candidate
                best_candidate_text = candidate['text']

        # Fallback: if nothing crosses threshold, try to synthesize a better model name
        if best_match is None and best_candidate_text is not None:
            # Try to enhance the candidate text
            enhanced_text = self._enhance_model_name(best_candidate_text, ocr_results)
            if enhanced_text and len(enhanced_text) > len(best_candidate_text):
                best_match = enhanced_text
            else:
                best_match = best_candidate_text
            best_score = best_score * 0.6  # down-weight fallback
        
        # Normalize score to 0-1 range (fuzzy matcher returns 0-100)
        normalized_score = min(1.0, max(0.0, best_score / 100.0))
        
        result = {
            'model_name': best_match,
            'confidence': normalized_score,
            'bbox': best_candidate['bbox'] if best_candidate else None,
            'extraction_method': 'exact_match' if normalized_score >= 0.99 else 'fuzzy_match',
            'ocr_confidence': best_candidate.get('confidence', 0.0) if best_candidate else 0.0
        }
        
        if return_candidates:
            result['candidates'] = candidates
        
        logger.info(f"Extracted model: {best_match} (confidence: {normalized_score:.2f})")
        
        return result
    
    def _find_model_candidates(
        self, 
        ocr_results: List[Dict]
    ) -> List[Dict]:
        """Find potential model names"""
        candidates = []
        
        # Method 1: Look for text near "Model" keyword
        for i, result in enumerate(ocr_results):
            text = result.get('text', '').strip()
            if not text:
                continue
            
            text_lower = text.lower()
            
            # Check for model keyword
            if any(keyword in text_lower for keyword in self.MODEL_KEYWORDS):
                # Extract model from this line
                model_text = self._extract_model_from_line(text)
                
                # Check next line as well for the actual model
                if i + 1 < len(ocr_results):
                    next_text = ocr_results[i + 1].get('text', '').strip()
                    if next_text and not any(k in next_text.lower() for k in self.MODEL_KEYWORDS):
                        # Next line likely contains the model name
                        model_text = next_text
                
                if model_text:
                    candidates.append({
                        'text': model_text,
                        'bbox': result.get('bbox'),
                        'confidence': result.get('confidence', 0.0),
                        'source': 'keyword_proximity'
                    })
        
        # Method 2: Pattern matching for model format (e.g., "Mahindra 575 DI", "John Deere 5050D")
        pattern_candidates = self._extract_by_pattern(ocr_results)
        candidates.extend(pattern_candidates)
        
        # Method 3: Direct matching against master list
        direct_candidates = self._direct_match_candidates(ocr_results)
        candidates.extend(direct_candidates)
        
        # Method 4: Look for brand + numeric pattern (tractor models often have numbers)
        brand_number_candidates = self._extract_brand_number_models(ocr_results)
        candidates.extend(brand_number_candidates)
        
        # Deduplicate
        candidates = self._deduplicate_candidates(candidates)
        
        return candidates
    
    def _extract_model_from_line(self, line: str) -> str:
        """Extract model name from line containing model keyword"""
        # Remove the keyword
        for keyword in self.MODEL_KEYWORDS:
            line = re.sub(
                r'\b' + re.escape(keyword) + r'\b',
                '',
                line,
                flags=re.IGNORECASE
            )
        
        # Remove colons, dashes, and common noise words
        remove_patterns = [
            r'[:|\-]',  # Colons and dashes
            r'\b(the|a|is|are|of|and|for|by|from)\b',  # Common stop words
        ]
        for pattern in remove_patterns:
            line = re.sub(pattern, ' ', line, flags=re.IGNORECASE)
        
        # Clean
        line = ' '.join(line.split()).strip()
        
        # Capitalize for consistency
        line = ' '.join(word.capitalize() for word in line.split())
        
        return line
    
    def _extract_by_pattern(self, ocr_results: List[Dict]) -> List[Dict]:
        """
        Extract using common tractor model patterns
        e.g., "Brand### Series", "Brand ### DI"
        """
        candidates = []
        
        # Common tractor model pattern: Brand + Number + optional suffix
        # Examples: "Mahindra 575 DI", "John Deere 5050D", "Swaraj 855 FE"
        pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(\d{3,4})\s*([A-Z]{0,3})?\b'
        
        for result in ocr_results:
            text = result.get('text', '')
            
            matches = re.finditer(pattern, text)
            for match in matches:
                model_name = match.group(0)
                
                candidates.append({
                    'text': model_name,
                    'bbox': result.get('bbox'),
                    'confidence': result.get('confidence', 0.0),
                    'source': 'pattern_match'
                })
        
        return candidates
    
    def _direct_match_candidates(self, ocr_results: List[Dict]) -> List[Dict]:
        """Try to directly match OCR text against master list"""
        candidates = []
        
        for result in ocr_results:
            text = result.get('text', '').strip()
            if not text:
                continue
            
            # Check if this text is in master list
            for model in self.model_master_list:
                if model.lower() in text.lower() or text.lower() in model.lower():
                    candidates.append({
                        'text': text,
                        'bbox': result.get('bbox'),
                        'confidence': result.get('confidence', 0.0),
                        'source': 'direct_match'
                    })
                    break
        
        return candidates
    
    def _deduplicate_candidates(self, candidates: List[Dict]) -> List[Dict]:
        """Remove duplicate candidates"""
        seen = set()
        unique = []
        
        for candidate in candidates:
            text_normalized = candidate['text'].lower().strip()
            if text_normalized not in seen and text_normalized:
                seen.add(text_normalized)
                unique.append(candidate)
        
        return unique
    
    def _extract_brand_number_models(self, ocr_results: List[Dict]) -> List[Dict]:
        """
        Extract brand + number patterns which are common in tractor models
        e.g., "John Deere 5050D", "Mahindra 575 DI", "Swaraj 855"
        """
        candidates = []
        full_text = ' '.join([r.get('text', '') for r in ocr_results])
        
        # Pattern: Brand name (1-2 words) + 3-4 digit number + optional suffix
        pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(\d{3,4})\s*([A-Z]{0,4})?\b'
        
        matches = re.finditer(pattern, full_text)
        for match in matches:
            model_name = match.group(0).strip()
            if model_name and len(model_name) > 3:
                candidates.append({
                    'text': model_name,
                    'bbox': None,
                    'confidence': 0.7,
                    'source': 'brand_number_pattern'
                })
        
        return candidates
    
    def _enhance_model_name(self, partial_model: str, ocr_results: List[Dict]) -> Optional[str]:
        """
        Try to enhance a partial model name (like "DEERE") with additional context
        to build a more complete model name
        """
        partial_lower = partial_model.lower()
        
        # Find matching brand from our brand list
        matching_brand = None
        for brand in self.BRAND_NAMES:
            if brand.lower() in partial_lower or partial_lower in brand.lower():
                matching_brand = brand
                break
        
        if not matching_brand:
            return partial_model
        
        # Look for numbers near the partial model in OCR results
        full_text = ' '.join([r.get('text', '') for r in ocr_results])
        
        # Find 4-digit tractor model numbers (most common: 5050, 5075, 575, etc.)
        # Prioritize numbers in typical model positions
        numbers = re.findall(r'\b([45]\d{2,3}[A-Z]*)\b', full_text)
        
        # Filter for typical tractor models (4-5xxx range for most brands)
        valid_numbers = [n for n in numbers if re.match(r'^[45]\d{2,3}', n)]
        
        if valid_numbers:
            # Use the first valid number found
            enhanced = f"{matching_brand} {valid_numbers[0]}"
            logger.info(f"Enhanced model name from '{partial_model}' to '{enhanced}'")
            return enhanced
        
        # If no tractor-typical numbers, try any 3-4 digit number but exclude very small ones
        generic_numbers = re.findall(r'\b(\d{3,4})\b', full_text)
        valid_generic = [n for n in generic_numbers if 450 <= int(n) <= 9000]  # Tractor range
        
        if valid_generic:
            enhanced = f"{matching_brand} {valid_generic[0]}"
            logger.info(f"Enhanced model name from '{partial_model}' to '{enhanced}'")
            return enhanced
        
        # If no numbers, at least return the full brand name
        if matching_brand != partial_model:
            logger.info(f"Enhanced model name from '{partial_model}' to '{matching_brand}'")
            return matching_brand
        
        return partial_model
    
    def _get_default_models(self) -> List[str]:

        """Default model master list (example)"""
        return [
            # Mahindra
            "Mahindra 575 DI",
            "Mahindra 585 DI",
            "Mahindra 595 DI",
            "Mahindra 605 DI",
            "Mahindra 475 DI",
            "Mahindra Arjun 605",
            "Mahindra Yuvo 575 DI",
            
            # John Deere
            "John Deere 5050D",
            "John Deere 5055E",
            "John Deere 5075E",
            "John Deere 5310",
            
            # Swaraj
            "Swaraj 855 FE",
            "Swaraj 744 FE",
            "Swaraj 735 FE",
            "Swaraj 843 XM",
            
            # New Holland
            "New Holland 3630 TX",
            "New Holland 4710",
            "New Holland 5620 TX",
            
            # Sonalika
            "Sonalika DI 745 III",
            "Sonalika DI 750 III",
            "Sonalika DI 35 RX",
            
            # Escorts
            "Farmtrac 60",
            "Farmtrac 45",
            "Powertrac 439",
            
            # TAFE
            "TAFE 45 DI",
            "TAFE 5900 DI",
            
            # Others
            "Kubota MU5502",
            "VST Shakti VT 224 DI",
            "Captain 200 DI"
        ]
