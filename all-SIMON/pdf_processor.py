"""
PDF processing module - converts PDFs to high-resolution PNG images.
"""
import logging
import shutil
import tempfile
from pathlib import Path
from typing import List, Dict, Any
import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


class PDFProcessor:
    """Handle PDF to image conversion."""

    def __init__(self, dpi: int = 150, max_pages: int = 10):
        """
        Initialize PDF processor.

        Args:
            dpi: Resolution for PDF→image conversion
            max_pages: Maximum pages to process per PDF
        """
        self.dpi = dpi
        self.max_pages = max_pages
        self.zoom = dpi / 72.0  # PyMuPDF uses 72 DPI as base

    def pdf_to_images(self, pdf_path: Path) -> List[Path]:
        """
        Convert PDF to PNG images.

        Args:
            pdf_path: Path to PDF file

        Returns:
            List of paths to generated PNG images
        """
        pdf_stem = pdf_path.stem
        temp_dir = Path(tempfile.gettempdir()) / "te_pdf_images" / pdf_stem
        temp_dir.mkdir(parents=True, exist_ok=True)

        doc = None
        try:
            doc = fitz.open(pdf_path)
            num_pages = min(len(doc), self.max_pages)

            image_paths = []
            for page_num in range(num_pages):
                page = doc[page_num]

                # Render page to image
                mat = fitz.Matrix(self.zoom, self.zoom)
                pix = page.get_pixmap(matrix=mat, alpha=False)

                # Save as PNG
                image_path = temp_dir / f"{pdf_stem}_page_{page_num:03d}.png"
                pix.save(image_path)
                image_paths.append(image_path)

                logger.debug(f"Extracted page {page_num} from {pdf_path}")

            doc.close()
            logger.info(f"Converted {pdf_path} to {len(image_paths)} images")
            return image_paths

        except Exception as e:
            logger.error(f"Failed to convert PDF {pdf_path}: {e}")
            # Fecha o documento se ele chegou a ser aberto
            if doc is not None:
                try:
                    doc.close()
                except Exception:
                    pass
            # Remove a pasta temporária órfã criada antes da falha
            self._remove_temp_dir(temp_dir)
            raise

    def get_image_bytes(self, image_path: Path) -> bytes:
        """
        Read image file as bytes.

        Args:
            image_path: Path to image file

        Returns:
            Image data as bytes
        """
        try:
            with open(image_path, 'rb') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read image {image_path}: {e}")
            raise

    def cleanup_temp_images(self, image_paths: List[Path]) -> None:
        """
        Clean up temporary image files and their parent directory.

        Args:
            image_paths: List of image paths to delete
        """
        if not image_paths:
            return

        parent_dirs = set()
        for image_path in image_paths:
            parent_dirs.add(image_path.parent)
            try:
                image_path.unlink()
            except Exception as e:
                logger.warning(f"Failed to delete temp image {image_path}: {e}")

        # Remove a(s) pasta(s) pai, se estiverem vazias
        for parent_dir in parent_dirs:
            self._remove_temp_dir(parent_dir)

    def _remove_temp_dir(self, temp_dir: Path) -> None:
        """
        Safely remove a temporary directory, whether empty or not.

        Args:
            temp_dir: Directory path to remove
        """
        try:
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
                logger.debug(f"Removed temp directory: {temp_dir}")
        except Exception as e:
            logger.warning(f"Failed to remove temp directory {temp_dir}: {e}")
