#!/usr/bin/env python3
# -*- coding: utf-8
"""
Phase 4 产线激活（在 VPS /opt/enterprise-risk-assessment 执行）：
1) PostgreSQL erm 库 + ERM_DATABASE_URL
2) JSON 历史迁移（若 PG 为空）
3) 保险 / OIDC / 公网基址环境变量
4) 输出验收 JSON（不打印密钥）
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path("/opt/enterprise-risk-assessment")
ENV = ROOT / "web_app" / ".env"
INS_ENV_CANDIDATES = (
    Path("/opt/insurance-proposal/.env"),
    Path("/opt/insurance-proposal/web_app/.env"),
)


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, text=True, capture_output=True, check=False)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout or "cmd failed")[:500])
    return p.stdout.strip()


def upsert(text: str, key: str, val: str) -> str:
    line = f"{key}={val}"
    if re.search(rf"^{re.escape(key)}=", text, re.M):
        return re.sub(rf"^{re.escape(key)}=.*$", line, text, count=1, flags=re.M)
    if text and not text.endswith("\n"):
        text += "\n"
    return text + line + "\n"


def get_val(text: str, key: str) -> str:
    m = re.search(rf"^{re.escape(key)}=(.*)$", text, re.M)
    return (m.group(1).strip().strip('"').strip("'") if m else "")


def provision_postgres(text: str) -> str:
    url = get_val(text, "ERM_DATABASE_URL") or get_val(text, "DATABASE_URL")
    if url:
        print("postgres: already_configured")
        return text
    pwd = secrets.token_urlsafe(24)
    run([
        "sudo", "-u", "postgres", "psql", "-v", "ON_ERROR_STOP=1", "-c",
        f"DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='erm') THEN "
        f"CREATE ROLE erm LOGIN PASSWORD '{pwd}'; END IF; END $$;",
    ])
    run([
        "sudo", "-u", "postgres", "psql", "-v", "ON_ERROR_STOP=1", "-c",
        f"ALTER ROLE erm WITH PASSWORD '{pwd}';",
    ])
    exists = run(["sudo", "-u", "postgres", "psql", "-tAc", "SELECT 1 FROM pg_database WHERE datname='erm'"])
    if exists.strip() != "1":
        run(["sudo", "-u", "postgres", "psql", "-c", "CREATE DATABASE erm OWNER erm;"])
    url = f"postgresql://erm:{pwd}@127.0.0.1:5432/erm"
    text = upsert(text, "ERM_DATABASE_URL", url)
    text = upsert(text, "DATABASE_URL", url)
    print("postgres: provisioned")
    return text


def wire_public_and_insurance(text: str) -> str:
    text = upsert(text, "ERM_PUBLIC_BASE_URL", "https://sentinel-risk.cn/erm")
    text = upsert(text, "ERM_INSURANCE_PUBLIC_URL", "https://sentinel-risk.cn/insurance")
    text = upsert(text, "ERM_AUTH_MODE", "on")
    if not get_val(text, "ERM_JWT_SECRET"):
        jwt = get_val(text, "ERM_ADMIN_TOKEN")[:48] if get_val(text, "ERM_ADMIN_TOKEN") else secrets.token_urlsafe(32)
        text = upsert(text, "ERM_JWT_SECRET", jwt)
        print("jwt: derived_for_bearer_sso")
    return text


def _insurance_env_path() -> Path | None:
    for p in INS_ENV_CANDIDATES:
        if p.is_file() or p.parent.is_dir():
            return p
    return None


def load_erm_env() -> None:
    if not ENV.is_file():
        return
    try:
        from dotenv import load_dotenv
        load_dotenv(ENV, override=True)
    except ImportError:
        text = ENV.read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip().strip('"').strip("'")


def wire_insurance_proposal(erm_admin_token: str) -> None:
    ins_path = _insurance_env_path()
    if not ins_path:
        print("insurance: skip_no_env")
        return
    itext = ins_path.read_text(encoding="utf-8") if ins_path.is_file() else ""
    itext = upsert(itext, "ERM_API_URL", "http://127.0.0.1:8091")
    itext = upsert(itext, "ERM_INTEGRATION_ENABLED", "true")
    if erm_admin_token:
        itext = upsert(itext, "ERM_ADMIN_TOKEN", erm_admin_token)
    ins_path.write_text(itext, encoding="utf-8")
    os.chmod(ins_path, 0o600)
    print(f"insurance: erm bridge env updated ({ins_path})")


def oidc_placeholder(text: str) -> str:
    """若未配置 OIDC，写入注释指引（不启用假 IdP）。"""
    if get_val(text, "ERM_OIDC_ISSUER"):
        print("oidc: already_configured")
        return text
    note = (
        "\n# Phase4: 配置企业 IdP 后取消注释并填写\n"
        "# ERM_OIDC_ISSUER=https://your-idp.example.com/realms/ciri\n"
        "# ERM_OIDC_CLIENT_ID=erm-sentinel\n"
        "# ERM_OIDC_CLIENT_SECRET=...\n"
    )
    if "# Phase4: 配置企业 IdP" not in text:
        text += note
        print("oidc: template_comment_added")
    return text


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    text = ENV.read_text(encoding="utf-8") if ENV.is_file() else ""
    text = provision_postgres(text)
    text = wire_public_and_insurance(text)
    text = oidc_placeholder(text)
    ENV.write_text(text, encoding="utf-8")
    os.chmod(ENV, 0o600)
    load_erm_env()

    wire_insurance_proposal(get_val(text, "ERM_ADMIN_TOKEN"))

    from erm_store import init_store, storage_status

    store_info = init_store()
    status = storage_status()
    report = {
        "phase": "4_activate",
        "store_init": store_info,
        "storage": {k: status.get(k) for k in ("history_backend", "postgres", "postgres_configured", "assessment_count", "error")},
        "insurance_deep_link_sample": "https://sentinel-risk.cn/insurance?erm_record_id=demo",
    }
    print(json.dumps(report, ensure_ascii=False))
    return 0 if status.get("postgres") else 1


def _reexec_in_venv_if_needed() -> None:
    vpy = ROOT / ".venv" / "bin" / "python"
    if vpy.is_file() and Path(sys.executable).resolve() != vpy.resolve():
        os.execv(str(vpy), [str(vpy), *sys.argv])


if __name__ == "__main__":
    try:
        _reexec_in_venv_if_needed()
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[:300]}))
        raise SystemExit(1)
