"""Utility functions for the extraction pipeline"""

# Lazy imports to avoid circular dependencies
def __getattr__(name):
    if name == 'FuzzyMatcher':
        from .fuzzy_match import FuzzyMatcher
        return FuzzyMatcher
    elif name == 'BBoxUtils':
        from .bbox_utils import BBoxUtils
        return BBoxUtils
    elif name == 'ConfidenceScorer':
        from .scoring import ConfidenceScorer
        return ConfidenceScorer
    raise AttributeError(f"module {__name__} has no attribute {name}")

__all__ = ['FuzzyMatcher', 'BBoxUtils', 'ConfidenceScorer']
