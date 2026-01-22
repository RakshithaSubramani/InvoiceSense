"""
Fuzzy matching utility for dealer and model name matching
"""

import logging
from typing import List, Tuple, Optional

try:
    from rapidfuzz import fuzz
except ImportError:
    from fuzzywuzzy import fuzz

logger = logging.getLogger(__name__)


class FuzzyMatcher:
    """Fuzzy string matching using Levenshtein distance"""
    
    def __init__(self, threshold: float = 90.0):
        """
        Initialize fuzzy matcher
        
        Args:
            threshold: Minimum match score (0-100) to accept a match
        """
        self.threshold = threshold
    
    def match_dealer_name(
        self,
        text: str,
        dealer_list: List[str]
    ) -> Tuple[Optional[str], float]:
        """
        Match text against dealer name list using fuzzy matching
        
        Args:
            text: Text to match
            dealer_list: List of valid dealer names
            
        Returns:
            Tuple of (matched_name, confidence_score)
        """
        if not text or not dealer_list:
            return None, 0.0
        
        text = text.strip().lower()
        best_match = None
        best_score = 0.0
        
        for dealer in dealer_list:
            dealer_lower = str(dealer).strip().lower()
            # Use token_set_ratio for partial matching (handles extra words)
            score = fuzz.token_set_ratio(text, dealer_lower)
            
            if score > best_score:
                best_score = score
                best_match = dealer if score >= self.threshold else None
        
        return best_match, best_score
    
    def match_model_name(
        self,
        text: str,
        model_list: List[str]
    ) -> Tuple[Optional[str], float]:
        """
        Match text against model name list using fuzzy matching
        
        Args:
            text: Text to match
            model_list: List of valid model names
            
        Returns:
            Tuple of (matched_name, confidence_score)
        """
        if not text or not model_list:
            return None, 0.0
        
        text = text.strip().lower()
        best_match = None
        best_score = 0.0
        
        for model in model_list:
            model_lower = str(model).strip().lower()
            # Use ratio for more strict matching (exact substring)
            score = fuzz.ratio(text, model_lower)
            
            if score > best_score:
                best_score = score
                best_match = model if score >= self.threshold else None
        
        return best_match, best_score
    
    def find_best_match(
        self,
        text: str,
        candidates: List[str],
        partial: bool = False
    ) -> Tuple[Optional[str], float]:
        """
        Generic fuzzy match against any candidate list
        
        Args:
            text: Text to match
            candidates: List of candidate strings
            partial: If True, use token_set_ratio (partial matching)
                    If False, use ratio (exact substring matching)
            
        Returns:
            Tuple of (matched_value, confidence_score)
        """
        if not text or not candidates:
            return None, 0.0
        
        text = text.strip().lower()
        best_match = None
        best_score = 0.0
        
        for candidate in candidates:
            candidate_lower = str(candidate).strip().lower()
            
            if partial:
                score = fuzz.token_set_ratio(text, candidate_lower)
            else:
                score = fuzz.ratio(text, candidate_lower)
            
            if score > best_score:
                best_score = score
                best_match = candidate if score >= self.threshold else None
        
        return best_match, best_score
