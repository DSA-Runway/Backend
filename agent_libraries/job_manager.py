"""Job manager for background lesson generation."""

import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, Optional
import threading


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Job:
    def __init__(self, job_id: str, job_type: str, params: dict):
        self.job_id = job_id
        self.job_type = job_type
        self.params = params
        self.status = JobStatus.PENDING
        self.progress = 0
        self.message = "Queued"
        self.result: Optional[Any] = None
        self.error: Optional[str] = None
        self.created_at = datetime.now()

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "job_type": self.job_type,
            "status": self.status.value,
            "progress": self.progress,
            "message": self.message,
            "result": self.result,
            "error": self.error,
        }


class JobManager:
    def __init__(self):
        self.jobs: Dict[str, Job] = {}
        self._lock = threading.Lock()

    def create_job(self, job_type: str, params: dict) -> Job:
        job_id = str(uuid.uuid4())
        with self._lock:
            job = Job(job_id, job_type, params)
            self.jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self.jobs.get(job_id)

    def update_job(
        self,
        job_id: str,
        status: Optional[JobStatus] = None,
        progress: Optional[int] = None,
        message: Optional[str] = None,
        result: Optional[Any] = None,
        error: Optional[str] = None,
    ):
        with self._lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            if status is not None:
                job.status = status
            if progress is not None:
                job.progress = progress
            if message is not None:
                job.message = message
            if result is not None:
                job.result = result
            if error is not None:
                job.error = error

    def start_cleanup_task(self):
        pass

    def stop_cleanup_task(self):
        pass


job_manager = JobManager()
