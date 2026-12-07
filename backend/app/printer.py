import os
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import pythoncom
import win32print
import win32ui
import win32gui
import win32con
from PIL import ImageWin

from app.document_processor import DocumentProcessor

logger = logging.getLogger("canon_print.printer")

CANON_TARGET_KEYWORDS = [
    "canon g2010 series",
    "canon g2010",
    "g2010 series",
    "canon g2000",
    "g2010",
    "pixma g2010",
    "canon"
]

class WindowsPrinterService:
    """
    Integrates with the native Windows 10 Print Spooler using PyWin32 and GDI.
    Does not modify persistent printer registry settings; applies options per-job via DEVMODE.
    """

    ORIENTATION_MAP = {
        "portrait": win32con.DMORIENT_PORTRAIT,
        "landscape": win32con.DMORIENT_LANDSCAPE,
    }

    PAPER_SIZE_MAP = {
        "a4": win32con.DMPAPER_A4,
        "letter": win32con.DMPAPER_LETTER,
    }

    COLOR_MAP = {
        "color": win32con.DMCOLOR_COLOR,
        "grayscale": win32con.DMCOLOR_MONOCHROME,
        "monochrome": win32con.DMCOLOR_MONOCHROME,
    }

    @staticmethod
    def list_printers() -> Dict[str, Any]:
        """
        Discovers all installed Windows printers and identifies Canon PIXMA G2010.
        Returns detailed device capabilities without modifying any printer settings.
        """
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
            job_count = p.get("cJobs", 0)

            # Match Canon G2010 keywords
            is_canon = False
            combined = f"{name} {driver}".lower()
            for kw in CANON_TARGET_KEYWORDS:
                if kw in combined:
                    is_canon = True
                    canon_detected = True
                    canon_printer_name = name
                    break

            status_text = WindowsPrinterService._decode_status(status_flags)

            # Inspect driver capabilities via DEVMODE
            capabilities = WindowsPrinterService._get_printer_capabilities(name)

            printers_list.append({
                "name": name,
                "driver": driver,
                "port": port,
                "is_default": (name == default_printer),
                "is_canon": is_canon,
                "status_code": status_flags,
                "status_text": status_text,
                "job_count": job_count,
                "capabilities": capabilities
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
    def _get_printer_capabilities(printer_name: str) -> Dict[str, Any]:
        """Inspects DEVMODE supported fields without altering printer configuration."""
        caps = {
            "supports_color": True,
            "supports_orientation": True,
            "supports_a4": True,
            "supports_hardware_copies": False
        }
        h_printer = None
        try:
            h_printer = win32print.OpenPrinter(printer_name)
            p_info = win32print.GetPrinter(h_printer, 2)
            devmode = p_info.get("pDevMode")
            if devmode:
                fields = devmode.Fields
                caps["supports_hardware_copies"] = bool(fields & win32con.DM_COPIES)
                caps["supports_orientation"] = bool(fields & win32con.DM_ORIENTATION)
                caps["supports_a4"] = bool(fields & win32con.DM_PAPERSIZE)
                caps["supports_color"] = bool(fields & win32con.DM_COLOR)
        except Exception as e:
            logger.debug(f"Could not inspect DEVMODE fields for {printer_name}: {e}")
        finally:
            if h_printer:
                win32print.ClosePrinter(h_printer)
        return caps

    @staticmethod
    def get_target_printer(requested_name: Optional[str] = None) -> str:
        """Resolves target printer: requested -> Canon G2010 -> default printer."""
        discovery = WindowsPrinterService.list_printers()
        installed_names = [p["name"] for p in discovery["printers"]]

        if not installed_names:
            raise RuntimeError("No Windows printers are currently installed or accessible.")

        if requested_name and requested_name.strip() in installed_names:
            return requested_name.strip()

        if discovery["canon_detected"] and discovery["canon_printer_name"]:
            return discovery["canon_printer_name"]

        if discovery["default_printer"] and discovery["default_printer"] in installed_names:
            return discovery["default_printer"]

        return installed_names[0]

    @staticmethod
    def print_document(
        file_path: Path,
        printer_name: str,
        document_title: str,
        copies: int = 1,
        orientation: str = "portrait",
        paper_size: str = "a4",
        color_mode: str = "color",
        page_range: Optional[str] = None,
        output_file: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Renders the document at 300 DPI and streams pages to the Windows Print Spooler.
        Uses in-memory DEVMODE overrides; never mutates default printer settings.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        copies = max(1, min(int(copies), 99))
        orient_val = WindowsPrinterService.ORIENTATION_MAP.get(orientation.lower(), win32con.DMORIENT_PORTRAIT)
        paper_val = WindowsPrinterService.PAPER_SIZE_MAP.get(paper_size.lower(), win32con.DMPAPER_A4)
        color_val = WindowsPrinterService.COLOR_MAP.get(color_mode.lower(), win32con.DMCOLOR_COLOR)

        h_printer = None
        hdc = None
        cdc = None
        com_initialized = False

        try:
            try:
                pythoncom.CoInitialize()
                com_initialized = True
            except Exception:
                pass

            # 1. Open Printer Handle & Copy DEVMODE
            h_printer = win32print.OpenPrinter(printer_name)
            p_info = win32print.GetPrinter(h_printer, 2)
            devmode = p_info.get("pDevMode")

            hardware_copies_supported = False
            if devmode:
                devmode.Orientation = orient_val
                devmode.PaperSize = paper_val
                devmode.Color = color_val

                if bool(devmode.Fields & win32con.DM_COPIES):
                    devmode.Copies = copies
                    hardware_copies_supported = True
                else:
                    devmode.Copies = 1

            # 2. Create GDI Device Context with job DEVMODE
            hdc = win32gui.CreateDC("WINSPOOL", printer_name, devmode)
            cdc = win32ui.CreateDCFromHandle(hdc)

            loop_copies = 1 if hardware_copies_supported else copies
            total_pages_printed = 0
            spooler_job_id = None

            for copy_idx in range(loop_copies):
                title = f"{document_title} (Copy {copy_idx+1})" if loop_copies > 1 else document_title
                if output_file:
                    spooler_job_id = cdc.StartDoc(title, output_file)
                else:
                    spooler_job_id = cdc.StartDoc(title)

                pw = cdc.GetDeviceCaps(win32con.HORZRES)
                ph = cdc.GetDeviceCaps(win32con.VERTRES)

                # Render pages via DocumentProcessor (PyMuPDF for PDF, Pillow for images)
                page_gen = DocumentProcessor.render_pages_for_printing(
                    file_path=file_path,
                    color_mode=color_mode,
                    page_range=page_range,
                    dpi=300
                )

                for page_num, page_img in page_gen:
                    cdc.StartPage()

                    # Scale and center on printable canvas preserving aspect ratio
                    img_w, img_h = page_img.size
                    scale = min(pw / img_w, ph / img_h)
                    render_w = int(img_w * scale)
                    render_h = int(img_h * scale)
                    x_offset = int((pw - render_w) / 2)
                    y_offset = int((ph - render_h) / 2)

                    # Blit DIB onto Windows DC
                    dib = ImageWin.Dib(page_img)
                    dib.draw(
                        cdc.GetHandleAttrib(),
                        (x_offset, y_offset, x_offset + render_w, y_offset + render_h)
                    )

                    cdc.EndPage()
                    total_pages_printed += 1

                cdc.EndDoc()

            return {
                "spooler_submitted": True,
                "spooler_job_id": spooler_job_id,
                "printer_name": printer_name,
                "total_pages": total_pages_printed,
                "copies": copies,
                "orientation": orientation,
                "paper_size": paper_size.upper(),
                "color_mode": color_mode,
                "message": f"Print job confirmed and spooled to '{printer_name}'."
            }

        except Exception as e:
            logger.error(f"GDI Print execution failed on '{printer_name}': {e}", exc_info=True)
            raise RuntimeError(f"Windows Spooler submission error: {str(e)}")

        finally:
            if cdc:
                try:
                    cdc.DeleteDC()
                except Exception:
                    pass
            if h_printer:
                try:
                    win32print.ClosePrinter(h_printer)
                except Exception:
                    pass
            if com_initialized:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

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
