import os
import io
import time
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image
import fitz

import sys
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from app.security import DEFAULT_PIN
from app.document_processor import DocumentProcessor
from app.printer import WindowsPrinterService

client = TestClient(app)

def test_api_health():
    """Verify health endpoint returns status, memory, CPU, and printer info."""
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "memory_mb" in data
    assert "cpu_percent" in data
    assert "canon_detected" in data
    assert "default_printer" in data
    assert data["memory_mb"] > 0

def test_api_printers():
    """Verify printer discovery endpoint returns installed printers and capabilities."""
    res = client.get("/api/printers")
    assert res.status_code == 200
    data = res.json()
    assert "printers" in data
    assert isinstance(data["printers"], list)
    assert len(data["printers"]) > 0
    first = data["printers"][0]
    assert "name" in first
    assert "capabilities" in first
    assert "supports_a4" in first["capabilities"]

def test_print_rejects_missing_pin():
    """Verify print submission requires PIN authentication."""
    res = client.post(
        "/api/print",
        data={"printer_name": "Microsoft Print to PDF"},
        files={"file": ("test.pdf", b"%PDF-1.4...", "application/pdf")}
    )
    assert res.status_code == 401

def test_print_rejects_wrong_pin():
    """Verify print submission rejects invalid PIN."""
    res = client.post(
        "/api/print",
        headers={"X-Print-PIN": "WRONG_PIN_9999"},
        data={"printer_name": "Microsoft Print to PDF"},
        files={"file": ("test.pdf", b"%PDF-1.4...", "application/pdf")}
    )
    assert res.status_code == 401

def test_print_rejects_invalid_file_extension():
    """Verify rejection of unauthorized file types."""
    res = client.post(
        "/api/print",
        headers={"X-Print-PIN": DEFAULT_PIN},
        data={"printer_name": "Microsoft Print to PDF"},
        files={"file": ("danger.exe", b"MZ\x90\x00", "application/x-msdownload")}
    )
    assert res.status_code == 400
    assert "Unsupported file type" in res.json()["detail"]

def test_print_rejects_corrupted_pdf():
    """Verify rejection of spoofed PDF files lacking %PDF- magic signature."""
    res = client.post(
        "/api/print",
        headers={"X-Print-PIN": DEFAULT_PIN},
        data={"printer_name": "Microsoft Print to PDF"},
        files={"file": ("corrupt.pdf", b"NOT_A_REAL_PDF", "application/pdf")}
    )
    assert res.status_code == 400
    assert "Missing '%PDF-'" in res.json()["detail"]

def test_document_processor_page_range():
    """Verify page range parsing."""
    assert DocumentProcessor.parse_page_range("all", 5) == [0, 1, 2, 3, 4]
    assert DocumentProcessor.parse_page_range("1-3", 5) == [0, 1, 2]
    assert DocumentProcessor.parse_page_range("2", 5) == [1]
    assert DocumentProcessor.parse_page_range("1, 4", 5) == [0, 3]

    with pytest.raises(ValueError):
        DocumentProcessor.parse_page_range("10-20", 5)

def test_document_processor_fitz_render():
    """Verify PyMuPDF rendering produces 300 DPI PIL images."""
    doc = fitz.open()
    doc.new_page(width=300, height=400)
    test_pdf = BACKEND_DIR / "uploads" / "temp_fitz_test.pdf"
    doc.save(str(test_pdf))
    doc.close()

    try:
        pages = list(DocumentProcessor.render_pages_for_printing(test_pdf, color_mode="color", dpi=300))
        assert len(pages) == 1
        page_num, img = pages[0]
        assert page_num == 1
        assert img.mode == "RGB"
        assert img.size[0] > 1000  # 300 DPI
    finally:
        test_pdf.unlink(missing_ok=True)

def test_submit_valid_pdf_job():
    """Verify submitting a valid PDF queues the job and tracks it."""
    doc = fitz.open()
    doc.new_page(width=300, height=400)
    pdf_bytes = doc.tobytes()
    doc.close()

    res = client.post(
        "/api/print",
        headers={"X-Print-PIN": DEFAULT_PIN},
        data={
            "printer_name": "Microsoft Print to PDF",
            "copies": "1",
            "orientation": "portrait",
            "paper_size": "a4",
            "color_mode": "color"
        },
        files={"file": ("sample.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    )
    assert res.status_code == 202
    data = res.json()
    assert data["success"] is True
    job_id = data["job_id"]

    time.sleep(0.5)
    status_res = client.get(f"/api/jobs/{job_id}")
    assert status_res.status_code == 200
    assert status_res.json()["status"] in ("accepted", "processing", "spooled", "completed", "failed")

def test_submit_valid_image_job():
    """Verify submitting a valid JPEG image."""
    img = Image.new("RGB", (200, 200), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    res = client.post(
        "/api/print",
        headers={"X-Print-PIN": DEFAULT_PIN},
        data={"copies": "1", "orientation": "portrait", "paper_size": "a4"},
        files={"file": ("photo.jpg", buf, "image/jpeg")}
    )
    assert res.status_code == 202
    assert res.json()["success"] is True

def test_gdi_spooler_e2e_pipeline():
    """Verify Windows GDI print pipeline renders and spools to PDF output without errors."""
    doc = fitz.open()
    doc.new_page(width=300, height=400)
    test_pdf = BACKEND_DIR / "uploads" / "gdi_test_input.pdf"
    doc.save(str(test_pdf))
    doc.close()

    test_out = BACKEND_DIR / "uploads" / "gdi_test_output.pdf"
    if test_out.exists():
        test_out.unlink()

    try:
        res = WindowsPrinterService.print_document(
            file_path=test_pdf,
            printer_name="Microsoft Print to PDF",
            document_title="GDI Verification Doc",
            copies=1,
            orientation="portrait",
            paper_size="a4",
            color_mode="grayscale",
            output_file=str(test_out.resolve())
        )
        assert res["spooler_submitted"] is True
        assert res["total_pages"] == 1
        assert test_out.exists()
        assert test_out.stat().st_size > 0
    finally:
        test_pdf.unlink(missing_ok=True)
        test_out.unlink(missing_ok=True)
