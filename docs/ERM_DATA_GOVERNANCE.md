# ERM 数据治理（DEMO / 生产）

- **后端标识：** `record_class` = `demo` | `production`（`add_history_record` 写入）
- **判定规则：** `erm_auth.is_demo_record`（DEMO- 前缀、演示 note、demo- id）
- **匿名访问：** `filter_history` 仅返回 demo；`can_read_record` 限制 transfer/canonical API
- **Insurance bridge：** `erm_risk_bridge.list_erm_history` 过滤 DEMO
- **JSON 主存风险：** 生产 `postgres=false` 时无事务级并发；备份见 `erm_store._json_save` 原子写
- **NOT_CONNECTED：** PostgreSQL、MinIO（engines 实测）
