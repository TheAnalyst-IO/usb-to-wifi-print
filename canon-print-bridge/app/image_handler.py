import logging
from pathlib import Path
from typing import Dict, Any
from PIL import Image, ImageOps

logger = logging.getLogger("print_bridge.image_handler")

class ImageHandler:
    """Handles image normalization, EXIF rotation handling, alpha flattening, and color modes."""

    @staticmethod
    def get_image_info(file_path: Path) -> Dict[str, Any]:
        """Inspects image dimensions and recommends page orientation."""
        with Image.open(file_path) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            w, h = img.size
            return {
                "width": w,
                "height": h,
                "recommended_orientation": "landscape" if w > h else "portrait",
                "format": raw_img.format
            }

    @staticmethod
    def render_image(file_path: Path, color_mode: str = "color") -> Image.Image:
        """
        Loads and prepares an image for Windows GDI printing.
        - Corrects mobile phone EXIF rotation.
        - Composites transparent PNG/alpha channels onto a clean white background.
        - Converts to standard 24-bit RGB for Windows GDI compatibility.
        - Applies grayscale if requested.
        """
        with Image.open(file_path) as raw_img:
            img = ImageOps.exif_transpose(raw_img)

            # Handle transparency (RGBA, LA, P with alpha)
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                alpha_img = img.convert("RGBA")
                background = Image.new("RGB", alpha_img.size, (255, 255, 255))
                background.paste(alpha_img, mask=alpha_img.split()[3])
                img = background
            elif img.mode != "RGB":
                img = img.convert("RGB")
            else:
                img = img.copy()

            if color_mode == "grayscale":
                img = img.convert("L").convert("RGB")

            return img
