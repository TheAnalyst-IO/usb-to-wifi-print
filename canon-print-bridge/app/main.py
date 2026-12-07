import time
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
from pydantic import BaseModel

from app.config import (
    HOST,
    PORT,
    PAIRING_PIN,
    get_primary_local_ip,
)
from app.security import (
    validate_client_network,
    validate_uploaded_file,
    save_uploaded_file_safely,
    sanitize_filename,
    pair_device,
    require_auth
)
from app.printer_manager import PrinterManager
from app.job_manager import job_manager, JobStatus
from app.print_service import PrintService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("print_bridge")

_start_time = time.time()
_process = psutil.Process()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Bridge startup and teardown lifecycle."""
    local_ip = get_primary_local_ip()
    discovery = PrinterManager.list_printers()

    print("\n" + "=" * 65)
    print("   CANON PIXMA G2010 LIGHTWEIGHT PRINT BRIDGE (FASTAPI)")
    print("=" * 65)
    print(f" [*] Local Network URL:   http://{local_ip}:{PORT}")
    print(f" [*] Listening Interface: {HOST}:{PORT}")
    print(f" [*] Pairing PIN:         {PAIRING_PIN}")
    print(f" [*] Canon G2010 Status:  {'ONLINE (' + discovery['canon_printer_name'] + ')' if discovery['canon_detected'] else 'NOT DETECTED (Connect USB & Power ON)'}")
    print(f" [*] Total Printers:      {discovery['total_printers']}")
    print(f" [*] Windows Default:     {discovery['default_printer']}")
    print("=" * 65 + "\n")

    # Initial temp file cleanup
    job_manager.cleanup_old_files()

    yield

    logger.info("Print Bridge shutting down...")

app = FastAPI(
    title="Canon PIXMA G2010 Print Bridge",
    description="Lightweight Windows Print Spooler Bridge for Android",
    version="2.0.0",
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

# Enforce RFC 1918 Private LAN Network restriction
@app.middleware("http")
async def local_network_middleware(request: Request, call_next):
    try:
        validate_client_network(request)
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"error": e.detail})
    return await call_next(request)

# Pydantic Schemas
class PairRequest(BaseModel):
    pin: str
    client_name: Optional[str] = "Android Device"

# 1. Health Endpoint
@app.get("/api/health")
async def get_health():
    """Returns bridge health, memory, CPU, uptime, and printer status."""
    uptime = time.time() - _start_time
    mem_info = _process.memory_info()
    mem_mb = round(mem_info.rss / (1024 * 1024), 2)
    cpu = _process.cpu_percent(interval=None)

    discovery = PrinterManager.list_printers()
    recent_jobs = job_manager.list_jobs(limit=10)
    active_jobs = [j for j in recent_jobs if j.status in (JobStatus.ACCEPTED, JobStatus.PROCESSING, JobStatus.SPOOLING)]

    return {
        "status": "online",
        "version": "2.0.0",
        "uptime_seconds": round(uptime, 1),
        "host_ip": get_primary_local_ip(),
        "port": PORT,
        "memory_mb": mem_mb,
        "cpu_percent": cpu,
        "canon_detected": discovery["canon_detected"],
        "canon_printer_name": discovery["canon_printer_name"],
        "default_printer": discovery["default_printer"],
        "active_jobs_count": len(active_jobs)
    }

# 2. Printers Endpoint
@app.get("/api/printers")
async def get_printers():
    """Returns all installed Windows printers and Canon G2010 detection status."""
    try:
        return PrinterManager.list_printers()
    except Exception as e:
        logger.error(f"Failed to retrieve printers: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 3. Device Pairing Endpoint
@app.post("/api/pair")
async def pair_device_endpoint(req: PairRequest):
    """Pairs an Android device using the security PIN and issues an auth token."""
    return pair_device(pin=req.pin, client_name=req.client_name or "Android Device")

# 4. Print Job Submission Endpoint
@app.post("/api/print", status_code=status.HTTP_202_ACCEPTED)
async def submit_print_job(
    file: UploadFile = File(...),
    printer_name: Optional[str] = Form(None),
    copies: int = Form(1),
    orientation: str = Form("portrait"),
    paper_size: str = Form("a4"),
    color_mode: str = Form("color"),
    page_range: Optional[str] = Form(None),
    auth: None = Depends(require_auth)
):
    """
    Accepts PDF, JPG, or PNG document, validates parameters,
    and queues it for asynchronous rendering through the Windows Canon driver.
    """
    content = await file.read()
    orig_name = sanitize_filename(file.filename or "document")

    # Validate file type, size, and magic bytes
    is_valid, err_msg = validate_uploaded_file(orig_name, content)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    # Validate printer
    try:
        target_printer = PrinterManager.get_target_printer(printer_name)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Save to uploads directory
    job_id, saved_path = save_uploaded_file_safely(orig_name, content)

    # Determine file type
    ext = saved_path.suffix.lower()
    file_type = "PDF" if ext == ".pdf" else "IMAGE"

    # Register job in JobManager
    job_rec = job_manager.create_job(
        job_id=job_id,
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

    # Dispatch to background thread for asynchronous rendering and spooling
    worker_thread = threading.Thread(
        target=PrintService.process_job_async,
        args=(job_id,),
        daemon=True,
        name=f"print-worker-{job_id[:8]}"
    )
    worker_thread.start()

    return {
        "success": True,
        "job_id": job_id,
        "status": JobStatus.ACCEPTED,
        "printer_name": target_printer,
        "document_name": orig_name,
        "copies": copies,
        "message": f"Print job accepted and queued for '{target_printer}'."
    }

# 5. Query Specific Job
@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str, auth: None = Depends(require_auth)):
    """Returns detailed status and tracking info for a specific print job."""
    rec = job_manager.get_job(job_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return rec

# 6. List Recent Jobs
@app.get("/api/jobs")
async def list_jobs(limit: int = 50, auth: None = Depends(require_auth)):
    """Returns the history of recent print jobs."""
    limit = max(1, min(limit, 100))
    return {
        "jobs": job_manager.list_jobs(limit=limit),
        "total": len(job_manager.list_jobs(limit=100))
    }

# 7. Mobile Browser Test Page
@app.get("/", response_class=HTMLResponse)
async def serve_test_ui():
    """Serves a clean, lightweight HTML test client for testing directly from an Android browser."""
    local_ip = get_primary_local_ip()
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Canon G2010 Print Bridge</title>
    <style>
        body {{ font-family: -apple-system, sans-serif; background: #0f172a; color: #f8fafc; padding: 16px; margin: 0; }}
        .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 16px; margin-bottom: 16px; max-width: 500px; margin-left: auto; margin-right: auto; }}
        h2 {{ font-size: 18px; margin-top: 0; color: #e2e8f0; }}
        label {{ display: block; font-size: 13px; margin: 8px 0 4px; color: #94a3b8; }}
        input, select, button {{ width: 100%; padding: 10px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: white; font-size: 14px; box-sizing: border-box; }}
        button {{ background: #0284c7; font-weight: bold; cursor: pointer; border: none; margin-top: 12px; }}
        button:hover {{ background: #0369a1; }}
        .badge {{ display: inline-block; padding: 3px 8px; border-radius: 12px; font-size: 11px; font-weight: bold; }}
        .online {{ background: #15803d; color: #dcfce7; }}
        .offline {{ background: #b45309; color: #fef3c7; }}
        pre {{ background: #090d16; padding: 10px; border-radius: 8px; font-size: 12px; overflow-x: auto; color: #38bdf8; }}
    </style>
</head>
<body>
    <div class="card">
        <h2>🖨️ Canon PIXMA G2010 Print Bridge</h2>
        <div>Server: <strong>{local_ip}:{PORT}</strong></div>
        <div id="status-badge" style="margin-top: 8px;"><span class="badge online">Checking...</span></div>
    </div>

    <div class="card">
        <h2>1. Pair Device</h2>
        <label>Pairing PIN (Default: {PAIRING_PIN})</label>
        <input type="password" id="pin" value="{PAIRING_PIN}">
        <button onclick="pairDevice()">Pair with Bridge</button>
        <div id="pair-status" style="margin-top: 8px; font-size: 12px;"></div>
    </div>

    <div class="card">
        <h2>2. Print Document (PDF / Image)</h2>
        <label>Destination Printer</label>
        <select id="printers"><option>Loading printers...</option></select>
        <label>Select File (PDF, JPG, PNG)</label>
        <input type="file" id="file" accept=".pdf,.png,.jpg,.jpeg">
        <label>Copies</label>
        <input type="number" id="copies" value="1" min="1" max="99">
        <label>Orientation</label>
        <select id="orientation">
            <option value="portrait">Portrait</option>
            <option value="landscape">Landscape</option>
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
        <h2>Live Status Log</h2>
        <pre id="log">Ready.</pre>
    </div>

    <script>
        let token = localStorage.getItem('print_token') || '';

        async function init() {{
            try {{
                const res = await fetch('/api/health');
                const data = await res.json();
                const badge = document.getElementById('status-badge');
                if (data.canon_detected) {{
                    badge.innerHTML = '<span class="badge online">Canon G2010 Online</span>';
                }} else {{
                    badge.innerHTML = '<span class="badge offline">Canon G2010 Not Connected (USB)</span>';
                }}
                loadPrinters();
            }} catch(e) {{
                document.getElementById('status-badge').innerHTML = '<span class="badge offline">Server Unreachable</span>';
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

        async function pairDevice() {{
            const pin = document.getElementById('pin').value;
            try {{
                const res = await fetch('/api/pair', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ pin: pin, client_name: 'Mobile Browser' }})
                }});
                const data = await res.json();
                if (res.ok) {{
                    token = data.token;
                    localStorage.setItem('print_token', token);
                    document.getElementById('pair-status').innerHTML = '<span style="color:#4ade80">✅ Paired! Device ID: ' + data.device_id + '</span>';
                    log('Device paired successfully. Token saved.');
                }} else {{
                    document.getElementById('pair-status').innerHTML = '<span style="color:#f87171">❌ Pairing failed: ' + (data.error || data.detail) + '</span>';
                }}
            }} catch(e) {{
                alert('Pairing error: ' + e.message);
            }}
        }}

        async function submitPrint() {{
            if (!token) {{
                alert('Please pair with the PIN first.');
                return;
            }}
            const fileInput = document.getElementById('file');
            if (!fileInput.files[0]) {{
                alert('Please select a file to print.');
                return;
            }}
            const formData = new FormData();
            formData.append('file', fileInput.files[0]);
            formData.append('printer_name', document.getElementById('printers').value);
            formData.append('copies', document.getElementById('copies').value);
            formData.append('orientation', document.getElementById('orientation').value);
            formData.append('color_mode', document.getElementById('color_mode').value);
            formData.append('page_range', document.getElementById('page_range').value);

            log('Submitting print job...');
            try {{
                const res = await fetch('/api/print', {{
                    method: 'POST',
                    headers: {{ 'Authorization': 'Bearer ' + token }},
                    body: formData
                }});
                const data = await res.json();
                if (res.ok) {{
                    log('Job Accepted: ' + data.job_id + '\\nStatus: ' + data.status + '\\nPolling progress...');
                    pollJob(data.job_id);
                }} else {{
                    log('Print Failed: ' + (data.detail || data.error));
                }}
            }} catch(e) {{
                log('Error: ' + e.message);
            }}
        }}

        async function pollJob(jobId) {{
            const interval = setInterval(async () => {{
                try {{
                    const res = await fetch('/api/jobs/' + jobId, {{
                        headers: {{ 'Authorization': 'Bearer ' + token }}
                    }});
                    const job = await res.json();
                    log('Job ' + jobId + ' Status: ' + job.status.toUpperCase() + (job.error_message ? ' (' + job.error_message + ')' : ''));
                    if (job.status === 'completed' || job.status === 'failed') {{
                        clearInterval(interval);
                    }}
                }} catch(e) {{
                    clearInterval(interval);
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
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=False)
