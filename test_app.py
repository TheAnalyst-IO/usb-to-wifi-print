import pytest
import io
from fastapi.testclient import TestClient
from PIL import Image
import pypdf
from main import app

client = TestClient(app)

def test_homepage_loads():
    """Verify web dashboard loads with 200 OK and contains UI elements."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Canon PIXMA G2010" in response.text
    assert "data:image/png;base64," in response.text  # QR code generated

def test_api_status():
    """Verify health and status endpoint."""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "host_ip" in data
    assert "total_printers" in data

def test_api_printers():
    """Verify printer enumeration returns installed Windows printers."""
    response = client.get("/api/printers")
    assert response.status_code == 200
    data = response.json()
    assert "printers" in data
    assert isinstance(data["printers"], list)
    assert len(data["printers"]) > 0

def test_preview_image():
    """Verify image preview generation."""
    img = Image.new("RGB", (300, 200), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    response = client.post(
        "/api/documents/preview",
        files={"file": ("photo.jpg", buf, "image/jpeg")}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["file_type"] == "Image"
    assert data["page_count"] == 1
    assert len(data["previews"]) == 1
    assert data["previews"][0].startswith("data:image/jpeg;base64,")
    assert data["recommended_orientation"] == "landscape"  # 300x200 is wider than tall

def test_preview_pdf():
    """Verify PDF multi-page preview generation."""
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=300, height=500)
    writer.add_blank_page(width=300, height=500)
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)

    response = client.post(
        "/api/documents/preview",
        files={"file": ("doc.pdf", buf, "application/pdf")}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["file_type"] == "PDF"
    assert data["page_count"] == 2
    assert len(data["previews"]) == 2
    assert data["recommended_orientation"] == "portrait"

def test_reject_invalid_file_extension():
    """Verify rejection of disallowed file types like .exe."""
    response = client.post(
        "/api/documents/preview",
        files={"file": ("malicious.exe", b"MZ\x90\x00", "application/x-msdownload")}
    )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]

def test_reject_fake_magic_bytes():
    """Verify rejection of corrupted or spoofed PDF headers."""
    response = client.post(
        "/api/documents/preview",
        files={"file": ("fake.pdf", b"NOT_A_REAL_PDF_HEADER", "application/pdf")}
    )
    assert response.status_code == 400
    assert "Invalid PDF file header" in response.json()["detail"]

def test_api_printer_jobs():
    """Verify querying jobs for a valid printer name."""
    response = client.get("/api/printers/Microsoft%20Print%20to%20PDF/jobs")
    assert response.status_code == 200
    data = response.json()
    assert "jobs" in data
    assert isinstance(data["jobs"], list)

def test_api_set_default_invalid():
    """Verify attempting to set a non-existent printer as default fails cleanly."""
    response = client.post(
        "/api/printers/set-default",
        json={"printer_name": "NonExistentPrinter_XYZ123"}
    )
    assert response.status_code == 400

import os
from pathlib import Path
from app.printer_service import PrinterService

def test_full_gdi_spooler_pipeline():
    """Verify end-to-end Windows GDI spooler rendering pipeline."""
    # Create a test PDF
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=300, height=400)
    test_pdf = Path("test_pipeline_doc.pdf")
    with open(test_pdf, "wb") as f:
        writer.write(f)

    test_out = Path("test_pipeline_output.pdf")
    if test_out.exists():
        test_out.unlink()

    try:
        res = PrinterService.print_document(
            file_path=test_pdf,
            printer_name="Microsoft Print to PDF",
            orientation="portrait",
            paper_size="a4",
            color_mode="grayscale",
            copies=1,
            output_file=str(test_out.resolve())
        )
        assert res["success"] is True
        assert res["total_pages"] == 1
        assert test_out.exists()
        assert test_out.stat().st_size > 0
    finally:
        test_pdf.unlink(missing_ok=True)
        test_out.unlink(missing_ok=True)
