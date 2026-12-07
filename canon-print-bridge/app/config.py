import os
import json
import socket
import logging
from pathlib import Path
from typing import Dict, Any, List

logger = logging.getLogger("print_bridge.config")

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "config.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "server": {
        "host": "0.0.0.0",
        "port": 8765,
        "restrict_local_network": True
    },
    "security": {
        "pairing_pin": "1234",
        "token_expiry_hours": 720,
        "max_upload_mb": 50
    },
    "printer": {
        "default_printer_override": "",
        "canon_keywords": [
            "canon g2010",
            "g2010 series",
            "canon g2000",
            "pixma g2010",
            "canon"
        ]
    },
    "storage": {
        "uploads_dir": "uploads",
        "logs_dir": "logs",
        "temp_file_retention_minutes": 60,
        "max_job_history": 100
    }
}

def load_config() -> Dict[str, Any]:
    cfg = DEFAULT_CONFIG.copy()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
                for section in cfg:
                    if section in user_cfg:
                        cfg[section].update(user_cfg[section])
        except Exception as e:
            logger.warning(f"Failed to read config.json, using defaults: {e}")
    return cfg

_cfg = load_config()

# Server Settings
HOST: str = os.getenv("PRINT_SERVER_HOST", _cfg["server"]["host"])
PORT: int = int(os.getenv("PRINT_SERVER_PORT", _cfg["server"]["port"]))
RESTRICT_LOCAL_NETWORK: bool = _cfg["server"]["restrict_local_network"]

# Security Settings
PAIRING_PIN: str = os.getenv("PRINT_PIN", _cfg["security"]["pairing_pin"]).strip()
TOKEN_EXPIRY_HOURS: int = int(_cfg["security"]["token_expiry_hours"])
MAX_UPLOAD_MB: int = int(_cfg["security"]["max_upload_mb"])
MAX_UPLOAD_BYTES: int = MAX_UPLOAD_MB * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

# Printer Settings
DEFAULT_PRINTER_OVERRIDE: str = _cfg["printer"]["default_printer_override"].strip()
CANON_KEYWORDS: List[str] = _cfg["printer"]["canon_keywords"]

# Storage & Dirs
UPLOADS_DIR: Path = BASE_DIR / _cfg["storage"]["uploads_dir"]
LOGS_DIR: Path = BASE_DIR / _cfg["storage"]["logs_dir"]
DATA_DIR: Path = BASE_DIR / "data"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

TEMP_FILE_RETENTION_MINUTES: int = int(_cfg["storage"]["temp_file_retention_minutes"])
MAX_JOB_HISTORY: int = int(_cfg["storage"]["max_job_history"])

def get_primary_local_ip() -> str:
    """Discovers the active Wi-Fi / Ethernet IPv4 address."""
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
