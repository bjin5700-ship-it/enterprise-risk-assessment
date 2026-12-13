# ERM 部署就绪（WO-02 · 2026-10-15）

| 检查项 | 状态 |
|--------|------|
| erm-assessment :8091 | active（VPS） |
| riskos3 :8030 | healthy 5.0.0-ga-final |
| insurance :8001 bridge | enabled |
| WO-02 pytest 子集 | 14 passed |
| PostgreSQL | NOT_CONNECTED |
| MinIO | NOT_CONNECTED |
| Basic Auth /erm | preserved |
| 生产 VERSION 标识 | PRODUCTION_VERSION_NOT_VERIFIED（无 git tag on VPS scp） |

**部署方式：** scp 同步至 `/opt/enterprise-risk-assessment` + `systemctl restart erm-assessment`
