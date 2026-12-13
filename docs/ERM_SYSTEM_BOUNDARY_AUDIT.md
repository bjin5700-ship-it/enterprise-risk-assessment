# ERM 系统边界审计（2026-10-15）

| 服务 | 端口 | 职责 | 存储 |
|------|------|------|------|
| enterprise-risk-assessment | 8091 | 数据录入、规则评估、history、转移决策包 | JSON 主存（postgres=false 生产） |
| RiskOS3 enterprise-rm-v3 | 8030 | 正式流、KRI、董事会、InsuranceAI | 独立 PG/仓库 |
| insurance-proposal | 8001 | 28 险种建议书、`/api/insurance/erm/history` 代理 | app/data |

**数据责任：** 8091 为采集与顾问级规则评估源；8030 为集团/KRI 轨；8001 只读消费 ERM history + overlay。

**权限：** Nginx basic auth + Flask RBAC；`/erm/health` 无 auth。

**未知/未验证：** 8091↔8030 自动双向同步 **NOT_VERIFIED**；MinIO **未连接**。
