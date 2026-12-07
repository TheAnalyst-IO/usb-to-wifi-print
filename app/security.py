import os
import re
import uuid
import time
from pathlib import Path
from typing import Optional, Tuple
from fastapi import Request, HTTPException, status
from app.config import (
    ACCESS_PIN,
    RESTRICT_TO_LOCAL_NETWORK,
    ALLOWED_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_SIZE_MB,
    TEMP_DIR,
    TEMP_FILE_LIFETIME_MINUTES,
)
from app.network_info import is_private_ip

# Magic byte signatures for authorized file formats
MAGIC_SIGNATURES = {
    "pdf": [b"%PDF-"],
    "png": [b"\x89PNG\r\n\x1a\n"],
    "jpeg": [b"\xff\xd8\xff"],
    "webp": [b"RIFF"],  # RIFF....WEBP
    "bmp": [b"BM"],
}

def validate_client_network(request: Request):
    """
    Enforces that incoming requests originate solely from the local private network (LAN/Wi-Fi).
    """
    if not RESTRICT_TO_LOCAL_NETWORK:
        return

    client_host = request.client.host if request.client else "127.0.0.1"
    if not is_private_ip(client_host):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: This print server is restricted strictly to local Wi-Fi / LAN devices."
        )

def verify_access_pin(provided_pin: Optional[str]) -> bool:
    """
    Validates optional or configured access PIN.
    """
    if not ACCESS_PIN:
        return True
    return bool(provided_pin and provided_pin.strip() == ACCESS_PIN)

def check_pin_dependency(request: Request):
    """FastAPI dependency for endpoints requiring PIN authentication."""
    if not ACCESS_PIN:
        return
    pin = request.headers.get("X-Print-PIN") or request.query_params.get("pin")
    if not verify_access_pin(pin):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing Access PIN."
        )

def sanitize_filename(filename: str) -> str:
    """Removes path traversal and invalid characters from filename."""
    base = os.path.basename(filename)
    clean = re.sub(r'[^a-zA-Z0-9_\-\. ]', '_', base)
    return clean[:100] if clean else "document"

def validate_uploaded_bytes(content: bytes, original_filename: str) -> Tuple[bool, str]:
    """
    Validates file extension, maximum file size, and file magic bytes.
    Returns (is_valid, error_message).
    """
    if len(content) == 0:
        return False, "Uploaded file is empty (0 bytes)."

    if len(content) > MAX_UPLOAD_BYTES:
        return False, f"File exceeds maximum upload size of {MAX_UPLOAD_SIZE_MB} MB."

    ext = Path(original_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file type '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}."

    # Validate magic bytes
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            return False, "Invalid PDF file header."
    elif ext in (".jpg", ".jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            return False, "Invalid JPEG file header."
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, "Invalid PNG file header."
    elif ext == ".bmp":
        if not content.startswith(b"BM"):
            return False, "Invalid BMP file header."
    elif ext == ".webp":
        if not (content.startswith(b"RIFF") and b"WEBP" in content[:16]):
            return False, "Invalid WEBP file header."
    elif ext == ".txt":
        # Text file validation: ensure reasonable encoding without binary null bytes
        if b"\x00" in content[:1024]:
            return False, "Binary file detected with .txt extension."

    return True, ""

def save_uploaded_file_safely(content: bytes, original_filename: str) -> Tuple[str, Path]:
    """
    Generates a secure UUID-based filename and saves bytes to temp directory.
    Returns (job_id, saved_path).
    """
    ext = Path(original_filename).suffix.lower()
    job_id = uuid.uuid4().hex
    safe_name = f"{job_id}{ext}"
    saved_path = TEMP_DIR / safe_name
    
    with open(saved_path, "wb") as f:
        f.write(content)
        
    return job_id, saved_path

def cleanup_stale_temp_files():
    """Removes temporary files older than TEMP_FILE_LIFETIME_MINUTES."""
    now = time.time()
    cutoff = now - (TEMP_FILE_LIFETIME_MINUTES * 60)
    for p in TEMP_DIR.iterdir():
        if p.is_file():
            try:
                if p.stat().st_mtime < cutoff:
                    p.unlink(missing_ok=True)
            except Exception:
                pass
