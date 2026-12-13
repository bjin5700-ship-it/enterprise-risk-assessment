# ERM 回滚指南

1. 保留 `/opt/enterprise-risk-assessment` 备份 tarball（部署前 `tar czf erm-backup-YYYYMMDD.tgz .`）
2. 回滚：`systemctl stop erm-assessment` → 解压备份 → `systemctl start erm-assessment`
3. 验证：`curl http://127.0.0.1:8091/health`
4. Insurance bridge 独立仓库：`git revert` 对应 `erm_risk_bridge` 提交
