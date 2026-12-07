import logging
from typing import List, Dict, Any, Optional
import win32print
from app.config import CANON_KEYWORDS, DEFAULT_PRINTER_OVERRIDE

logger = logging.getLogger("print_bridge.printer_manager")

class PrinterManager:
    """Manages Windows printer discovery, Canon G2010 detection, and status polling."""

    @staticmethod
    def list_printers() -> Dict[str, Any]:
        """Enumerates all installed printers and identifies Canon PIXMA G2010."""
        printers_list: List[Dict[str, Any]] = []
        default_printer = ""
        try:
            default_printer = win32print.GetDefaultPrinter()
        except Exception:
            pass

        try:
            raw_printers = win32print.EnumPrinters(
                win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS,
                None,
                2
            )
        except Exception as e:
            logger.error(f"Failed to enumerate Windows printers: {e}")
            raw_printers = []

        canon_detected = False
        canon_printer_name = None

        for p in raw_printers:
            name = p.get("pPrinterName", "")
            driver = p.get("pDriverName", "")
            port = p.get("pPortName", "")
            status_flags = p.get("Status", 0)
            c_jobs = p.get("cJobs", 0)

            # Match Canon G2010 keywords
            is_canon = False
            combined_desc = f"{name} {driver}".lower()
            for pattern in CANON_KEYWORDS:
                if pattern in combined_desc:
                    is_canon = True
                    canon_detected = True
                    canon_printer_name = name
                    break

            status_text = PrinterManager._decode_status(status_flags)

            printers_list.append({
                "name": name,
                "driver": driver,
                "port": port,
                "is_default": (name == default_printer),
                "is_canon": is_canon,
                "status_code": status_flags,
                "status_text": status_text,
                "active_jobs": c_jobs,
                "is_ready": (status_text == "Ready" or status_flags == 0)
            })

        # Sort Canon first, then default, then alphabetical
        printers_list.sort(
            key=lambda x: (not x["is_canon"], not x["is_default"], x["name"].lower())
        )

        return {
            "printers": printers_list,
            "default_printer": default_printer,
            "canon_detected": canon_detected,
            "canon_printer_name": canon_printer_name,
            "total_printers": len(printers_list)
        }

    @staticmethod
    def get_target_printer(requested_name: Optional[str] = None) -> str:
        """Determines the appropriate printer to route the job to."""
        discovery = PrinterManager.list_printers()
        available_names = [p["name"] for p in discovery["printers"]]

        if not available_names:
            raise RuntimeError("No printers are installed on this Windows system.")

        # 1. If explicit printer requested and valid, use it
        if requested_name and requested_name.strip() in available_names:
            return requested_name.strip()

        # 2. If configured override exists and valid, use it
        if DEFAULT_PRINTER_OVERRIDE and DEFAULT_PRINTER_OVERRIDE in available_names:
            return DEFAULT_PRINTER_OVERRIDE

        # 3. If Canon G2010 detected, prioritize it
        if discovery["canon_detected"] and discovery["canon_printer_name"]:
            return discovery["canon_printer_name"]

        # 4. Fall back to Windows default printer
        if discovery["default_printer"] and discovery["default_printer"] in available_names:
            return discovery["default_printer"]

        return available_names[0]

    @staticmethod
    def _decode_status(status_flags: int) -> str:
        if status_flags == 0:
            return "Ready"
        reasons = []
        if status_flags & win32print.PRINTER_STATUS_PAUSED:
            reasons.append("Paused")
        if status_flags & win32print.PRINTER_STATUS_ERROR:
            reasons.append("Error")
        if status_flags & win32print.PRINTER_STATUS_PAPER_JAM:
            reasons.append("Paper Jam")
        if status_flags & win32print.PRINTER_STATUS_PAPER_OUT:
            reasons.append("Paper Out")
        if status_flags & win32print.PRINTER_STATUS_OFFLINE:
            reasons.append("Offline")
        if status_flags & win32print.PRINTER_STATUS_BUSY:
            reasons.append("Busy")
        if status_flags & win32print.PRINTER_STATUS_PRINTING:
            reasons.append("Printing")
        if status_flags & win32print.PRINTER_STATUS_USER_INTERVENTION:
            reasons.append("User Intervention Required")
        return ", ".join(reasons) if reasons else f"Status ({status_flags})"
