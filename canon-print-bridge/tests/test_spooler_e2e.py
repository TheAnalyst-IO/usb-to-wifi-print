import os
import io
import pytest
from pathlib import Path
import pypdf
from PIL import Image

import sys
BRIDGE_DIR = Path(__file__).resolve().parent.parent
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from app.print_service import PrintService

def test_spooler_pdf_e2e():
    """Verify that PrintService executes PDF printing through Windows GDI pipeline."""
    # Create sample 2-page PDF
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=300, height=450)
    writer.add_blank_page(width=300, height=450)
    test_pdf = BRIDGE_DIR / "uploads" / "e2e_test_sample.pdf"
    with open(test_pdf, "wb") as f:
        writer.write(f)

    test_out = BRIDGE_DIR / "uploads" / "e2e_pdf_output.pdf"
    if test_out.exists():
        test_out.unlink()

    try:
        res = PrintService.execute_print_job(
            file_path=test_pdf,
            printer_name="Microsoft Print to PDF",
            document_title="E2E PDF Test",
            copies=1,
            orientation="portrait",
            paper_size="a4",
            color_mode="grayscale",
            page_range="1-2",
            output_file=str(test_out.resolve())
        )
        assert res["success"] is True
        assert res["total_pages"] == 2
        assert test_out.exists()
        assert test_out.stat().st_size > 0
    finally:
        test_pdf.unlink(missing_ok=True)
        test_out.unlink(missing_ok=True)

def test_spooler_image_e2e():
    """Verify that PrintService executes Image printing through Windows GDI pipeline."""
    img = Image.new("RGB", (400, 300), color="blue")
    test_img = BRIDGE_DIR / "uploads" / "e2e_test_sample.jpg"
    img.save(test_img, format="JPEG")

    test_out = BRIDGE_DIR / "uploads" / "e2e_img_output.pdf"
    if test_out.exists():
        test_out.unlink()

    try:
        res = PrintService.execute_print_job(
            file_path=test_img,
            printer_name="Microsoft Print to PDF",
            document_title="E2E Image Test",
            copies=1,
            orientation="landscape",
            paper_size="a4",
            color_mode="color",
            output_file=str(test_out.resolve())
        )
        assert res["success"] is True
        assert res["total_pages"] == 1
        assert test_out.exists()
        assert test_out.stat().st_size > 0
    finally:
        test_img.unlink(missing_ok=True)
        test_out.unlink(missing_ok=True)
