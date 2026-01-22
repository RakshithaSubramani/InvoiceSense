"""
Error Analysis & Diagnostics Framework
Categorizes extraction failures and generates actionable reports.
"""

import json
from collections import defaultdict, Counter
from typing import List, Dict, Any


class ErrorAnalyzer:
    """Track and categorize extraction errors for diagnostics."""
    
    def __init__(self):
        self.error_log = []
        self.error_categories = defaultdict(int)
        self.field_errors = defaultdict(int)
        self.confidence_errors = defaultdict(list)
    
    def log_extraction(self, doc_id: str, result: Dict[str, Any]):
        """
        Log extraction result and categorize any errors.
        
        result: {"fields": {...}, "confidence": 0.xx, ...}
        """
        fields = result.get("fields", {})
        errors = []
        
        # Check each field
        if not fields.get("dealer_name"):
            errors.append("dealer")
            self.field_errors["dealer"] += 1
        
        if not fields.get("model_name"):
            errors.append("model")
            self.field_errors["model"] += 1
        
        if fields.get("horse_power") is None:
            errors.append("hp")
            self.field_errors["hp"] += 1
        
        if fields.get("asset_cost") is None:
            errors.append("cost")
            self.field_errors["cost"] += 1
        
        if not fields.get("signature", {}).get("present"):
            errors.append("signature")
            self.field_errors["signature"] += 1
        
        if not fields.get("stamp", {}).get("present"):
            errors.append("stamp")
            self.field_errors["stamp"] += 1
        
        # Categorize error type
        error_key = " + ".join(errors) if errors else "✅ PASS"
        self.error_categories[error_key] += 1
        
        # Track confidence for failed fields
        conf = result.get("confidence", 0)
        if errors:
            self.confidence_errors[error_key].append({
                "doc_id": doc_id,
                "confidence": conf,
                "num_errors": len(errors)
            })
        
        self.error_log.append({
            "doc_id": doc_id,
            "errors": errors,
            "confidence": conf,
            "fields": fields
        })
    
    def get_summary(self) -> Dict[str, Any]:
        """Return error analysis summary."""
        total_docs = len(self.error_log)
        failed_docs = sum(1 for e in self.error_log if e["errors"])
        
        return {
            "total_documents": total_docs,
            "passed": total_docs - failed_docs,
            "failed": failed_docs,
            "document_level_accuracy": (total_docs - failed_docs) / total_docs if total_docs > 0 else 0,
            "field_error_rates": dict(self.field_errors),
            "error_categories": dict(self.error_categories),
            "confidence_by_error": {
                k: {
                    "avg_confidence": sum(v2["confidence"] for v2 in v) / len(v) if v else 0,
                    "count": len(v)
                }
                for k, v in self.confidence_errors.items()
            }
        }
    
    def get_low_confidence_docs(self, threshold=0.7) -> List[Dict]:
        """Return documents below confidence threshold."""
        return [e for e in self.error_log if e["confidence"] < threshold]
    
    def get_error_distribution(self) -> Dict[str, int]:
        """Return count of each error type."""
        return dict(sorted(self.error_categories.items(), key=lambda x: -x[1]))
    
    def generate_report(self) -> str:
        """Generate human-readable error report."""
        summary = self.get_summary()
        
        report = f"""
╔════════════════════════════════════════════════════════════════╗
║               📋 EXTRACTION ERROR ANALYSIS REPORT              ║
╚════════════════════════════════════════════════════════════════╝

📊 DOCUMENT-LEVEL STATISTICS
─────────────────────────────
  Total Documents:      {summary['total_documents']}
  Passed (All Fields):  {summary['passed']} ({summary['document_level_accuracy']:.1%})
  Failed:               {summary['failed']}

🔍 FIELD-LEVEL ERROR BREAKDOWN
─────────────────────────────
"""
        for field, count in summary['field_error_rates'].items():
            pct = (count / summary['total_documents']) * 100 if summary['total_documents'] > 0 else 0
            report += f"  {field.upper():12} - {count:3} errors ({pct:5.1f}%)\n"
        
        report += "\n🚨 TOP ERROR CATEGORIES\n─────────────────────────────\n"
        for category, count in sorted(summary['error_categories'].items(), key=lambda x: -x[1])[:8]:
            pct = (count / summary['total_documents']) * 100
            status = "✅" if "PASS" in category else "❌"
            report += f"  {status} {category:30} - {count:3} ({pct:5.1f}%)\n"
        
        report += "\n💡 CONFIDENCE BY ERROR PATTERN\n─────────────────────────────\n"
        for category, stats in summary['confidence_by_error'].items():
            if "PASS" not in category:
                report += f"  {category:30} - Avg Conf: {stats['avg_confidence']:.3f} (n={stats['count']})\n"
        
        return report


class ConfidenceCalibrator:
    """Calibrate confidence thresholds for optimal accuracy."""
    
    @staticmethod
    def calibrate_field_threshold(scores: List[float], accuracies: List[bool]) -> Dict[str, Any]:
        """
        Find optimal threshold for a field given scores and ground truth.
        scores: list of confidence scores [0, 1]
        accuracies: list of bools indicating correctness
        """
        if not scores:
            return {}
        
        results = []
        for threshold in [0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]:
            predictions = [s >= threshold for s in scores]
            
            if sum(predictions) == 0:
                continue
            
            # Precision on confident predictions
            correct_confident = sum(
                p and a for p, a in zip(predictions, accuracies)
            )
            precision = correct_confident / sum(predictions) if sum(predictions) > 0 else 0
            
            # Recall (coverage)
            recall = sum(predictions) / len(predictions)
            
            results.append({
                "threshold": threshold,
                "precision": precision,
                "recall": recall,
                "f1": 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            })
        
        return sorted(results, key=lambda x: x["f1"], reverse=True)[0] if results else {}
    
    @staticmethod
    def get_calibration_report(calibrations: Dict[str, Dict]) -> str:
        """Generate calibration report for all fields."""
        report = "\n╔════════════════════════════════════════════════════════════════╗\n"
        report += "║         🎯 CONFIDENCE THRESHOLD CALIBRATION REPORT             ║\n"
        report += "╚════════════════════════════════════════════════════════════════╝\n\n"
        
        for field, cal in calibrations.items():
            if not cal:
                continue
            report += f"Field: {field.upper()}\n"
            report += f"  Optimal Threshold: {cal['threshold']:.2f}\n"
            report += f"  Precision:         {cal['precision']:.3f}\n"
            report += f"  Recall (Coverage): {cal['recall']:.3f}\n"
            report += f"  F1-Score:          {cal['f1']:.3f}\n\n"
        
        return report
