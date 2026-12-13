# -*- coding: utf-8
"""企业 SSO — OIDC 授权码流（配置 ERM_OIDC_* 后启用）。"""
from __future__ import annotations

import os
import secrets
import urllib.parse
import urllib.request
import json
from typing import Any, Dict, Optional, Tuple

from flask import session


def oidc_enabled() -> bool:
    return bool((os.environ.get("ERM_OIDC_ISSUER") or "").strip() and (os.environ.get("ERM_OIDC_CLIENT_ID") or "").strip())


def _redirect_uri() -> str:
    base = (os.environ.get("ERM_PUBLIC_BASE_URL") or "http://127.0.0.1:8091").rstrip("/")
    return f"{base}/api/auth/oidc/callback"


def authorization_url(state: str) -> str:
    issuer = (os.environ.get("ERM_OIDC_ISSUER") or "").rstrip("/")
    params = {
        "client_id": os.environ.get("ERM_OIDC_CLIENT_ID", ""),
        "response_type": "code",
        "scope": os.environ.get("ERM_OIDC_SCOPE") or "openid profile email",
        "redirect_uri": _redirect_uri(),
        "state": state,
    }
    return f"{issuer}/authorize?{urllib.parse.urlencode(params)}"


def exchange_code(code: str) -> Tuple[bool, Dict[str, Any]]:
    issuer = (os.environ.get("ERM_OIDC_ISSUER") or "").rstrip("/")
    token_url = f"{issuer}/token"
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": _redirect_uri(),
        "client_id": os.environ.get("ERM_OIDC_CLIENT_ID", ""),
        "client_secret": os.environ.get("ERM_OIDC_CLIENT_SECRET", ""),
    }).encode("utf-8")
    req = urllib.request.Request(token_url, data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return True, body
    except Exception as exc:
        return False, {"error": str(exc)[:300]}


def start_oidc_login() -> str:
    state = secrets.token_urlsafe(16)
    session["oidc_state"] = state
    return authorization_url(state)
