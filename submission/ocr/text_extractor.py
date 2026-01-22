"""
OCR text extraction module with PaddleOCR and Tesseract support
Handles multilingual text extraction (English, Hindi, Gujarati)
"""

# CRITICAL: Set TESSDATA_PREFIX before any other imports
import os
if 'TESSDATA_PREFIX' not in os.environ:
    tesseract_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for path in tesseract_paths:
        if os.path.exists(path):
            # TESSDATA_PREFIX should point directly to tessdata folder
            tessdata_path = os.path.join(os.path.dirname(path), 'tessdata')
            if os.path.exists(tessdata_path):
                os.environ['TESSDATA_PREFIX'] = tessdata_path
            break

import logging
from typing import List, Dict, Optional, Tuple
import numpy as np

logger = logging.getLogger(__name__)


class TextExtractor:
    """Extract text from images using OCR engines"""
    
    def __init__(
        self, 
        use_paddle: bool = False,  # Disabled - PaddleOCR has OneDNN incompatibility on Windows
        use_tesseract: bool = True,
        languages: List[str] = ['eng']  # Default to English only for Tesseract
    ):
        """
        Initialize OCR text extractor
        
        Args:
            use_paddle: Use PaddleOCR (recommended)
            use_tesseract: Use Tesseract as fallback
            languages: List of language codes ('en', 'hi', etc.)
        """
        self.use_paddle = use_paddle
        self.use_tesseract = use_tesseract
        self.languages = languages
        
        self.paddle_ocr = None
        self.tesseract_available = False
        
        # Initialize PaddleOCR
        if self.use_paddle:
            try:
                from paddleocr import PaddleOCR
                
                # Initialize with multilingual support
                self.paddle_ocr = PaddleOCR(
                    use_angle_cls=True,  # Enable text orientation detection
                    lang='en',  # Primary language
                    use_gpu=False,  # Set to True if GPU available
                    show_log=False
                )
                logger.info("PaddleOCR initialized successfully")
            except ImportError:
                logger.warning("PaddleOCR not available. Install with: pip install paddleocr")
                self.paddle_ocr = None
        
        # Initialize Tesseract
        if self.use_tesseract:
            try:
                import pytesseract
                import os
                
                # Set TESSDATA_PREFIX FIRST before any Tesseract operations
                tesseract_paths = [
                    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                ]
                
                tesseract_found = False
                for path in tesseract_paths:
                    if os.path.exists(path):
                        # Set environment variable BEFORE setting tesseract_cmd
                        tesseract_dir = os.path.dirname(path)
                        tessdata_dir = os.path.join(tesseract_dir, 'tessdata')
                        
                        if os.path.exists(tessdata_dir):
                            # Set TESSDATA_PREFIX WITHOUT trailing separator
                            os.environ['TESSDATA_PREFIX'] = tessdata_dir
                            logger.info(f"Set TESSDATA_PREFIX to: {os.environ['TESSDATA_PREFIX']}")
                        
                        # Now set the tesseract command path
                        pytesseract.pytesseract.tesseract_cmd = path
                        tesseract_found = True
                        break
                
                # Test if tesseract is available
                if tesseract_found:
                    try:
                        pytesseract.get_tesseract_version()
                        self.tesseract_available = True
                        logger.info("Tesseract initialized successfully")
                    except Exception as e:
                        logger.warning(f"Tesseract test failed: {e}, but continuing...")
                        self.tesseract_available = True
                else:
                    self.tesseract_available = True
                    logger.info("Using system Tesseract installation")
                    
            except Exception as e:
                logger.warning(f"Tesseract not available: {e}")
                self.tesseract_available = False
    
    def extract_text_paddle(
        self, 
        image: np.ndarray
    ) -> List[Dict]:
        """
        Extract text using PaddleOCR
        
        Args:
            image: Input image as numpy array
            
        Returns:
            List of detection results with bbox, text, and confidence
        """
        if self.paddle_ocr is None:
            raise RuntimeError("PaddleOCR not initialized")
        
        results = []
        
        try:
            # Run OCR
            ocr_result = self.paddle_ocr.ocr(image, cls=True)
            
            if not ocr_result or not ocr_result[0]:
                logger.warning("No text detected by PaddleOCR")
                return results
            
            # Parse results
            for line in ocr_result[0]:
                bbox_points = line[0]  # [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
                text_info = line[1]  # (text, confidence)
                
                text = text_info[0]
                confidence = text_info[1]
                
                # Convert bbox points to [x1, y1, x2, y2] format
                x_coords = [p[0] for p in bbox_points]
                y_coords = [p[1] for p in bbox_points]
                bbox = [
                    int(min(x_coords)),
                    int(min(y_coords)),
                    int(max(x_coords)),
                    int(max(y_coords))
                ]
                
                results.append({
                    'text': text,
                    'bbox': bbox,
                    'confidence': float(confidence),
                    'source': 'paddle'
                })
            
            logger.info(f"PaddleOCR extracted {len(results)} text regions")
            
        except Exception as e:
            logger.error(f"PaddleOCR extraction failed: {e}")
            raise
        
        return results
    
    def extract_text_tesseract(
        self, 
        image: np.ndarray
    ) -> List[Dict]:
        """
        Extract text using Tesseract
        
        Args:
            image: Input image as numpy array
            
        Returns:
            List of detection results with bbox, text, and confidence
        """
        if not self.tesseract_available:
            raise RuntimeError("Tesseract not available")
        
        import pytesseract
        from PIL import Image
        
        results = []
        
        try:
            # Convert to PIL Image
            pil_image = Image.fromarray(image)
            
            # Get detailed OCR data
            lang_string = '+'.join(self.languages)
            data = pytesseract.image_to_data(
                pil_image,
                lang=lang_string,
                output_type=pytesseract.Output.DICT
            )
            
            # Parse results
            n_boxes = len(data['text'])
            for i in range(n_boxes):
                text = data['text'][i].strip()
                conf = int(data['conf'][i])
                
                # Skip empty text or low confidence
                if not text or conf < 0:
                    continue
                
                x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                bbox = [x, y, x + w, y + h]
                
                results.append({
                    'text': text,
                    'bbox': bbox,
                    'confidence': conf / 100.0,  # Normalize to 0-1
                    'source': 'tesseract'
                })
            
            logger.info(f"Tesseract extracted {len(results)} text regions")
            
        except Exception as e:
            logger.error(f"Tesseract extraction failed: {e}")
            raise
        
        return results
    
    def extract(
        self, 
        image: np.ndarray,
        use_both: bool = False
    ) -> Dict[str, any]:
        """
        Extract text from image using configured OCR engine(s)
        
        Args:
            image: Input image as numpy array
            use_both: Extract with both engines for consistency check
            
        Returns:
            Dictionary containing OCR results and metadata
        """
        results = {
            'paddle_results': [],
            'tesseract_results': [],
            'combined_results': [],
            'ocr_confidence': 0.0
        }
        
        # Extract with PaddleOCR
        if self.paddle_ocr is not None:
            try:
                paddle_results = self.extract_text_paddle(image)
                results['paddle_results'] = paddle_results
                results['combined_results'] = paddle_results
            except Exception as e:
                logger.error(f"PaddleOCR failed: {e}")
        
        # Extract with Tesseract (if requested or as fallback)
        if use_both or (not results['paddle_results'] and self.tesseract_available):
            try:
                tesseract_results = self.extract_text_tesseract(image)
                results['tesseract_results'] = tesseract_results
                
                if not results['combined_results']:
                    results['combined_results'] = tesseract_results
            except Exception as e:
                logger.error(f"Tesseract failed: {e}")
        
        # Calculate average confidence
        if results['combined_results']:
            confidences = [r['confidence'] for r in results['combined_results']]
            results['ocr_confidence'] = sum(confidences) / len(confidences)
        
        return results
    
    def get_full_text(
        self, 
        ocr_results: List[Dict],
        join_with: str = ' '
    ) -> str:
        """
        Concatenate all extracted text
        
        Args:
            ocr_results: List of OCR detection results
            join_with: String to join text segments
            
        Returns:
            Full extracted text
        """
        texts = [r['text'] for r in ocr_results if r.get('text')]
        return join_with.join(texts)
    
    def filter_by_confidence(
        self, 
        ocr_results: List[Dict],
        min_confidence: float = 0.5
    ) -> List[Dict]:
        """
        Filter OCR results by confidence threshold
        
        Args:
            ocr_results: List of OCR results
            min_confidence: Minimum confidence to keep
            
        Returns:
            Filtered results
        """
        return [
            r for r in ocr_results 
            if r.get('confidence', 0.0) >= min_confidence
        ]
