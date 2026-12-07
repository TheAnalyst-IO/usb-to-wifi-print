import logging
from pathlib import Path
from typing import List, Tuple, Generator, Optional, Dict, Any
from PIL import Image
import pypdfium2

logger = logging.getLogger("print_bridge.pdf_handler")

class PDFHandler:
    """Handles PDF validation, page-range parsing, and high-DPI rasterization."""

    @staticmethod
    def parse_page_range(range_str: Optional[str], total_pages: int) -> List[int]:
        """
        Parses page range syntax (e.g. 'all', '1-3', '2', '1,3,5-7') into 0-indexed page indices.
        Throws ValueError on invalid syntax or out-of-bounds page numbers.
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
                    raise ValueError(f"Page {start} exceeds total pages ({total_pages}).")

                # Clamp end to total_pages
                actual_end = min(end, total_pages)
                for p in range(start, actual_end + 1):
                    indices.add(p - 1)
            else:
                try:
                    p = int(part)
                except ValueError:
                    raise ValueError(f"Non-numeric page number: '{part}'")
                if p < 1 or p > total_pages:
                    raise ValueError(f"Page {p} is out of bounds (1 - {total_pages}).")
                indices.add(p - 1)

        result = sorted(list(indices))
        if not result:
            raise ValueError("Page range resulted in zero printable pages.")
        return result

    @staticmethod
    def get_pdf_info(file_path: Path) -> Dict[str, Any]:
        """Inspects PDF and returns page count and primary orientation."""
        doc = pypdfium2.PdfDocument(str(file_path))
        try:
            total_pages = len(doc)
            rec_orientation = "portrait"
            if total_pages > 0:
                first_page = doc[0]
                w, h = first_page.get_size()
                if w > h:
                    rec_orientation = "landscape"
            return {
                "total_pages": total_pages,
                "recommended_orientation": rec_orientation
            }
        finally:
            doc.close()

    @staticmethod
    def render_pdf_pages(
        file_path: Path,
        page_range_str: Optional[str] = None,
        color_mode: str = "color",
        dpi: int = 300
    ) -> Generator[Tuple[int, Image.Image], None, None]:
        """
        Yields (page_index_1_based, PIL.Image) rendered at specified DPI.
        Safely releases PDF handle upon completion or exception.
        """
        doc = pypdfium2.PdfDocument(str(file_path))
        try:
            total_pages = len(doc)
            page_indices = PDFHandler.parse_page_range(page_range_str, total_pages)
            scale = dpi / 72.0

            for idx in page_indices:
                page = doc[idx]
                pil_img = page.render(scale=scale).to_pil()

                if color_mode == "grayscale":
                    pil_img = pil_img.convert("L").convert("RGB")
                elif pil_img.mode != "RGB":
                    pil_img = pil_img.convert("RGB")

                yield (idx + 1, pil_img)
        finally:
            doc.close()
