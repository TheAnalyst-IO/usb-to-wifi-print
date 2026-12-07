import os
import json
import time
import threading
import logging
from enum import Enum
from pathlib import Path
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from app.config import DATA_DIR, UPLOADS_DIR, TEMP_FILE_RETENTION_MINUTES, MAX_JOB_HISTORY

logger = logging.getLogger("print_bridge.job_manager")
JOBS_FILE = DATA_DIR / "job_history.json"

class JobStatus(str, Enum):
    ACCEPTED = "accepted"
    PROCESSING = "processing"
    SPOOLING = "spooling"
    COMPLETED = "completed"
    FAILED = "failed"

class JobRecord(BaseModel):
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
    """Thread-safe print job lifecycle tracking and history persistence."""

    def __init__(self):
        self._lock = threading.Lock()
        self._jobs: Dict[str, JobRecord] = {}
        self._load_jobs()

    def _load_jobs(self):
        if JOBS_FILE.exists():
            try:
                with open(JOBS_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    for item in raw:
                        rec = JobRecord(**item)
                        self._jobs[rec.job_id] = rec
            except Exception as e:
                logger.error(f"Failed to load job history from file: {e}")

    def _persist_jobs(self):
        try:
            # Keep newest MAX_JOB_HISTORY jobs
            sorted_jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            to_save = [j.model_dump() for j in sorted_jobs[:MAX_JOB_HISTORY]]
            with open(JOBS_FILE, "w", encoding="utf-8") as f:
                json.dump(to_save, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist job history: {e}")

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
    ) -> JobRecord:
        with self._lock:
            rec = JobRecord(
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
            self._jobs[job_id] = rec
            self._persist_jobs()
            return rec

    def update_job(
        self,
        job_id: str,
        status: JobStatus,
        total_pages: Optional[int] = None,
        spooler_job_id: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> Optional[JobRecord]:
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

            self._persist_jobs()
            return rec

    def get_job(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def list_jobs(self, limit: int = 50) -> List[JobRecord]:
        with self._lock:
            sorted_jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            return sorted_jobs[:limit]

    def cleanup_old_files(self):
        """Purges uploaded files older than TEMP_FILE_RETENTION_MINUTES."""
        now = time.time()
        cutoff = now - (TEMP_FILE_RETENTION_MINUTES * 60)
        try:
            for item in UPLOADS_DIR.iterdir():
                if item.is_file():
                    try:
                        if item.stat().st_mtime < cutoff:
                            item.unlink(missing_ok=True)
                    except Exception:
                        pass
        except Exception as e:
            logger.error(f"Error during uploads cleanup: {e}")

job_manager = JobManager()
