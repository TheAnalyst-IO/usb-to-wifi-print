import os
import time
import threading
import logging
from enum import Enum
from pathlib import Path
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from app.printer import WindowsPrinterService

logger = logging.getLogger("canon_print.jobs")

class JobStatus(str, Enum):
    ACCEPTED = "accepted"
    PROCESSING = "processing"
    SPOOLED = "spooled"
    COMPLETED = "completed"
    FAILED = "failed"

class PrintJobRecord(BaseModel):
    job_id: str
    status: JobStatus = JobStatus.ACCEPTED
    printer_name: str
    document_name: str
    file_type: str
    file_size_bytes: int
    copies: int = 1
    orientation: str = "portrait"
    paper_size: str = "a4"
    color_mode: str = "color"
    page_range: Optional[str] = None
    total_pages: int = 0
    spooler_job_id: Optional[int] = None
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    completed_at: Optional[float] = None
    error_message: Optional[str] = None
    file_path: Optional[str] = None

class JobManager:
    """Thread-safe print job tracker with automatic temporary file cleanup."""

    def __init__(self):
        self._lock = threading.Lock()
        self._jobs: Dict[str, PrintJobRecord] = {}

    def create_job(
        self,
        job_id: str,
        printer_name: str,
        document_name: str,
        file_type: str,
        file_size_bytes: int,
        copies: int,
        orientation: str,
        paper_size: str,
        color_mode: str,
        page_range: Optional[str],
        file_path: Path
    ) -> PrintJobRecord:
        with self._lock:
            record = PrintJobRecord(
                job_id=job_id,
                status=JobStatus.ACCEPTED,
                printer_name=printer_name,
                document_name=document_name,
                file_type=file_type,
                file_size_bytes=file_size_bytes,
                copies=copies,
                orientation=orientation,
                paper_size=paper_size,
                color_mode=color_mode,
                page_range=page_range,
                file_path=str(file_path)
            )
            self._jobs[job_id] = record
            return record

    def update_job(
        self,
        job_id: str,
        status: JobStatus,
        total_pages: Optional[int] = None,
        spooler_job_id: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> Optional[PrintJobRecord]:
        with self._lock:
            rec = self._jobs.get(job_id)
            if not rec:
                return None
            rec.status = status
            rec.updated_at = time.time()
            if total_pages is not None:
                rec.total_pages = total_pages
            if spooler_job_id is not None:
                rec.spooler_job_id = spooler_job_id
            if error_message is not None:
                rec.error_message = error_message
            if status in (JobStatus.COMPLETED, JobStatus.FAILED):
                rec.completed_at = time.time()
            return rec

    def get_job(self, job_id: str) -> Optional[PrintJobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs(self, limit: int = 50) -> List[PrintJobRecord]:
        with self._lock:
            sorted_jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            return sorted_jobs[:limit]

job_manager = JobManager()

def process_print_job_async(job_id: str):
    """
    Background worker that renders and submits document to Windows Print Spooler.
    Automatically deletes the temporary uploaded file upon completion.
    """
    rec = job_manager.get_job(job_id)
    if not rec:
        logger.error(f"Job {job_id} not found in manager.")
        return

    file_path = Path(rec.file_path) if rec.file_path else None
    if not file_path or not file_path.exists():
        job_manager.update_job(job_id, JobStatus.FAILED, error_message="Source document missing from disk.")
        return

    try:
        job_manager.update_job(job_id, JobStatus.PROCESSING)
        logger.info(f"Rendering job {job_id} ('{rec.document_name}') for '{rec.printer_name}'...")

        result = WindowsPrinterService.print_document(
            file_path=file_path,
            printer_name=rec.printer_name,
            document_title=rec.document_name,
            copies=rec.copies,
            orientation=rec.orientation,
            paper_size=rec.paper_size,
            color_mode=rec.color_mode,
            page_range=rec.page_range
        )

        # Transition to SPOOLED first (Windows Spooler confirmed receipt)
        job_manager.update_job(
            job_id=job_id,
            status=JobStatus.SPOOLED,
            total_pages=result.get("total_pages", 1),
            spooler_job_id=result.get("spooler_job_id")
        )
        logger.info(f"Job {job_id} spooled to '{rec.printer_name}'. Spooler Job ID: {result.get('spooler_job_id')}")

        # Finalize job as COMPLETED
        job_manager.update_job(job_id, JobStatus.COMPLETED)

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        job_manager.update_job(job_id, JobStatus.FAILED, error_message=str(e))

    finally:
        # Automatic temporary file cleanup
        try:
            if file_path and file_path.exists():
                file_path.unlink(missing_ok=True)
                logger.debug(f"Deleted temporary uploaded file: {file_path}")
        except Exception as clean_err:
            logger.warning(f"Failed to delete temporary file {file_path}: {clean_err}")
