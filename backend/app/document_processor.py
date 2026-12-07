import logging
from pathlib import Path
from typing import Generator, Tuple, Optional, List, Dict, Any
from PIL import Image, ImageOps
import fitz  # PyMuPDF

logger = logging.getLogger("canon_print.document_processor")

class DocumentProcessor:
    """
    Renders PDF, JPG, and PNG documents to high-resolution (300 DPI)
    24-bit RGB PIL images suitable for the Windows GDI Print Spooler.
    """

    @staticmethod
    def parse_page_range(range_str: Optional[str], total_pages: int) -> List[int]:
        """
        Parses page range syntax (e.g. 'all', '1-3', '2', '1,3,5-7') into 0-indexed page indices.
        Raises ValueError on invalid syntax or out-of-bounds page numbers.
        """
        if not range_str or range_str.strip().lower() in ("", "all", "*"):
            return list(range(total_pages))

        clean_str = range_str.replace(" ", "")
        indices = set()
        parts = clean_str.split(",")

        for part in parts:
            if not part:
                continue
            if "-" in part:
                tokens = part.split("-")
                if len(tokens) != 2:
                    raise ValueError(f"Invalid range format: '{part}'")
                try:
                    start = int(tokens[0])
                    end = int(tokens[1])
                except ValueError:
                    raise ValueError(f"Non-numeric values in page range: '{part}'")

                if start < 1 or end < 1:
                    raise ValueError("Page numbers must be 1 or greater.")
                if start > end:
                    raise ValueError(f"Range start ({start}) cannot exceed end ({end}).")
                if start > total_pages:
                    raise ValueError(f"Page {start} exceeds total document pages ({total_pages}).")

                actual_end = min(end, total_pages)
                for p in range(start, actual_end + 1):
                    indices.add(p - 1)
            else:
                try:
                    p = int(part)
                except ValueError:
                    raise ValueError(f"Non-numeric page number: '{part}'")
                if p < 1 or p > total_pages:
                    raise ValueError(f"Page {p} is out of bounds (1 to {total_pages}).")
                indices.add(p - 1)

        result = sorted(list(indices))
        if not result:
            raise ValueError("Page range resulted in zero printable pages.")
        return result

    @staticmethod
    def get_document_info(file_path: Path) -> Dict[str, Any]:
        """Inspects document and returns page count and natural orientation."""
        ext = file_path.suffix.lower()
        if ext == ".pdf":
            doc = fitz.open(file_path)
            try:
                page_count = len(doc)
                rec_orientation = "portrait"
                if page_count > 0:
                    page = doc[0]
                    rect = page.rect
                    if rect.width > rect.height:
                        rec_orientation = "landscape"
                return {
                    "file_type": "PDF",
                    "page_count": page_count,
                    "recommended_orientation": rec_orientation
                }
            finally:
                doc.close()
        elif ext in (".jpg", ".jpeg", ".png"):
            with Image.open(file_path) as raw_img:
                img = ImageOps.exif_transpose(raw_img)
                w, h = img.size
                return {
                    "file_type": "IMAGE",
                    "page_count": 1,
                    "recommended_orientation": "landscape" if w > h else "portrait"
                }
        else:
            raise ValueError(f"Unsupported document format: {ext}")

    @staticmethod
    def render_pages_for_printing(
        file_path: Path,
        color_mode: str = "color",
        page_range: Optional[str] = None,
        dpi: int = 300
    ) -> Generator[Tuple[int, Image.Image], None, None]:
        """
        Yields (page_number_1_based, PIL.Image) rendered at specified DPI.
        Handles PDF rendering via PyMuPDF and images via Pillow.
        Guarantees safe release of all underlying file handles.
        """
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            doc = fitz.open(file_path)
            try:
                total_pages = len(doc)
                page_indices = DocumentProcessor.parse_page_range(page_range, total_pages)

                for idx in page_indices:
                    page = doc[idx]
                    pix = page.get_pixmap(dpi=dpi)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

                    if color_mode == "grayscale":
                        img = img.convert("L").convert("RGB")

                    yield (idx + 1, img)
            finally:
                doc.close()

        elif ext in (".jpg", ".jpeg", ".png"):
            with Image.open(file_path) as raw_img:
                img = ImageOps.exif_transpose(raw_img)

                # Composite transparency over solid white
                if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                    alpha_img = img.convert("RGBA")
                    bg = Image.new("RGB", alpha_img.size, (255, 255, 255))
                    bg.paste(alpha_img, mask=alpha_img.split()[3])
                    img = bg
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                else:
                    img = img.copy()

                if color_mode == "grayscale":
                    img = img.convert("L").convert("RGB")

                yield (1, img)

        else:
            raise ValueError(f"Unsupported file format: {ext}")
