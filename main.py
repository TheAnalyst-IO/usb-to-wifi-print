import os
import shutil
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import (
    FastAPI,
    Request,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends,
    status
)
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.config import (
    SERVER_HOST,
    SERVER_PORT,
    TEMP_DIR,
    BASE_DIR,
    MAX_UPLOAD_SIZE_MB,
    ACCESS_PIN,
)
from app.network_info import (
    get_primary_ip,
    get_server_url,
    generate_qr_code_data_url,
    get_terminal_qr_code,
)
from app.security import (
    validate_client_network,
    validate_uploaded_bytes,
    save_uploaded_file_safely,
    cleanup_stale_temp_files,
    check_pin_dependency,
    sanitize_filename,
)
from app.document_processor import DocumentProcessor
from app.printer_service import PrinterService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("print_server")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle startup and shutdown logic."""
    # Periodic initial cleanup
    cleanup_stale_temp_files()

    primary_ip = get_primary_ip()
    server_url = get_server_url(SERVER_PORT)
    ascii_qr = get_terminal_qr_code(server_url)

    # Initial printer enumeration
    discovery = PrinterService.list_printers()
    canon_detected = discovery["canon_detected"]
    canon_name = discovery.get("canon_printer_name") or "None"

    print("\n" + "=" * 65)
    print("   CANON PIXMA G2010 WIRELESS PRINT SERVER (WINDOWS 10)")
    print("=" * 65)
    print(f" [*] Local Wi-Fi / LAN IP: {primary_ip}")
    print(f" [*] Access Web App URL:   {server_url}")
    print(f" [*] Port:                 {SERVER_PORT}")
    print(f" [*] Canon G2010 Status:   {'ONLINE (' + canon_name + ')' if canon_detected else 'WAITING FOR USB CONNECTION'}")
    print(f" [*] Total Windows Printers: {discovery['total_printers']}")
    if ACCESS_PIN:
        print(f" [*] Access PIN Protection: ACTIVE")
    else:
        print(f" [*] Access PIN Protection: DISABLED (Open to local Wi-Fi)")
    print("-" * 65)
    print(" Scan this QR Code with your Android Phone Camera:")
    print(ascii_qr)
    print("-" * 65)
    print(f" Open on Android: {server_url}")
    print("=" * 65 + "\n")

    yield

    logger.info("Shutting down Canon PIXMA G2010 Print Server...")

app = FastAPI(
    title="Canon PIXMA G2010 Print Server",
    description="Wireless Windows Print Spooler integration for Android mobile devices",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static files and templates
static_path = BASE_DIR / "static"
templates_path = BASE_DIR / "templates"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")
templates = Jinja2Templates(directory=str(templates_path))

# Security middleware: check local network origin
@app.middleware("http")
async def network_restriction_middleware(request: Request, call_next):
    # Only enforce on non-loopback if local restriction enabled
    try:
        validate_client_network(request)
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"detail": e.detail})
    response = await call_next(request)
    return response

# Pydantic Schemas
class SetDefaultPrinterRequest(BaseModel):
    printer_name: str

class TestPageRequest(BaseModel):
    printer_name: str
    paper_size: str = "a4"
    orientation: str = "portrait"

# Routes
@app.get("/", response_class=HTMLResponse)
async def serve_index(request: Request):
    """Renders the mobile-friendly web printing dashboard."""
    primary_ip = get_primary_ip()
    server_url = get_server_url(SERVER_PORT)
    qr_code_data_url = generate_qr_code_data_url(server_url)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "host_ip": primary_ip,
            "port": SERVER_PORT,
            "server_url": server_url,
            "qr_code_data_url": qr_code_data_url,
        }
    )

@app.get("/api/printers")
async def list_printers():
    """Returns all installed Windows printers and Canon G2010 detection status."""
    try:
        return PrinterService.list_printers()
    except Exception as e:
        logger.error(f"Failed to enumerate printers: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/printers/set-default")
async def set_default_printer(req: SetDefaultPrinterRequest):
    """Sets the chosen printer as the Windows system default."""
    try:
        PrinterService.set_default_printer(req.printer_name)
        return {"success": True, "message": f"Default printer set to {req.printer_name}"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/printers/{printer_name}/jobs")
async def get_printer_jobs(printer_name: str):
    """Returns active spooler print jobs for the specified printer."""
    try:
        jobs = PrinterService.get_printer_jobs(printer_name)
        return {"printer_name": printer_name, "jobs": jobs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/printers/test-page")
async def print_test_page(req: TestPageRequest):
    """Generates and prints a hardware diagnostic calibration test page."""
    try:
        result = PrinterService.print_test_page(
            printer_name=req.printer_name,
            paper_size=req.paper_size,
            orientation=req.orientation
        )
        return result
    except Exception as e:
        logger.error(f"Test page failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/documents/preview")
async def inspect_and_preview_document(
    file: UploadFile = File(...),
):
    """
    Validates uploaded file, inspects page dimensions, and returns
    low-resolution page previews for the mobile UI carousel.
    """
    content = await file.read()
    orig_name = sanitize_filename(file.filename or "uploaded_file")

    is_valid, err_msg = validate_uploaded_bytes(content, orig_name)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    # Save to temp file for inspection
    job_id, saved_path = save_uploaded_file_safely(content, orig_name)

    try:
        info = DocumentProcessor.get_document_info(saved_path)
        info["job_id"] = job_id
        info["filename"] = orig_name
        return info
    except Exception as e:
        logger.error(f"Failed to inspect document: {e}")
        raise HTTPException(status_code=500, detail=f"Document inspection failed: {str(e)}")
    finally:
        # Remove temporary preview file
        try:
            saved_path.unlink(missing_ok=True)
        except Exception:
            pass

@app.post("/api/print")
async def submit_print_job(
    file: UploadFile = File(...),
    printer_name: str = Form(...),
    orientation: str = Form("portrait"),
    paper_size: str = Form("a4"),
    color_mode: str = Form("color"),
    copies: int = Form(1),
):
    """
    Receives document from Android mobile device, validates options,
    and sends the raster stream directly to Windows Print Spooler.
    """
    content = await file.read()
    orig_name = sanitize_filename(file.filename or "document")

    is_valid, err_msg = validate_uploaded_bytes(content, orig_name)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    # Save to temp file
    job_id, saved_path = save_uploaded_file_safely(content, orig_name)

    try:
        logger.info(f"Submitting print job for '{orig_name}' on '{printer_name}' (Copies: {copies}, Size: {paper_size}, Mode: {color_mode})...")
        
        result = PrinterService.print_document(
            file_path=saved_path,
            printer_name=printer_name,
            orientation=orientation,
            paper_size=paper_size,
            color_mode=color_mode,
            copies=copies,
            doc_title=orig_name
        )
        return result

    except Exception as e:
        logger.error(f"Print submission failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Strict cleanup: temporary files are unlinked immediately after spooling
        try:
            saved_path.unlink(missing_ok=True)
        except Exception:
            pass

@app.get("/api/status")
async def get_system_status():
    """Server health and printer status summary."""
    discovery = PrinterService.list_printers()
    return {
        "status": "online",
        "host_ip": get_primary_ip(),
        "port": SERVER_PORT,
        "canon_detected": discovery["canon_detected"],
        "canon_printer_name": discovery["canon_printer_name"],
        "default_printer": discovery["default_printer"],
        "total_printers": discovery["total_printers"],
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=SERVER_HOST, port=SERVER_PORT, reload=False)
