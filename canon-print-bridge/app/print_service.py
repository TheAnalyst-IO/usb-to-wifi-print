import os
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional
import pythoncom
import win32print
import win32ui
import win32gui
import win32con
from PIL import ImageWin

from app.job_manager import job_manager, JobStatus
from app.pdf_handler import PDFHandler
from app.image_handler import ImageHandler

logger = logging.getLogger("print_bridge.print_service")

class PrintService:
    """Executes document rendering and Windows GDI Print Spooler submission."""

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
    def execute_print_job(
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
        Renders and spools the document directly to the Windows printer driver.
        Initializes COM apartment and manages all GDI Device Context handles.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        copies = max(1, min(int(copies), 99))
        orientation_val = PrintService.ORIENTATION_MAP.get(orientation.lower(), win32con.DMORIENT_PORTRAIT)
        paper_size_val = PrintService.PAPER_SIZE_MAP.get(paper_size.lower(), win32con.DMPAPER_A4)
        color_val = PrintService.COLOR_MAP.get(color_mode.lower(), win32con.DMCOLOR_COLOR)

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

            # 1. Open Windows Printer Handle
            h_printer = win32print.OpenPrinter(printer_name)
            p_info = win32print.GetPrinter(h_printer, 2)
            devmode = p_info.get("pDevMode")

            # 2. Configure DEVMODE settings
            hardware_copies_supported = False
            if devmode:
                devmode.Orientation = orientation_val
                devmode.PaperSize = paper_size_val
                devmode.Color = color_val

                if bool(devmode.Fields & win32con.DM_COPIES):
                    devmode.Copies = copies
                    hardware_copies_supported = True
                else:
                    devmode.Copies = 1

            # 3. Create Windows GDI Device Context
            hdc = win32gui.CreateDC("WINSPOOL", printer_name, devmode)
            cdc = win32ui.CreateDCFromHandle(hdc)

            loop_copies = 1 if hardware_copies_supported else copies
            ext = file_path.suffix.lower()

            total_pages_printed = 0
            spooler_job_id = None

            for copy_idx in range(loop_copies):
                job_title = f"{document_title} (Copy {copy_idx+1})" if loop_copies > 1 else document_title
                if output_file:
                    spooler_job_id = cdc.StartDoc(job_title, output_file)
                else:
                    spooler_job_id = cdc.StartDoc(job_title)

                # Printable dimensions in device pixels
                pw = cdc.GetDeviceCaps(win32con.HORZRES)
                ph = cdc.GetDeviceCaps(win32con.VERTRES)

                if ext == ".pdf":
                    # Stream rendered pages from PDFHandler
                    page_gen = PDFHandler.render_pdf_pages(
                        file_path=file_path,
                        page_range_str=page_range,
                        color_mode=color_mode,
                        dpi=300
                    )
                    for page_num, page_img in page_gen:
                        cdc.StartPage()
                        PrintService._draw_image_fitted(cdc, page_img, pw, ph)
                        cdc.EndPage()
                        total_pages_printed += 1

                elif ext in (".jpg", ".jpeg", ".png"):
                    # Render single image with ImageHandler
                    img = ImageHandler.render_image(file_path=file_path, color_mode=color_mode)
                    cdc.StartPage()
                    PrintService._draw_image_fitted(cdc, img, pw, ph)
                    cdc.EndPage()
                    total_pages_printed += 1

                cdc.EndDoc()

            return {
                "success": True,
                "spooler_job_id": spooler_job_id,
                "printer_name": printer_name,
                "total_pages": total_pages_printed,
                "copies": copies,
                "orientation": orientation,
                "paper_size": paper_size.upper(),
                "color_mode": color_mode,
                "message": f"Successfully spooled {total_pages_printed} page(s) to '{printer_name}'."
            }

        except Exception as e:
            logger.error(f"Printing failed on '{printer_name}': {e}", exc_info=True)
            raise RuntimeError(f"Windows Spooler submission failed: {str(e)}")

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
    def _draw_image_fitted(cdc, img, pw: int, ph: int):
        """Scales and centers PIL Image inside printable bounds, preserving aspect ratio."""
        img_w, img_h = img.size
        scale = min(pw / img_w, ph / img_h)
        render_w = int(img_w * scale)
        render_h = int(img_h * scale)
        x_offset = int((pw - render_w) / 2)
        y_offset = int((ph - render_h) / 2)

        dib = ImageWin.Dib(img)
        dib.draw(
            cdc.GetHandleAttrib(),
            (x_offset, y_offset, x_offset + render_w, y_offset + render_h)
        )

    @staticmethod
    def process_job_async(job_id: str):
        """Asynchronous worker to render and spool job without blocking HTTP requests."""
        rec = job_manager.get_job(job_id)
        if not rec:
            logger.error(f"Job {job_id} not found for processing.")
            return

        file_path = Path(rec.file_path) if rec.file_path else None
        if not file_path or not file_path.exists():
            job_manager.update_job(job_id, JobStatus.FAILED, error_message="Source file not found on disk.")
            return

        try:
            job_manager.update_job(job_id, JobStatus.PROCESSING)
            logger.info(f"Processing job {job_id} ('{rec.document_name}') for printer '{rec.printer_name}'...")

            job_manager.update_job(job_id, JobStatus.SPOOLING)
            result = PrintService.execute_print_job(
                file_path=file_path,
                printer_name=rec.printer_name,
                document_title=rec.document_name,
                copies=rec.copies,
                orientation=rec.orientation,
                paper_size=rec.paper_size,
                color_mode=rec.color_mode,
                page_range=rec.page_range
            )

            job_manager.update_job(
                job_id=job_id,
                status=JobStatus.COMPLETED,
                total_pages=result.get("total_pages", 1),
                spooler_job_id=result.get("spooler_job_id")
            )
            logger.info(f"Job {job_id} successfully completed. Spooler Job ID: {result.get('spooler_job_id')}")

        except Exception as e:
            logger.error(f"Job {job_id} failed: {e}")
            job_manager.update_job(job_id, JobStatus.FAILED, error_message=str(e))

        finally:
            # Automatic cleanup of the uploaded temporary file after spooling
            try:
                if file_path and file_path.exists():
                    file_path.unlink(missing_ok=True)
            except Exception as clean_err:
                logger.warning(f"Failed to delete temp file {file_path}: {clean_err}")
