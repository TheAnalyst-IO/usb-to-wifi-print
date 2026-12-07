import time
import socket
import psutil
import logging
import threading
from contextlib import asynccontextmanager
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
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from app.security import (
    validate_client_network,
    validate_uploaded_file,
    save_uploaded_file,
    sanitize_filename,
    require_pin,
    DEFAULT_PIN
)
from app.printer import WindowsPrinterService
from app.jobs import job_manager, JobStatus, process_print_job_async

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("canon_print.main")

_start_time = time.time()
_process = psutil.Process()
PORT = 8765

def get_lan_ip() -> str:
    """Discovers active local IPv4 address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        pass
    try:
        hostname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if not ip.startswith("127."):
                return ip
    except Exception:
        pass
    return "127.0.0.1"

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup & shutdown lifecycle management."""
    host_ip = get_lan_ip()
    discovery = WindowsPrinterService.list_printers()

    print("\n" + "=" * 65)
    print("   CANON PIXMA G2010 WIRELESS PRINT BACKEND (FASTAPI)")
    print("=" * 65)
    print(f" [*] Local Server URL:   http://{host_ip}:{PORT}")
    print(f" [*] Listening on:       0.0.0.0:{PORT}")
    print(f" [*] Default PIN:        {DEFAULT_PIN}")
    print(f" [*] Canon G2010 Status: {'ONLINE (' + discovery['canon_printer_name'] + ')' if discovery['canon_detected'] else 'NOT DETECTED (Connect USB & Power ON)'}")
    print(f" [*] Windows Default:    {discovery['default_printer']}")
    print(f" [*] Total Printers:     {discovery['total_printers']}")
    print("=" * 65 + "\n")

    yield

    logger.info("Canon Print Backend shutting down...")

app = FastAPI(
    title="Canon PIXMA G2010 Print Backend",
    description="Windows GDI Spooler Wireless Print Bridge for Android",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for local Android browser testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Restrict all requests to private local network (RFC 1918)
@app.middleware("http")
async def local_network_guard(request: Request, call_next):
    try:
        validate_client_network(request)
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"detail": e.detail})
    return await call_next(request)

# 1. Bridge Health Endpoint
@app.get("/api/health")
async def check_health():
    """Returns bridge health, memory, CPU, uptime, and printer status."""
    uptime = time.time() - _start_time
    mem_info = _process.memory_info()
    mem_mb = round(mem_info.rss / (1024 * 1024), 2)
    cpu = _process.cpu_percent(interval=None)

    discovery = WindowsPrinterService.list_printers()
    recent = job_manager.list_jobs(limit=10)
    active = [j for j in recent if j.status in (JobStatus.ACCEPTED, JobStatus.PROCESSING, JobStatus.SPOOLED)]

    return {
        "status": "healthy",
        "version": "1.0.0",
        "uptime_seconds": round(uptime, 1),
        "host_ip": get_lan_ip(),
        "port": PORT,
        "memory_mb": mem_mb,
        "cpu_percent": cpu,
        "canon_detected": discovery["canon_detected"],
        "canon_printer_name": discovery["canon_printer_name"],
        "default_printer": discovery["default_printer"],
        "total_printers": discovery["total_printers"],
        "active_jobs_count": len(active)
    }

# 2. List Available Printers Endpoint
@app.get("/api/printers")
async def list_available_printers():
    """Returns all installed Windows printers and Canon G2010 detection status."""
    try:
        return WindowsPrinterService.list_printers()
    except Exception as e:
        logger.error(f"Failed to list printers: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 3. Print Submission Endpoint
@app.post("/api/print", status_code=status.HTTP_202_ACCEPTED)
async def submit_print_document(
    file: UploadFile = File(...),
    printer_name: Optional[str] = Form(None),
    copies: int = Form(1),
    orientation: str = Form("portrait"),
    paper_size: str = Form("a4"),
    color_mode: str = Form("color"),
    page_range: Optional[str] = Form(None),
    auth: None = Depends(require_pin)
):
    """
    Accepts PDF, JPG, or PNG upload, validates parameters,
    and submits to the Windows Print Spooler through GDI rendering.
    """
    content = await file.read()
    orig_name = sanitize_filename(file.filename or "document")

    # Validate file type, size, and magic bytes
    is_valid, err_msg = validate_uploaded_file(orig_name, content)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    # Resolve target printer
    try:
        target_printer = WindowsPrinterService.get_target_printer(printer_name)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Save to uploads directory
    file_id, saved_path = save_uploaded_file(orig_name, content)
    ext = saved_path.suffix.lower()
    file_type = "PDF" if ext == ".pdf" else "IMAGE"

    # Register job in tracking manager
    job = job_manager.create_job(
        job_id=file_id,
        printer_name=target_printer,
        document_name=orig_name,
        file_type=file_type,
        file_size_bytes=len(content),
        copies=copies,
        orientation=orientation,
        paper_size=paper_size,
        color_mode=color_mode,
        page_range=page_range,
        file_path=saved_path
    )

    # Process job asynchronously in background thread
    worker = threading.Thread(
        target=process_print_job_async,
        args=(file_id,),
        daemon=True,
        name=f"worker-{file_id[:8]}"
    )
    worker.start()

    return {
        "success": True,
        "job_id": file_id,
        "status": JobStatus.ACCEPTED,
        "printer_name": target_printer,
        "document_name": orig_name,
        "copies": copies,
        "paper_size": paper_size.upper(),
        "message": f"Print job accepted and queued for '{target_printer}'."
    }

# 4. Specific Job Status Endpoint
@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Tracks print job status (accepted, processing, spooled, completed, failed)."""
    rec = job_manager.get_job(job_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return rec

# 5. List Jobs Endpoint
@app.get("/api/jobs")
async def list_recent_jobs(limit: int = 50):
    """Returns recent print jobs history."""
    limit = max(1, min(limit, 100))
    return {
        "jobs": job_manager.list_jobs(limit=limit),
        "total": len(job_manager.list_jobs(limit=100))
    }

# 6. Mobile Browser Test Client
@app.get("/", response_class=HTMLResponse)
async def serve_mobile_test_ui():
    """Serves a clean HTML5 client for instant testing from an Android browser."""
    lan_ip = get_lan_ip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Canon G2010 Wireless Print Bridge</title>
    <style>
        body {{ font-family: -apple-system, sans-serif; background: #0f172a; color: #f8fafc; padding: 16px; margin: 0; }}
        .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 16px; margin: 0 auto 16px auto; max-width: 480px; }}
        h2 {{ margin-top: 0; font-size: 18px; color: #38bdf8; }}
        label {{ display: block; font-size: 13px; margin: 10px 0 4px; color: #94a3b8; }}
        input, select, button {{ width: 100%; padding: 10px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: white; font-size: 14px; box-sizing: border-box; }}
        button {{ background: #0284c7; font-weight: bold; border: none; cursor: pointer; margin-top: 14px; }}
        button:hover {{ background: #0369a1; }}
        .badge {{ display: inline-block; padding: 3px 8px; border-radius: 12px; font-size: 11px; font-weight: bold; }}
        .green {{ background: #15803d; color: #dcfce7; }}
        .yellow {{ background: #b45309; color: #fef3c7; }}
        pre {{ background: #090d16; padding: 10px; border-radius: 8px; font-size: 12px; overflow-x: auto; color: #38bdf8; }}
    </style>
</head>
<body>
    <div class="card">
        <h2>🖨️ Canon PIXMA G2010 Print Bridge</h2>
        <div>Host: <strong>{lan_ip}:{PORT}</strong></div>
        <div id="status-badge" style="margin-top: 8px;"><span class="badge yellow">Checking...</span></div>
    </div>

    <div class="card">
        <h2>Submit Print Job</h2>
        <label>Access PIN</label>
        <input type="password" id="pin" value="{DEFAULT_PIN}">
        
        <label>Destination Printer</label>
        <select id="printers"><option>Loading...</option></select>

        <label>Select Document (PDF, JPG, PNG)</label>
        <input type="file" id="file" accept=".pdf,.png,.jpg,.jpeg">

        <label>Number of Copies</label>
        <input type="number" id="copies" value="1" min="1" max="99">

        <label>Orientation</label>
        <select id="orientation">
            <option value="portrait">Portrait</option>
            <option value="landscape">Landscape</option>
        </select>

        <label>Paper Size</label>
        <select id="paper_size">
            <option value="a4">A4 (210 x 297 mm)</option>
            <option value="letter">Letter (8.5 x 11 in)</option>
        </select>

        <label>Color Mode</label>
        <select id="color_mode">
            <option value="color">Full Color</option>
            <option value="grayscale">Grayscale / B&W</option>
        </select>

        <label>Page Range (PDF only, e.g. 1-3, all)</label>
        <input type="text" id="page_range" placeholder="all">

        <button onclick="submitPrint()">🖨️ Print Document</button>
    </div>

    <div class="card">
        <h2>Job Status Monitor</h2>
        <pre id="log">Ready.</pre>
    </div>

    <script>
        async function init() {{
            try {{
                const res = await fetch('/api/health');
                const data = await res.json();
                const badge = document.getElementById('status-badge');
                if (data.canon_detected) {{
                    badge.innerHTML = '<span class="badge green">Canon G2010 Online (' + data.canon_printer_name + ')</span>';
                }} else {{
                    badge.innerHTML = '<span class="badge yellow">Canon G2010 Not Connected (USB)</span>';
                }}
                loadPrinters();
            }} catch(e) {{
                document.getElementById('status-badge').innerHTML = '<span class="badge yellow">Bridge Unreachable</span>';
            }}
        }}

        async function loadPrinters() {{
            const res = await fetch('/api/printers');
            const data = await res.json();
            const sel = document.getElementById('printers');
            sel.innerHTML = '';
            data.printers.forEach(p => {{
                const opt = document.createElement('option');
                opt.value = p.name;
                opt.textContent = p.name + (p.is_canon ? ' ★ [CANON G2010]' : '') + (p.is_default ? ' (Default)' : '');
                sel.appendChild(opt);
            }});
        }}

        async function submitPrint() {{
            const fileInput = document.getElementById('file');
            if (!fileInput.files[0]) {{
                alert('Please select a file.');
                return;
            }}
            const pin = document.getElementById('pin').value;
            const formData = new FormData();
            formData.append('file', fileInput.files[0]);
            formData.append('printer_name', document.getElementById('printers').value);
            formData.append('copies', document.getElementById('copies').value);
            formData.append('orientation', document.getElementById('orientation').value);
            formData.append('paper_size', document.getElementById('paper_size').value);
            formData.append('color_mode', document.getElementById('color_mode').value);
            formData.append('page_range', document.getElementById('page_range').value);

            log('Submitting document to Windows Spooler...');
            try {{
                const res = await fetch('/api/print', {{
                    method: 'POST',
                    headers: {{ 'X-Print-PIN': pin }},
                    body: formData
                }});
                const data = await res.json();
                if (res.ok) {{
                    log('Job Accepted: ' + data.job_id + '\\nStatus: ' + data.status.toUpperCase() + '\\nMonitoring spooler...');
                    pollJob(data.job_id);
                }} else {{
                    log('Error: ' + (data.detail || data.message));
                }}
            }} catch(e) {{
                log('Network error: ' + e.message);
            }}
        }}

        async function pollJob(jobId) {{
            const timer = setInterval(async () => {{
                try {{
                    const res = await fetch('/api/jobs/' + jobId);
                    const job = await res.json();
                    log('Job ID: ' + jobId + '\\nStatus: ' + job.status.toUpperCase() + (job.spooler_job_id ? ' (Spooler ID: ' + job.spooler_job_id + ')' : '') + (job.error_message ? '\\nError: ' + job.error_message : ''));
                    if (job.status === 'completed' || job.status === 'failed') {{
                        clearInterval(timer);
                    }}
                }} catch(e) {{
                    clearInterval(timer);
                }}
            }}, 1000);
        }}

        function log(msg) {{
            document.getElementById('log').textContent = msg;
        }}

        init();
    </script>
</body>
</html>
"""
    return HTMLResponse(content=html)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=PORT, reload=False)
