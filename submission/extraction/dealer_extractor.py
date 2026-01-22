"""
Dealer name extraction with fuzzy matching against master list
"""

import re
import logging
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger(__name__)


class DealerExtractor:
    """Extract and match dealer names from invoice text"""
    
    # Common dealer-related keywords
    DEALER_KEYWORDS = [
        'dealer', 'authorized dealer', 'dealership',
        'distributor', 'agent', 'seller', 'vendor',
        'डीलर', 'अधिकृत डीलर',  # Hindi
        'વિતરક', 'ડીલર'  # Gujarati
    ]
    
    def __init__(
        self, 
        dealer_master_list: Optional[List[str]] = None,
        fuzzy_threshold: float = 90.0
    ):
        """
        Initialize dealer extractor
        
        Args:
            dealer_master_list: List of valid dealer names to match against
            fuzzy_threshold: Minimum fuzzy match score (0-100)
        """
        from utils.fuzzy_match import FuzzyMatcher
        
        self.dealer_master_list = dealer_master_list or self._get_default_dealers()
        # Lower threshold to catch more variants; final confidence is scaled to 0-1
        self.fuzzy_matcher = FuzzyMatcher(threshold=fuzzy_threshold or 75.0)
        
        logger.info(f"DealerExtractor initialized with {len(self.dealer_master_list)} dealers")
    
    def extract(
        self, 
        ocr_results: List[Dict],
        return_candidates: bool = False
    ) -> Dict[str, any]:
        """
        Extract dealer name from OCR results
        
        Args:
            ocr_results: List of OCR detections with 'text', 'bbox', 'confidence'
            return_candidates: Whether to return all candidates found
            
        Returns:
            Dictionary with dealer_name, confidence, bbox, and optionally candidates
        """
        # Find candidate dealer names
        candidates = self._find_dealer_candidates(ocr_results)
        
        if not candidates:
            logger.warning("No dealer candidates found")
            return {
                'dealer_name': None,
                'confidence': 0.0,
                'bbox': None,
                'extraction_method': 'keyword_search',
                'candidates': [] if return_candidates else None
            }
        
        # Match against master list
        best_match = None
        best_score = 0.0
        best_candidate = None
        best_candidate_text = None
        
        for candidate in candidates:
            matched_dealer, score = self.fuzzy_matcher.match_dealer_name(
                candidate['text'],
                self.dealer_master_list
            )
            
            if score > best_score:
                best_score = score
                best_match = matched_dealer
                best_candidate = candidate
                best_candidate_text = candidate['text']

        # If no master match met threshold, fall back to best candidate text with a penalty
        if best_match is None and best_candidate_text is not None:
            best_match = best_candidate_text
            best_score = best_score * 0.6  # down-weight fallback
        
        # Normalize score to 0-1 range (fuzzy matcher returns 0-100)
        normalized_score = min(1.0, max(0.0, best_score / 100.0))
        
        result = {
            'dealer_name': best_match,
            'confidence': normalized_score,
            'bbox': best_candidate['bbox'] if best_candidate else None,
            'extraction_method': 'fuzzy_match',
            'ocr_confidence': best_candidate.get('confidence', 0.0) if best_candidate else 0.0
        }
        
        if return_candidates:
            result['candidates'] = candidates
        
        logger.info(f"Extracted dealer: {best_match} (confidence: {normalized_score:.2f})")
        
        return result
    
    def _find_dealer_candidates(
        self, 
        ocr_results: List[Dict]
    ) -> List[Dict]:
        """
        Find potential dealer names using keyword proximity
        
        Args:
            ocr_results: List of OCR detections
            
        Returns:
            List of candidate dealer names with metadata
        """
        candidates = []
        
        for i, result in enumerate(ocr_results):
            text = result.get('text', '').strip()
            if not text:
                continue
            
            # Check if this text contains dealer keywords
            text_lower = text.lower()
            contains_keyword = any(
                keyword in text_lower 
                for keyword in self.DEALER_KEYWORDS
            )
            
            if contains_keyword:
                # Extract dealer name from this line or nearby lines
                dealer_text = self._extract_dealer_from_line(text)
                
                # Also check next few lines
                context_lines = []
                for j in range(i + 1, min(i + 4, len(ocr_results))):
                    context_lines.append(ocr_results[j].get('text', ''))
                
                if context_lines:
                    combined_text = ' '.join([dealer_text] + context_lines)
                    dealer_text = self._clean_dealer_name(combined_text)
                
                if dealer_text:
                    candidates.append({
                        'text': dealer_text,
                        'bbox': result.get('bbox'),
                        'confidence': result.get('confidence', 0.0),
                        'source': 'keyword_match'
                    })
        
        # Also try pattern-based extraction
        pattern_candidates = self._extract_by_pattern(ocr_results)
        candidates.extend(pattern_candidates)
        
        # Remove duplicates
        candidates = self._deduplicate_candidates(candidates)
        
        return candidates
    
    def _extract_dealer_from_line(self, line: str) -> str:
        """Extract dealer name from a line containing dealer keyword"""
        # Remove the keyword itself
        line_clean = line
        for keyword in self.DEALER_KEYWORDS:
            line_clean = re.sub(
                r'\b' + re.escape(keyword) + r'\b',
                '',
                line_clean,
                flags=re.IGNORECASE
            )
        
        # Extra cleanup: trim leading "for", "by", etc.
        line_clean = re.sub(r'^\s*(for|by|from|the|a)\s+', '', line_clean, flags=re.IGNORECASE)
        
        return self._clean_dealer_name(line_clean)
    
    def _clean_dealer_name(self, text: str) -> str:
        """Clean and normalize dealer name"""
        # Remove special characters but keep company name indicators
        text = re.sub(r'[^\w\s\.\,\(\)\-]', ' ', text)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Remove common prefixes and noise words
        remove_patterns = [
            r'\b(authorized|official|phone|tel|address|for|by|from|the)\b',
            r'^\s*[-:]\s*',  # Leading dashes or colons
        ]
        for pattern in remove_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        
        text = ' '.join(text.split()).strip()
        
        # Capitalize first letter of each word for consistency
        text = ' '.join(word.capitalize() for word in text.split())
        
        return text
    
    def _extract_by_pattern(self, ocr_results: List[Dict]) -> List[Dict]:
        """
        Extract dealer names using common patterns
        e.g., "XYZ Tractors Pvt Ltd", "ABC Dealership"
        """
        candidates = []
        
        # Pattern for company names
        company_pattern = r'\b([A-Z][a-z]*(?:\s+[A-Z][a-z]*)*(?:\s+(?:Pvt\.?|Ltd\.?|Inc\.?|Corp\.?|Private|Limited))+)\b'
        
        full_text = ' '.join([r.get('text', '') for r in ocr_results])
        
        matches = re.finditer(company_pattern, full_text)
        for match in matches:
            company_name = match.group(1)
            
            # Check if it looks like a dealer name (contains tractor, auto, etc.)
            if any(word in company_name.lower() for word in ['tractor', 'auto', 'motor', 'vehicle']):
                candidates.append({
                    'text': company_name,
                    'bbox': None,  # Don't have exact bbox from combined text
                    'confidence': 0.7,
                    'source': 'pattern_match'
                })
        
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
    
    def _get_default_dealers(self) -> List[str]:
        """Default dealer master list (example)"""
        return [
            "ABC Tractors Pvt Ltd",
            "Mahindra Sales & Service",
            "John Deere Authorized Dealer",
            "Escorts Tractor Agency",
            "Sonalika Tractors Distributor",
            "Swaraj Mazda Dealership",
            "New Holland Agriculture",
            "Kubota Farm Solutions",
            "TAFE Motors and Tractors Ltd",
            "Indo Farm Equipment Ltd",
            "Preet Tractors Agency",
            "Farmtrac Tractor India",
            "VST Tillers Tractors Ltd",
            "Standard Farm Equipment",
            "Captain Tractors Pvt Ltd"
        ]
