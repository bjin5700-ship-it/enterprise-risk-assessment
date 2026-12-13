"""Background ERM assessments — avoids HTTP timeouts on large Excel runs."""

from __future__ import annotations

def _webhook_allowed(url: str) -> bool:
    """v2.7 审计：防 SSRF——仅 http(s)，拒绝私网/环回/链路本地地址（可经 ERM_WEBHOOK_ALLOW_PRIVATE 放行）。"""
    import ipaddress
    import os as _os
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url or "")
    except Exception:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    if _os.environ.get("ERM_WEBHOOK_ALLOW_PRIVATE", "").strip() == "1":
        return True
    try:
        infos = socket.getaddrinfo(parts.hostname, None)
    except Exception:
        return False
    for info in infos:
        ip = info[4][0]
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved:
            return False
    return True


import json
import socket
import threading
import time
import uuid
from typing import Any, Callable
from urllib import request as urlrequest

_JOBS: dict[str, dict[str, Any]] = {}
_LOCK = threading.Lock()
_JOB_TTL_SECONDS = 3600  # v2.7 审计：完成任务回收 + 卡死超时（此前 _JOBS 永驻且 running 无超时）


def _reap_stale_jobs() -> None:
    """超时 running 任务标记失败；终态任务超过 TTL 回收出内存。"""
    now = time.time()
    stale = []
    with _LOCK:
        for jid, job in _JOBS.items():
            created = float(job.get("created_at") or 0)
            if job.get("status") == "running" and now - created > _JOB_TTL_SECONDS:
                job["status"] = "failed"
                job["error"] = "任务超时（看门狗强制终止标记）"
            if job.get("status") in ("done", "failed") and now - created > _JOB_TTL_SECONDS:
                stale.append(jid)
        for jid in stale:
            _JOBS.pop(jid, None)


def _now() -> float:
    return time.time()


def create_job() -> str:
    _reap_stale_jobs()
    job_id = uuid.uuid4().hex
    with _LOCK:
        _JOBS[job_id] = {
            "id": job_id,
            "status": "queued",
            "created_at": _now(),
            "updated_at": _now(),
            "result": None,
            "error": None,
        }
    return job_id


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        row = _JOBS.get(job_id)
        return dict(row) if row else None


def _set_job(job_id: str, **updates: Any) -> None:
    with _LOCK:
        row = _JOBS.get(job_id)
        if not row:
            return
        row.update(updates)
        row["updated_at"] = _now()


def _post_webhook(url: str, payload: dict[str, Any]) -> None:
    url = (url or "").strip()
    if not url:
        return
    if not _webhook_allowed(url):
        raise ValueError(f"webhook 地址被安全策略拒绝: {url[:80]}")
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urlrequest.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    urlrequest.urlopen(req, timeout=15)


def run_job_async(
    job_id: str,
    runner: Callable[[], dict[str, Any]],
    *,
    webhook_url: str = "",
) -> None:
    def _work() -> None:
        _set_job(job_id, status="running")
        try:
            result = runner()
            _set_job(job_id, status="completed", result=result, error=None)
            hook_payload = {"job_id": job_id, "status": "completed", "result": result}
        except Exception as exc:  # noqa: BLE001
            _set_job(job_id, status="failed", error=str(exc)[:500])
            hook_payload = {"job_id": job_id, "status": "failed", "error": str(exc)[:500]}
        try:
            _post_webhook(webhook_url, hook_payload)
        except Exception:
            pass

    threading.Thread(target=_work, daemon=True).start()
