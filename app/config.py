import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
TEMP_DIR = BASE_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

# Server Network Settings
SERVER_HOST = os.getenv("PRINT_SERVER_HOST", "0.0.0.0")
SERVER_PORT = int(os.getenv("PRINT_SERVER_PORT", "8765"))

# Canon PIXMA G2010 Detection Keywords (case-insensitive)
TARGET_PRINTER_PATTERNS = [
    "canon g2010",
    "canon g2000",
    "g2010 series",
    "g2000 series",
    "pixma g2010",
    "canon",
]

# Security Settings
# If ACCESS_PIN is non-empty, clients must provide this PIN to print
ACCESS_PIN = os.getenv("PRINT_PIN", "").strip()

# Restrict requests strictly to private local IP ranges
RESTRICT_TO_LOCAL_NETWORK = os.getenv("RESTRICT_LOCAL_NETWORK", "True").lower() in ("true", "1", "yes")

# Maximum upload size in Megabytes
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024

# Allowed file extensions
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".txt",
}

# Temporary files retention (minutes before automatic cleanup)
TEMP_FILE_LIFETIME_MINUTES = 30
