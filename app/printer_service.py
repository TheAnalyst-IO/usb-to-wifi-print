import os
import time
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import pythoncom
import win32print
import win32ui
import win32gui
import win32con
from PIL import Image, ImageDraw, ImageFont, ImageWin

from app.config import TARGET_PRINTER_PATTERNS
from app.document_processor import DocumentProcessor

logger = logging.getLogger("print_server.printer")

class PrinterService:
    """
    Manages Windows 10 Print Spooler integration, Canon PIXMA G2010 detection,
    DEVMODE configuration, and GDI printing pipelines.
    """

    PAPER_SIZE_MAP = {
        "a4": win32con.DMPAPER_A4,
        "letter": win32con.DMPAPER_LETTER,
        "legal": win32con.DMPAPER_LEGAL,
    }

    ORIENTATION_MAP = {
        "portrait": win32con.DMORIENT_PORTRAIT,
        "landscape": win32con.DMORIENT_LANDSCAPE,
    }

    COLOR_MAP = {
        "color": win32con.DMCOLOR_COLOR,
        "grayscale": win32con.DMCOLOR_MONOCHROME,
        "monochrome": win32con.DMCOLOR_MONOCHROME,
    }

    @staticmethod
    def list_printers() -> Dict[str, Any]:
        """
        Enumerates all Windows printers and flags Canon PIXMA G2010.
        """
        printers_list = []
        default_printer = ""
        try:
            default_printer = win32print.GetDefaultPrinter()
        except Exception:
            pass

        # Enum local and connected printers (Level 2 gives detailed info)
        raw_printers = win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS,
            None,
            2
        )

        canon_detected = False
        canon_printer_name = None

        for p in raw_printers:
            p_name = p.get("pPrinterName", "")
            driver_name = p.get("pDriverName", "")
            port_name = p.get("pPortName", "")
            status_flags = p.get("Status", 0)
            job_count = p.get("cJobs", 0)

            # Check if this printer matches Canon PIXMA G2010 keywords
            is_canon = False
            full_str = f"{p_name} {driver_name}".lower()
            for pattern in TARGET_PRINTER_PATTERNS:
                if pattern in full_str:
                    is_canon = True
                    canon_detected = True
                    canon_printer_name = p_name
                    break

            status_text = PrinterService._interpret_printer_status(status_flags)

            printers_list.append({
                "name": p_name,
                "driver": driver_name,
                "port": port_name,
                "is_default": (p_name == default_printer),
                "is_canon": is_canon,
                "status_code": status_flags,
                "status_text": status_text,
                "job_count": job_count,
            })

        # Sort so Canon printer appears first, followed by default, then others
        printers_list.sort(
            key=lambda x: (not x["is_canon"], not x["is_default"], x["name"].lower())
        )

        return {
            "printers": printers_list,
            "default_printer": default_printer,
            "canon_detected": canon_detected,
            "canon_printer_name": canon_printer_name,
            "total_printers": len(printers_list),
        }

    @staticmethod
    def set_default_printer(printer_name: str) -> bool:
        """Sets the selected printer as Windows default printer."""
        try:
            win32print.SetDefaultPrinter(printer_name)
            return True
        except Exception as e:
            logger.error(f"Failed to set default printer {printer_name}: {e}")
            raise RuntimeError(f"Could not set default printer: {e}")

    @staticmethod
    def get_printer_jobs(printer_name: str) -> List[Dict[str, Any]]:
        """Returns active print jobs in the Windows spooler for the given printer."""
        h_printer = None
        jobs = []
        try:
            h_printer = win32print.OpenPrinter(printer_name)
            raw_jobs = win32print.EnumJobs(h_printer, 0, -1, 1)
            for j in raw_jobs:
                jobs.append({
                    "job_id": j.get("JobId", 0),
                    "document": j.get("pDocument", "Untitled"),
                    "status_code": j.get("Status", 0),
                    "status_text": PrinterService._interpret_job_status(j.get("Status", 0)),
                    "total_pages": j.get("TotalPages", 0),
                    "pages_printed": j.get("PagesPrinted", 0),
                    "user_name": j.get("pUserName", ""),
                })
        except Exception as e:
            logger.warning(f"Could not retrieve jobs for {printer_name}: {e}")
        finally:
            if h_printer:
                win32print.ClosePrinter(h_printer)
        return jobs

    @staticmethod
    def print_document(
        file_path: Path,
        printer_name: str,
        orientation: str = "portrait",
        paper_size: str = "a4",
        color_mode: str = "color",
        copies: int = 1,
        doc_title: Optional[str] = None,
        output_file: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Prints a document (PDF, Image, or Text) via Windows GDI and the Print Spooler.
        Applies orientation, paper size, color mode, and copies.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        copies = max(1, min(int(copies), 99))
        orientation_val = PrinterService.ORIENTATION_MAP.get(orientation.lower(), win32con.DMORIENT_PORTRAIT)
        paper_size_val = PrinterService.PAPER_SIZE_MAP.get(paper_size.lower(), win32con.DMPAPER_A4)
        color_val = PrinterService.COLOR_MAP.get(color_mode.lower(), win32con.DMCOLOR_COLOR)

        title = doc_title or file_path.name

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

            # 1. Open Windows Printer
            h_printer = win32print.OpenPrinter(printer_name)
            p_info = win32print.GetPrinter(h_printer, 2)
            devmode = p_info.get("pDevMode")

            # 2. Configure DEVMODE parameters
            hardware_copies_supported = False
            if devmode:
                devmode.Orientation = orientation_val
                devmode.PaperSize = paper_size_val
                devmode.Color = color_val

                # Check if driver supports hardware collation / copies
                if bool(devmode.Fields & win32con.DM_COPIES):
                    devmode.Copies = copies
                    hardware_copies_supported = True
                else:
                    devmode.Copies = 1

            # 3. Create Printer Device Context (DC)
            hdc = win32gui.CreateDC("WINSPOOL", printer_name, devmode)
            cdc = win32ui.CreateDCFromHandle(hdc)

            # Determine loop copies: if driver natively handles copies, loop once; else loop software copies
            loop_iterations = 1 if hardware_copies_supported else copies

            total_pages_printed = 0
            job_id = None

            for copy_idx in range(loop_iterations):
                # Start Windows Print Document
                job_name = f"{title} (Copy {copy_idx+1})" if loop_iterations > 1 else title
                if output_file:
                    job_id = cdc.StartDoc(job_name, output_file)
                else:
                    job_id = cdc.StartDoc(job_name)

                # Printable dimensions from Device Context in device pixels
                pw = cdc.GetDeviceCaps(win32con.HORZRES)
                ph = cdc.GetDeviceCaps(win32con.VERTRES)

                # Render pages using DocumentProcessor
                page_generator = DocumentProcessor.render_pages_for_printing(
                    file_path=file_path,
                    color_mode=color_mode
                )

                for page_idx, page_img in enumerate(page_generator):
                    cdc.StartPage()

                    # Scale and center the image to the printable area, preserving aspect ratio
                    img_w, img_h = page_img.size
                    scale = min(pw / img_w, ph / img_h)
                    render_w = int(img_w * scale)
                    render_h = int(img_h * scale)
                    x_offset = int((pw - render_w) / 2)
                    y_offset = int((ph - render_h) / 2)

                    # Draw high-resolution bitmap onto Windows Printer DC using PIL ImageWin Dib
                    dib = ImageWin.Dib(page_img)
                    dib.draw(
                        cdc.GetHandleAttrib(),
                        (x_offset, y_offset, x_offset + render_w, y_offset + render_h)
                    )

                    cdc.EndPage()
                    total_pages_printed += 1

                cdc.EndDoc()

            return {
                "success": True,
                "job_id": job_id,
                "printer_name": printer_name,
                "document": title,
                "copies": copies,
                "total_pages": total_pages_printed,
                "orientation": orientation,
                "paper_size": paper_size.upper(),
                "color_mode": color_mode,
                "message": f"Successfully submitted {total_pages_printed} page(s) to Windows Print Spooler on '{printer_name}'."
            }

        except Exception as e:
            logger.error(f"Printing failed on '{printer_name}': {e}", exc_info=True)
            raise RuntimeError(f"Windows Spooler printing failed: {str(e)}")

        finally:
            # Safely release all Windows GDI handles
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
    def print_test_page(
        printer_name: str,
        paper_size: str = "a4",
        orientation: str = "portrait"
    ) -> Dict[str, Any]:
        """
        Generates and prints a hardware calibration & test page.
        Contains Canon G2010 test graphics, color alignment blocks,
        fine nozzle test grid, and system metadata.
        """
        # Generate test page image
        test_img = PrinterService._generate_test_image(printer_name)

        # Save to temp file
        from app.config import TEMP_DIR
        test_file = TEMP_DIR / f"test_page_{int(time.time())}.png"
        test_img.save(test_file, format="PNG")

        try:
            result = PrinterService.print_document(
                file_path=test_file,
                printer_name=printer_name,
                orientation=orientation,
                paper_size=paper_size,
                color_mode="color",
                copies=1,
                doc_title="Canon G2010 Test Calibration Page"
            )
            return result
        finally:
            try:
                test_file.unlink(missing_ok=True)
            except Exception:
                pass

    @staticmethod
    def _generate_test_image(printer_name: str) -> Image.Image:
        """Renders an attractive test page with color blocks, grid, and diagnostic metadata."""
        # 300 DPI A4 Canvas: 2480 x 3508
        w, h = 2480, 3508
        img = Image.new("RGB", (w, h), color="white")
        draw = ImageDraw.Draw(img)

        # Fonts
        font_large = None
        font_mid = None
        font_small = None
        for font_candidate in ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]:
            if os.path.exists(font_candidate):
                try:
                    font_large = ImageFont.truetype(font_candidate, 72)
                    font_mid = ImageFont.truetype(font_candidate, 42)
                    font_small = ImageFont.truetype(font_candidate, 30)
                    break
                except Exception:
                    pass
        if not font_large:
            font_large = ImageFont.load_default()
            font_mid = font_large
            font_small = font_large

        margin = 120

        # Outer decorative border
        draw.rectangle([(margin, margin), (w - margin, h - margin)], outline="#0284c7", width=6)
        draw.rectangle([(margin + 15, margin + 15), (w - margin - 15, h - margin - 15)], outline="#94a3b8", width=2)

        # Header Title
        draw.text((margin + 50, margin + 60), "CANON PIXMA G2010", fill="#b91c1c", font=font_large)
        draw.text((margin + 50, margin + 150), "Wireless Web Print Server — Calibration & Test Page", fill="#0f172a", font=font_mid)

        # Divider
        draw.line([(margin + 50, margin + 220), (w - margin - 50, margin + 220)], fill="#cbd5e1", width=4)

        # System Information Box
        info_y = margin + 260
        draw.rectangle([(margin + 50, info_y), (w - margin - 50, info_y + 360)], fill="#f8fafc", outline="#e2e8f0", width=3)

        from app.network_info import get_server_url, get_primary_ip
        import platform

        draw.text((margin + 80, info_y + 30), f"Target Printer:  {printer_name}", fill="#0f172a", font=font_mid)
        draw.text((margin + 80, info_y + 90), f"Print Server IP:  {get_primary_ip()}  ({get_server_url()})", fill="#0f172a", font=font_mid)
        draw.text((margin + 80, info_y + 150), f"Host System:      Windows {platform.version()} ({platform.machine()})", fill="#334155", font=font_small)
        draw.text((margin + 80, info_y + 200), f"Timestamp:        {time.strftime('%Y-%m-%d %H:%M:%S')}", fill="#334155", font=font_small)
        draw.text((margin + 80, info_y + 250), "Integration:      FastAPI + PyWin32 GDI Spooler Subsystem", fill="#334155", font=font_small)
        draw.text((margin + 80, info_y + 300), "Status:           OK — Print Spooler Connection Verified", fill="#15803d", font=font_mid)

        # Color Calibration Bands
        color_y = info_y + 440
        draw.text((margin + 50, color_y), "Color Reproduction Alignment Test", fill="#0f172a", font=font_mid)

        colors = [
            ("Black", "#000000"),
            ("Cyan", "#00ffff"),
            ("Magenta", "#ff00ff"),
            ("Yellow", "#ffff00"),
            ("Red", "#ff0000"),
            ("Green", "#00ff00"),
            ("Blue", "#0000ff"),
            ("50% Gray", "#808080"),
        ]

        band_w = (w - (margin * 2) - 100) // len(colors)
        band_h = 160
        bx = margin + 50
        by = color_y + 60

        for name, hex_val in colors:
            draw.rectangle([(bx, by), (bx + band_w - 10, by + band_h)], fill=hex_val, outline="#334155", width=2)
            draw.text((bx + 10, by + band_h + 15), name, fill="#334155", font=font_small)
            bx += band_w

        # Grayscale Gradient Ramp
        gray_y = by + band_h + 80
        draw.text((margin + 50, gray_y), "256-Level Grayscale Linearity Ramp", fill="#0f172a", font=font_mid)
        ramp_x = margin + 50
        ramp_y = gray_y + 60
        ramp_w = w - (margin * 2) - 100
        ramp_h = 80
        for i in range(ramp_w):
            val = int((i / ramp_w) * 255)
            draw.line([(ramp_x + i, ramp_y), (ramp_x + i, ramp_y + ramp_h)], fill=(val, val, val), width=1)
        draw.rectangle([(ramp_x, ramp_y), (ramp_x + ramp_w, ramp_y + ramp_h)], outline="#334155", width=2)

        # Nozzle Check & Alignment Grid
        grid_y = ramp_y + ramp_h + 70
        draw.text((margin + 50, grid_y), "Fine Nozzle Alignment Grid", fill="#0f172a", font=font_mid)
        gx = margin + 50
        gy = grid_y + 60
        gw = w - (margin * 2) - 100
        gh = 550
        draw.rectangle([(gx, gy), (gx + gw, gy + gh)], outline="#64748b", width=2)

        # Draw grid lines
        step = 50
        for x in range(gx, gx + gw, step):
            draw.line([(x, gy), (x, gy + gh)], fill="#e2e8f0", width=1)
        for y in range(gy, gy + gh, step):
            draw.line([(gx, y), (gx + gw, y)], fill="#e2e8f0", width=1)

        # Center crosshairs
        cx = gx + (gw // 2)
        cy = gy + (gh // 2)
        draw.line([(cx - 100, cy), (cx + 100, cy)], fill="#ef4444", width=3)
        draw.line([(cx, cy - 100), (cx, cy + 100)], fill="#ef4444", width=3)
        draw.ellipse([(cx - 60, cy - 60), (cx + 60, cy + 60)], outline="#ef4444", width=3)

        # Footer
        draw.text((margin + 50, h - margin - 80), "Canon PIXMA G2010 Print Server — Ready for Mobile Printing", fill="#64748b", font=font_small)
        draw.text((w - margin - 450, h - margin - 80), "Page 1 of 1 (Test Sheet)", fill="#64748b", font=font_small)

        return img

    @staticmethod
    def _interpret_printer_status(status_flags: int) -> str:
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

    @staticmethod
    def _interpret_job_status(status_flags: int) -> str:
        if status_flags == 0:
            return "Queued"
        reasons = []
        if status_flags & win32print.JOB_STATUS_PAUSED:
            reasons.append("Paused")
        if status_flags & win32print.JOB_STATUS_ERROR:
            reasons.append("Error")
        if status_flags & win32print.JOB_STATUS_DELETING:
            reasons.append("Deleting")
        if status_flags & win32print.JOB_STATUS_SPOOLING:
            reasons.append("Spooling")
        if status_flags & win32print.JOB_STATUS_PRINTING:
            reasons.append("Printing")
        if status_flags & win32print.JOB_STATUS_OFFLINE:
            reasons.append("Offline")
        if status_flags & win32print.JOB_STATUS_PAPEROUT:
            reasons.append("Paper Out")
        if status_flags & win32print.JOB_STATUS_PRINTED:
            reasons.append("Printed")
        if status_flags & win32print.JOB_STATUS_BLOCKED_DEVQ:
            reasons.append("Blocked")
        return ", ".join(reasons) if reasons else f"Status ({status_flags})"
