import io
import os
import base64
from pathlib import Path
from typing import List, Dict, Any, Generator, Optional
from PIL import Image, ImageOps, ImageDraw, ImageFont
import pypdfium2

class DocumentProcessor:
    """
    Handles PDF, image, and text document inspection, preview generation,
    and high-resolution rendering for Windows printing spoolers.
    """

    @staticmethod
    def get_document_info(file_path: Path) -> Dict[str, Any]:
        """
        Inspects document and generates web preview(s).
        Returns metadata including page count, file size, recommended orientation,
        and preview images (base64 data URIs).
        """
        ext = file_path.suffix.lower()
        file_size_bytes = file_path.stat().st_size
        file_size_formatted = DocumentProcessor._format_size(file_size_bytes)

        if ext == ".pdf":
            return DocumentProcessor._inspect_pdf(file_path, file_size_formatted)
        elif ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            return DocumentProcessor._inspect_image(file_path, file_size_formatted)
        elif ext == ".txt":
            return DocumentProcessor._inspect_text(file_path, file_size_formatted)
        else:
            raise ValueError(f"Unsupported document format: {ext}")

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f} MB"

    @staticmethod
    def _inspect_pdf(file_path: Path, size_str: str) -> Dict[str, Any]:
        pdf = pypdfium2.PdfDocument(str(file_path))
        page_count = len(pdf)
        previews = []
        rec_orientation = "portrait"

        # Generate lightweight previews for the first up to 10 pages for mobile preview carousel
        max_previews = min(page_count, 10)
        for i in range(max_previews):
            page = pdf[i]
            # Detect orientation from first page
            if i == 0:
                width, height = page.get_size()
                if width > height:
                    rec_orientation = "landscape"
            
            # Render low-res preview (72 DPI)
            pil_img = page.render(scale=1.0).to_pil()
            previews.append(DocumentProcessor._image_to_data_uri(pil_img, max_dim=800))
        
        pdf.close()

        return {
            "file_type": "PDF",
            "file_size": size_str,
            "page_count": page_count,
            "recommended_orientation": rec_orientation,
            "previews": previews,
            "has_more_pages": page_count > max_previews
        }

    @staticmethod
    def _inspect_image(file_path: Path, size_str: str) -> Dict[str, Any]:
        with Image.open(file_path) as img:
            img = ImageOps.exif_transpose(img)
            w, h = img.size
            rec_orientation = "landscape" if w > h else "portrait"
            preview = DocumentProcessor._image_to_data_uri(img, max_dim=800)

        return {
            "file_type": "Image",
            "file_size": size_str,
            "page_count": 1,
            "recommended_orientation": rec_orientation,
            "previews": [preview],
            "has_more_pages": False
        }

    @staticmethod
    def _inspect_text(file_path: Path, size_str: str) -> Dict[str, Any]:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()

        pages = DocumentProcessor._paginate_text(text)
        page_count = len(pages)
        previews = []
        max_previews = min(page_count, 5)

        for i in range(max_previews):
            img = DocumentProcessor._render_text_page(pages[i], page_num=i+1, total_pages=page_count, preview=True)
            previews.append(DocumentProcessor._image_to_data_uri(img, max_dim=800))

        return {
            "file_type": "Text Document",
            "file_size": size_str,
            "page_count": page_count,
            "recommended_orientation": "portrait",
            "previews": previews,
            "has_more_pages": page_count > max_previews
        }

    @staticmethod
    def render_pages_for_printing(
        file_path: Path,
        color_mode: str = "color"
    ) -> Generator[Image.Image, None, None]:
        """
        Yields high-resolution PIL Image instances ready to be drawn onto
        a Windows GDI Printer Device Context.
        `color_mode` can be "color" or "grayscale".
        """
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            pdf = pypdfium2.PdfDocument(str(file_path))
            try:
                # 300 DPI rendering (scale = 300 / 72.0 ≈ 4.1667)
                scale = 300.0 / 72.0
                for page in pdf:
                    pil_img = page.render(scale=scale).to_pil()
                    pil_img = DocumentProcessor._apply_color_mode(pil_img, color_mode)
                    yield pil_img
            finally:
                pdf.close()

        elif ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            with Image.open(file_path) as raw_img:
                img = ImageOps.exif_transpose(raw_img)
                # Ensure 24-bit RGB for Windows GDI compatibility
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img = DocumentProcessor._apply_color_mode(img, color_mode)
                yield img

        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            pages = DocumentProcessor._paginate_text(text)
            total = len(pages)
            for i, page_text in enumerate(pages):
                img = DocumentProcessor._render_text_page(page_text, page_num=i+1, total_pages=total, preview=False)
                img = DocumentProcessor._apply_color_mode(img, color_mode)
                yield img

    @staticmethod
    def _apply_color_mode(img: Image.Image, color_mode: str) -> Image.Image:
        if color_mode == "grayscale":
            return img.convert("L").convert("RGB")
        if img.mode != "RGB":
            return img.convert("RGB")
        return img

    @staticmethod
    def _image_to_data_uri(img: Image.Image, max_dim: int = 800) -> str:
        preview_img = img.copy()
        if preview_img.mode != "RGB":
            preview_img = preview_img.convert("RGB")
        preview_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        preview_img.save(buf, format="JPEG", quality=85)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/jpeg;base64,{b64}"

    @staticmethod
    def _paginate_text(text: str, lines_per_page: int = 55) -> List[str]:
        raw_lines = text.splitlines()
        if not raw_lines:
            return [""]
        pages = []
        for i in range(0, len(raw_lines), lines_per_page):
            pages.append("\n".join(raw_lines[i:i + lines_per_page]))
        return pages

    @staticmethod
    def _render_text_page(text: str, page_num: int, total_pages: int, preview: bool = False) -> Image.Image:
        # A4 ratio: 2480 x 3508 at 300 DPI, or 820 x 1160 for preview
        width, height = (820, 1160) if preview else (2480, 3508)
        font_size = 14 if preview else 40
        margin = 30 if preview else 100

        img = Image.new("RGB", (width, height), color="white")
        draw = ImageDraw.Draw(img)

        # Load standard Windows font
        font = None
        for font_candidate in ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf", "C:/Windows/Fonts/consola.ttf"]:
            if os.path.exists(font_candidate):
                try:
                    font = ImageFont.truetype(font_candidate, font_size)
                    break
                except Exception:
                    pass
        if not font:
            font = ImageFont.load_default()

        # Draw header / footer
        footer_text = f"Page {page_num} of {total_pages}"
        draw.text((width - margin - 200, height - margin), footer_text, fill="#64748b", font=font)

        # Draw lines
        y = margin
        line_spacing = int(font_size * 1.4)
        for line in text.splitlines():
            draw.text((margin, y), line, fill="#0f172a", font=font)
            y += line_spacing
            if y > height - margin - line_spacing:
                break

        return img
