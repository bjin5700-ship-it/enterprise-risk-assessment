# -*- coding: utf-8 -*-
"""ERM 封面门禁（v2.9）——与保险建议书系统同款华尔街机构封面。

- 口令：环境变量 INSURANCE_GATE_PASSWORD（暂设 123456，可随时覆盖）
- 凭据：HMAC-SHA256 到期令牌 Cookie `erm_gate`，默认 12 小时
- 密钥：ERM_GATE_SECRET > ERM_ADMIN_TOKEN > 持久化随机密钥（web_app/data/.gate_secret）
- 门禁 4 个 UI 页面（/、/data-entry、/report、/solution）；/static、/health、API 不门禁
  （API 自有 RBAC/token 守卫；nginx Basic Auth 在更外层）。
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import quote

GATE_COOKIE = "erm_gate"
GATE_TTL_SECONDS = 12 * 3600
GATE_PAGES = frozenset({"/", "/data-entry", "/report", "/solution"})
SECRET_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "web_app", "data", ".gate_secret"
)


def _gate_password() -> str:
    return os.environ.get("INSURANCE_GATE_PASSWORD", "123456")


def _secret() -> bytes:
    env = os.environ.get("ERM_GATE_SECRET", "").strip()
    if env:
        return env.encode("utf-8")
    admin = os.environ.get("ERM_ADMIN_TOKEN", "").strip()
    if admin:
        return ("gate:" + admin).encode("utf-8")
    try:
        with open(SECRET_FILE, "rb") as f:
            raw = f.read().strip()
            if len(raw) >= 32:
                return raw
    except OSError:
        pass
    raw = secrets.token_hex(32).encode("utf-8")
    try:
        os.makedirs(os.path.dirname(SECRET_FILE), exist_ok=True)
        with open(SECRET_FILE, "wb") as f:
            f.write(raw)
    except OSError:
        pass
    return raw


def _sign(expiry: int) -> str:
    return hmac.new(_secret(), f"erm-gate:{expiry}".encode("utf-8"), hashlib.sha256).hexdigest()


def make_gate_token(ttl_seconds: int = GATE_TTL_SECONDS) -> str:
    expiry = int(time.time()) + int(ttl_seconds)
    return f"{expiry}.{_sign(expiry)}"


def verify_gate_token(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    try:
        expiry_raw, sig = token.rsplit(".", 1)
        expiry = int(expiry_raw)
    except ValueError:
        return False
    if expiry < int(time.time()):
        return False
    return hmac.compare_digest(sig, _sign(expiry))


def _safe_next(raw: str, fallback: str = "/") -> str:
    nxt = (raw or "").strip()
    if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt:
        return nxt
    return fallback


def is_gated_page(path: str) -> bool:
    return (path or "") in GATE_PAGES


def check_password(password: str) -> bool:
    return hmac.compare_digest((password or "").strip(), _gate_password())
