"""
PDF ingestion module for converting PDF documents to images
Supports single and multi-page PDFs
"""

import os
from typing import List, Tuple
from pathlib import Path
import logging

try:
    from pdf2image import convert_from_path
    from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class PDFLoader:
    """Convert PDF documents to images for processing"""
    
    def __init__(self, dpi: int = 300, output_format: str = 'RGB'):
        """
        Initialize PDF loader
        
        Args:
            dpi: Resolution for PDF to image conversion (default: 300)
            output_format: Image color format (RGB, L for grayscale)
        """
        if not PDF2IMAGE_AVAILABLE:
            raise ImportError(
                "pdf2image is not installed. "
                "Install it with: pip install pdf2image"
            )
        
        self.dpi = dpi
        self.output_format = output_format
        logger.info(f"PDFLoader initialized with DPI={dpi}, format={output_format}")
    
    def load_pdf(
        self, 
        pdf_path: str,
        first_page: int = None,
        last_page: int = None
    ) -> List[np.ndarray]:
        """
        Convert PDF to list of images
        
        Args:
            pdf_path: Path to PDF file
            first_page: Optional first page to convert (1-indexed)
            last_page: Optional last page to convert (1-indexed)
            
        Returns:
            List of images as numpy arrays
            
        Raises:
            FileNotFoundError: If PDF file doesn't exist
            PDFInfoNotInstalledError: If poppler is not installed
        """
        pdf_path = Path(pdf_path)
        
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        logger.info(f"Loading PDF: {pdf_path}")
        
        try:
            # Convert PDF pages to images
            images = convert_from_path(
                str(pdf_path),
                dpi=self.dpi,
                fmt=self.output_format.lower(),
                first_page=first_page,
                last_page=last_page
            )
            
            logger.info(f"Converted {len(images)} pages from PDF")
            
            # Convert PIL images to numpy arrays
            image_arrays = [np.array(img) for img in images]
            
            return image_arrays
            
        except PDFInfoNotInstalledError:
            logger.error(
                "Poppler not found. Install it:\n"
                "  Windows: Download from https://github.com/oschwartz10612/poppler-windows/releases/\n"
                "  Linux: sudo apt-get install poppler-utils\n"
                "  Mac: brew install poppler"
            )
            raise
        except PDFPageCountError as e:
            logger.error(f"Error reading PDF pages: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error loading PDF: {e}")
            raise
    
    def load_single_page(
        self, 
        pdf_path: str, 
        page_number: int = 1
    ) -> np.ndarray:
        """
        Load a single page from PDF
        
        Args:
            pdf_path: Path to PDF file
            page_number: Page number to load (1-indexed)
            
        Returns:
            Image as numpy array
        """
        images = self.load_pdf(
            pdf_path,
            first_page=page_number,
            last_page=page_number
        )
        
        if not images:
            raise ValueError(f"Failed to load page {page_number} from {pdf_path}")
        
        return images[0]
    
    def save_images(
        self, 
        images: List[np.ndarray], 
        output_dir: str,
        prefix: str = "page"
    ) -> List[str]:
        """
        Save images to disk
        
        Args:
            images: List of image arrays
            output_dir: Directory to save images
            prefix: Filename prefix
            
        Returns:
            List of saved file paths
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        saved_paths = []
        
        for idx, img_array in enumerate(images, start=1):
            filename = f"{prefix}_{idx:03d}.png"
            filepath = output_dir / filename
            
            # Convert numpy array to PIL Image and save
            img = Image.fromarray(img_array)
            img.save(filepath)
            
            saved_paths.append(str(filepath))
            logger.debug(f"Saved image: {filepath}")
        
        logger.info(f"Saved {len(saved_paths)} images to {output_dir}")
        return saved_paths
    
    def get_page_count(self, pdf_path: str) -> int:
        """
        Get number of pages in PDF without loading all images
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Number of pages
        """
        try:
            from pdf2image import pdfinfo_from_path
            info = pdfinfo_from_path(pdf_path)
            return info.get('Pages', 0)
        except Exception as e:
            logger.warning(f"Could not get page count, loading PDF: {e}")
            # Fallback: load and count
            images = self.load_pdf(pdf_path)
            return len(images)
    
    def preprocess_image(
        self, 
        image: np.ndarray,
        enhance_contrast: bool = True,
        denoise: bool = False
    ) -> np.ndarray:
        """
        Preprocess image for better OCR results
        
        Args:
            image: Input image array
            enhance_contrast: Whether to enhance contrast
            denoise: Whether to apply denoising
            
        Returns:
            Preprocessed image
        """
        from PIL import ImageEnhance
        
        img = Image.fromarray(image)
        
        # Enhance contrast
        if enhance_contrast:
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.5)
        
        # Denoise (simple median filter)
        if denoise:
            from PIL import ImageFilter
            img = img.filter(ImageFilter.MedianFilter(size=3))
        
        return np.array(img)
