import os
import re
import json
import time
import uuid
import secrets
import ipaddress
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from fastapi import Request, HTTPException, status

from app.config import (
    PAIRING_PIN,
    TOKEN_EXPIRY_HOURS,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_MB,
    ALLOWED_EXTENSIONS,
    UPLOADS_DIR,
    DATA_DIR,
    RESTRICT_LOCAL_NETWORK
)

logger = logging.getLogger("print_bridge.security")
TOKENS_FILE = DATA_DIR / "paired_tokens.json"

def _load_tokens() -> Dict[str, Any]:
    if TOKENS_FILE.exists():
        try:
            with open(TOKENS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load tokens file: {e}")
    return {}

def _save_tokens(tokens: Dict[str, Any]):
    try:
        with open(TOKENS_FILE, "w", encoding="utf-8") as f:
            json.dump(tokens, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to save tokens file: {e}")

def is_private_ip(ip_str: str) -> bool:
    """Checks whether an IP address belongs to RFC 1918 private / loopback ranges."""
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
    if not RESTRICT_LOCAL_NETWORK:
        return
    client_host = request.client.host if request.client else "127.0.0.1"
    if not is_private_ip(client_host):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Print Bridge is restricted strictly to local Wi-Fi / LAN."
        )

def pair_device(pin: str, client_name: str = "Android Device") -> Dict[str, Any]:
    """Validates pairing PIN and issues a persistent authentication token."""
    if not pin or pin.strip() != PAIRING_PIN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid pairing PIN."
        )

    token = secrets.token_hex(32)
    device_id = uuid.uuid4().hex[:12]
    now = time.time()
    expires_at = now + (TOKEN_EXPIRY_HOURS * 3600)

    tokens = _load_tokens()
    tokens[token] = {
        "device_id": device_id,
        "client_name": client_name[:50],
        "created_at": now,
        "expires_at": expires_at
    }
    _save_tokens(tokens)

    logger.info(f"Paired new device '{client_name}' (ID: {device_id})")
    return {
        "success": True,
        "device_id": device_id,
        "token": token,
        "token_type": "Bearer",
        "expires_in_hours": TOKEN_EXPIRY_HOURS,
        "message": "Device paired successfully."
    }

def verify_token(token: str) -> bool:
    """Verifies that the provided token is valid and unexpired."""
    if not token:
        return False
    tokens = _load_tokens()
    record = tokens.get(token)
    if not record:
        return False
    if time.time() > record.get("expires_at", 0):
        # Expired token
        return False
    return True

def require_auth(request: Request):
    """FastAPI dependency to protect endpoints requiring device authentication."""
    auth_header = request.headers.get("Authorization", "")
    token = ""
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
    elif "X-Print-Token" in request.headers:
        token = request.headers["X-Print-Token"].strip()
    elif "token" in request.query_params:
        token = request.query_params["token"].strip()

    if not verify_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Missing or invalid device token. Pair with /api/pair first."
        )

def sanitize_filename(filename: str) -> str:
    """Removes path traversal and invalid characters from filename."""
    base = os.path.basename(filename)
    clean = re.sub(r'[^a-zA-Z0-9_\-\. ]', '_', base)
    return clean[:100] if clean else "document"

def validate_uploaded_file(filename: str, content: bytes) -> Tuple[bool, str]:
    """Validates file extension, size, and magic bytes for PDF, JPG, and PNG."""
    if not content or len(content) == 0:
        return False, "File is empty (0 bytes)."

    if len(content) > MAX_UPLOAD_BYTES:
        return False, f"File exceeds maximum allowed upload size of {MAX_UPLOAD_MB} MB."

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."

    # Validate file magic bytes
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            return False, "Invalid PDF: Missing %PDF- magic signature."
    elif ext in (".jpg", ".jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            return False, "Invalid JPEG: Missing SOI marker."
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, "Invalid PNG: Missing PNG header signature."

    return True, ""

def save_uploaded_file_safely(original_filename: str, content: bytes) -> Tuple[str, Path]:
    """Saves uploaded document bytes safely with a UUID-based filename."""
    ext = Path(original_filename).suffix.lower()
    job_id = uuid.uuid4().hex
    safe_file = UPLOADS_DIR / f"{job_id}{ext}"
    with open(safe_file, "wb") as f:
        f.write(content)
    return job_id, safe_file
