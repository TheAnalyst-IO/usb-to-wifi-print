# Canon PIXMA G2010 Wireless Print Backend

A lightweight, headless Windows 10 printing bridge that enables Android smartphones on the same Wi-Fi network to print documents and photos through a USB-connected Canon PIXMA G2010 printer via the native Windows Print Spooler and installed Canon driver.

---

## 🏗️ Architecture

```
Android Client (App or Mobile Browser)
                  ↓ Local Wi-Fi (HTTP REST API Port 8765)
FastAPI Windows Backend
  ├── security.py          (RFC 1918 Private LAN filter + PIN Auth + Magic Byte Checks)
  ├── document_processor.py(PyMuPDF 300 DPI vector rasterization + Pillow EXIF handling)
  ├── printer.py           (Windows GDI Spooler Controller + DEVMODE per-job options)
  ├── jobs.py              (Thread-safe job state tracker + automatic file cleanup)
  └── main.py              (FastAPI application & mobile web testing interface)
                  ↓
       Windows Print Spooler (spoolsv.exe)
                  ↓
       Canon G2010 Series MP Driver (Windows x64 Rasterizer)
                  ↓ USB Port (USB001 / WINSPOOL)
       Canon PIXMA G2010 Printer
```

---

## 📦 Technology Stack

- **Python**: 3.9+ / 3.11+
- **FastAPI & Uvicorn**: Lightweight, asynchronous REST API.
- **pywin32**: Direct C++ Win32 Spooler integration (`win32print`, `win32ui`, `win32gui`, `win32con`, `pythoncom`).
- **PyMuPDF (`fitz`)**: Fast vector PDF rendering engine generating 300 DPI bitmaps without external dependencies.
- **Pillow**: Image processing engine with EXIF auto-rotation handling for mobile photos and alpha flattening.
- **psutil**: Process memory and CPU telemetry.

---

## 🚀 Setup & Execution

### 1. Windows Firewall (One-Time Setup)
Run in **PowerShell as Administrator** to allow incoming requests on port `8765` for **Private Wi-Fi networks only**:
```powershell
New-NetFirewallRule -DisplayName "Canon Print Backend (Port 8765)" -Direction Inbound -LocalPort 8765 -Protocol TCP -Action Allow -Profile Private
```

### 2. Launch the Backend
Navigate to `c:\print app\backend`:
- **Foreground mode (terminal console):**
  ```cmd
  start.bat
  ```
- **Headless background mode (`pythonw.exe` without console window):**
  ```cmd
  start.bat /background
  ```
- **Stop running backend:**
  ```cmd
  stop.bat
  ```

### 3. Automatic Startup on Windows Logon
Double-click `install.bat` (or run as Administrator) to create a Windows Scheduled Task (`CanonPrintBackend`).
> [!NOTE]
> Running as a Scheduled Task on user logon executes inside Session 1 (interactive user session), providing full access to user-mode Canon GDI drivers without desktop GUI windows.

---

## 🌐 API Reference

### 1. Check Health & Telemetry
```http
GET /api/health
```
**Response (200 OK):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime_seconds": 45.2,
  "host_ip": "192.168.1.50",
  "port": 8765,
  "memory_mb": 55.4,
  "cpu_percent": 0.0,
  "canon_detected": true,
  "canon_printer_name": "Canon G2010 series",
  "default_printer": "Canon G2010 series",
  "total_printers": 3,
  "active_jobs_count": 0
}
```

### 2. List Available Printers & Capabilities
```http
GET /api/printers
```
**Response (200 OK):**
```json
{
  "printers": [
    {
      "name": "Canon G2010 series",
      "driver": "Canon G2010 series",
      "port": "USB001",
      "is_default": true,
      "is_canon": true,
      "status_code": 0,
      "status_text": "Ready",
      "job_count": 0,
      "capabilities": {
        "supports_color": true,
        "supports_orientation": true,
        "supports_a4": true,
        "supports_hardware_copies": true
      }
    }
  ],
  "default_printer": "Canon G2010 series",
  "canon_detected": true,
  "canon_printer_name": "Canon G2010 series",
  "total_printers": 1
}
```

### 3. Submit Print Job
```http
POST /api/print
X-Print-PIN: 1234
Content-Type: multipart/form-data

file: [binary payload: PDF, JPG, PNG]
printer_name: "Canon G2010 series"  (optional, defaults to Canon)
copies: 1                            (1 - 99)
orientation: "portrait"              ("portrait" or "landscape")
paper_size: "a4"                     ("a4" or "letter")
color_mode: "color"                  ("color" or "grayscale")
page_range: "1-3"                    (optional for PDF, e.g. "1-3, 5")
```
**Response (202 Accepted):**
```json
{
  "success": true,
  "job_id": "7b3f9d1a8c...",
  "status": "accepted",
  "printer_name": "Canon G2010 series",
  "document_name": "report.pdf",
  "copies": 1,
  "paper_size": "A4",
  "message": "Print job accepted and queued for 'Canon G2010 series'."
}
```

### 4. Check Print Job Status
```http
GET /api/jobs/{job_id}
```
**Response (200 OK):**
```json
{
  "job_id": "7b3f9d1a8c...",
  "status": "spooled",
  "printer_name": "Canon G2010 series",
  "document_name": "report.pdf",
  "file_type": "PDF",
  "file_size_bytes": 524288,
  "copies": 1,
  "orientation": "portrait",
  "paper_size": "a4",
  "color_mode": "color",
  "total_pages": 3,
  "spooler_job_id": 15,
  "created_at": 1732116000.0,
  "updated_at": 1732116001.2,
  "completed_at": 1732116001.2,
  "error_message": null
}
```

---

## 🔒 Security & Safe Handling

1. **Private Network Restriction:** All incoming connections are verified against RFC 1918 subnets (`192.168.x.x`, `10.x.x.x`, `172.16-31.x.x`). Non-LAN connections return `403 Forbidden`.
2. **PIN Authentication:** Operations require the configured PIN (`1234` default or via `PRINT_PIN` env var) provided in the `X-Print-PIN` header or query string.
3. **Magic Byte Verification:** Inspects binary headers (`%PDF-`, `\x89PNG`, `\xff\xd8\xff`). Spoofed extensions or executables are rejected with `400 Bad Request`.
4. **Isolated Path Handling:** User filenames are sanitized with `os.path.basename` and saved with isolated UUIDs.
5. **Automatic Cleanup:** Temporary files are deleted immediately after spooling; an automated background routine sweeps orphaned files older than 60 minutes.
6. **No Printer Settings Mutation:** In-memory DEVMODE overrides are applied per-document DC; persistent Windows printer settings and registry entries are never modified.

---

## 📱 Mobile Testing from Android Browser

1. Connect Android phone to the same Wi-Fi router.
2. Open Chrome or Samsung Internet and go to:
   ```
   http://192.168.1.50:8765/
   ```
3. Enter PIN (`1234`), choose a PDF or photo, and tap **"🖨️ Print Document"**.
4. The live status log monitors progress: `ACCEPTED` → `PROCESSING` → `SPOOLED` → `COMPLETED`.
