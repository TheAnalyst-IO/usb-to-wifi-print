import os
import re
import uuid
import ipaddress
import logging
from pathlib import Path
from typing import Tuple, Optional
from fastapi import Request, HTTPException, status

logger = logging.getLogger("canon_print.security")

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_PIN: str = os.getenv("PRINT_PIN", "1234").strip()
MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "50"))
MAX_UPLOAD_BYTES: int = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

def is_private_network_ip(ip_str: str) -> bool:
    """Verifies that the client IP belongs to RFC 1918 private / loopback ranges."""
    if not ip_str or ip_str in ("::1", "localhost", "127.0.0.1", "testclient"):
        return True
    if ip_str.startswith("::ffff:"):
        ip_str = ip_str.replace("::ffff:", "")
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return ip_obj.is_private or ip_obj.is_loopback
    except ValueError:
        return False

def validate_client_network(request: Request):
    """Enforces that requests originate exclusively from the local LAN / Wi-Fi."""
    client_host = request.client.host if request.client else "127.0.0.1"
    if not is_private_network_ip(client_host):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Print service is restricted strictly to the private local network."
        )

def require_pin(request: Request):
    """FastAPI dependency to enforce PIN authentication for operations."""
    provided_pin = (
        request.headers.get("X-Print-PIN")
        or request.query_params.get("pin")
    )
    # Also check Bearer token if supplied as PIN
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        provided_pin = auth_header[7:].strip()

    if not provided_pin or provided_pin.strip() != DEFAULT_PIN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing Access PIN."
        )

def sanitize_filename(filename: str) -> str:
    """Removes path traversal and non-whitelisted characters."""
    base = os.path.basename(filename)
    clean = re.sub(r'[^a-zA-Z0-9_\-\. ]', '_', base)
    return clean[:100] if clean else "document"

def validate_uploaded_file(filename: str, content: bytes) -> Tuple[bool, str]:
    """Validates file extension, maximum file size, and magic byte headers."""
    if not content or len(content) == 0:
        return False, "File is empty (0 bytes)."

    if len(content) > MAX_UPLOAD_BYTES:
        return False, f"File exceeds maximum allowed upload size of {MAX_UPLOAD_MB} MB."

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."

    # Validate file magic bytes
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            return False, "Invalid PDF: Missing '%PDF-' magic header signature."
    elif ext in (".jpg", ".jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            return False, "Invalid JPEG: Missing SOI magic marker."
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, "Invalid PNG: Missing PNG magic signature."

    return True, ""

def save_uploaded_file(filename: str, content: bytes) -> Tuple[str, Path]:
    """Saves file to uploads directory under an isolated UUID."""
    ext = Path(filename).suffix.lower()
    file_id = uuid.uuid4().hex
    target_path = UPLOADS_DIR / f"{file_id}{ext}"
    with open(target_path, "wb") as f:
        f.write(content)
    return file_id, target_path
