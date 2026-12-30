"""Background export jobs.

A long export (many tours) used to run inside one HTTP request. Reverse proxies cut such requests
after 60-100 seconds (504/524) and the browser then got an HTML error page instead of JSON.
Exports now run in a background thread; the browser polls the job status.

Jobs live in memory of this single process (the app runs one gevent WSGI server). A restart loses
running jobs – the status endpoint then reports "unknown" and the UI asks to start again.
"""
import logging
import os
import secrets
import tempfile
import threading
import time
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

JOB_TTL_SECONDS = int(os.environ.get('JOB_TTL_SECONDS', '1800'))      # finished jobs/results are kept 30 min
MAX_RUNNING_JOBS = int(os.environ.get('MAX_RUNNING_JOBS', '4'))       # protects Komoot and the server

_jobs: Dict[str, Dict[str, Any]] = {}
_lock = threading.Lock()


class TooManyJobs(Exception):
    pass


def _cleanup() -> None:
    now = time.time()
    with _lock:
        for job_id in [j for j, v in _jobs.items()
                       if v['state'] != 'running' and now - v.get('finished', now) > JOB_TTL_SECONDS]:
            _remove_result(_jobs.pop(job_id))


def _remove_result(job: Dict[str, Any]) -> None:
    path = job.get('result_path')
    if path:
        try:
            os.unlink(path)
        except OSError:
            pass


def start(func: Callable[..., Any], config: Dict[str, Any], lang: str, request_id: str = '') -> str:
    """Start func(config, lang=..., progress=...) in a thread and return the job id."""
    _cleanup()
    with _lock:
        if sum(1 for v in _jobs.values() if v['state'] == 'running') >= MAX_RUNNING_JOBS:
            raise TooManyJobs()
        job_id = secrets.token_urlsafe(18)
        _jobs[job_id] = {'state': 'running', 'stage': 'login', 'done': 0, 'message': '',
                         'created': time.time(), 'download': config.get('storage_type') == 'download',
                         'export_name': (config.get('export_name') or '').strip() or 'komoot-export'}

    def progress(stage: str, done: int = 0) -> None:
        with _lock:
            job = _jobs.get(job_id)
            if job:
                job['stage'], job['done'] = stage, done

    def run() -> None:
        try:
            result = func(config, lang=lang, progress=progress)
            update: Dict[str, Any] = {'state': 'done', 'stage': 'done'}
            if isinstance(result, bytes):
                fd, path = tempfile.mkstemp(prefix='komoot-export-', suffix='.zip')
                with os.fdopen(fd, 'wb') as f:
                    f.write(result)
                update.update(result_path=path, size=len(result))
            else:
                update['message'] = result
            logger.info("[%s] Background export %s finished", request_id, job_id[:6])
        except Exception as e:  # noqa: BLE001 – every error is reported to the user
            logger.warning("[%s] Background export %s failed: %s", request_id, job_id[:6], e)
            update = {'state': 'error', 'message': str(e)}
        update['finished'] = time.time()
        with _lock:
            if job_id in _jobs:
                _jobs[job_id].update(update)

    # Real OS thread: the export uses blocking requests/boto3 calls and must not block the gevent loop.
    threading.Thread(target=run, name=f'export-{job_id[:6]}', daemon=True).start()
    return job_id


def status(job_id: str) -> Optional[Dict[str, Any]]:
    _cleanup()
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return None
        out = {k: job[k] for k in ('state', 'stage', 'done', 'message', 'download')}
        out['elapsed'] = int(time.time() - job['created'])
        return out


def take_result(job_id: str) -> Optional[Dict[str, Any]]:
    """Return {'path','export_name'} for a finished download job; the file is deleted after sending."""
    with _lock:
        job = _jobs.get(job_id)
        if not job or job['state'] != 'done' or not job.get('result_path'):
            return None
        return {'path': job['result_path'], 'export_name': job['export_name']}


def forget(job_id: str) -> None:
    with _lock:
        job = _jobs.pop(job_id, None)
    if job:
        _remove_result(job)
