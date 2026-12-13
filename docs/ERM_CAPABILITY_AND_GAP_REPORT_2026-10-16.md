# 企业风险动态评估系统 — 能力评估与差距报告

**日期：** 2026-10-16  
**代码：** `enterprise-risk-assessment` · 产线 `https://sentinel-risk.cn/erm/` (:8091)  
**测试：** 本地 `pytest tests/` → **43 passed** · VPS `scripts/erm_production_smoke.py` → **PASS**

---

## 1. 当前工作能力（As-Is）

| 域 | 能力 |
|----|------|
| 采集 | 21 工作表 Excel 模板、拖拽/包导入、本地样例表、USCC 校验、外部司法/信用证据建议、草稿自动保存 |
| 评估 | 多维度规则引擎、诚实性/数据质量门禁、async assess、历史档案、diff、KPI 时序 |
| 分析 | 情景（TCFD）、蒙特卡洛/敏感性/贝叶斯等量化 API、行业对标、KRI 面板 |
| 输出 | 顾问级 HTML 报告、解决方案与行动项、导出 Word/PDF/HTML |
| 治理 | RBAC（董事/评估人/审批人/管理员）、登录限速、演示档案隔离、Phase1 闭环 API |
| 集成 | RiskOS3 canonical 桥、保险 `erm/history` 与 transfer/risk-financing API、ERP/CSV/OAuth 调度（配置项） |
| 运维 | JSON 主存、Nginx Basic Auth + 应用会话、VPS systemd |

**定位：** MVP+ **顾问级** 企业 ERM 工作台（对标国际方法论 ISO 31000 / COSO / TCFD 叙述与部分量化），非银行/保险集团级 GRC 平台。

---

## 2. ChatGPT Architect 工单执行状态

| 工单 | 主题 | 状态 | 说明 |
|------|------|------|------|
| ERM-20261015-01 | 维度映射、Transfer API | ✅ 已闭环 | 见 `WORK_ORDER_RESULT_ERM-20261015-01.md` |
| ERM-20261015-02 | RiskOS3 桥、数据治理 | ✅ 已闭环 | 合约测试在仓 |
| ERM-20261015-03 | Phase1 评估合约 | ✅ 已闭环 | `erm_phase1_closure`、pytest |
| ERM-20261015-04 | Phase1 出口门禁 | ✅ VPS PASS | `erm_phase1_exit_gate.json` |
| ERM-20261015-05 | Phase2 风险融资 | ⚠️ **代码完成，产线待确认** | `risk-financing-input` / `risk-financing-strategies` + 合同 JSON + pytest；轮询状态仍 `execute`，需核对 VPS 是否含最新 py |
| Universal UI Batch A/B | 录入/仪表盘/报告/方案 | ✅ 已做 | CIRI 中性主题、扁平 chrome（2026-10-16） |
| 审计 P0（2026-10-15） | PG/MinIO、8091↔8030 统一 | ❌ **未解决** | 仍为 JSON 存储；双轨分裂仍在 |
| 审计 P0 | 保险转移决策包全链路 | 🟡 部分 | WO-05 API 已有；与 28 险种 RFQ 产品化、bridge 维度漂移需持续对齐 |
| 审计 P1 | 公网演示 401、DEMO 混存 | 🟡 部分 | 匿名可看演示报告+演示 history；真实档案需登录 |

**结论：** Architect **Phase1 工单链基本完成**；**Phase2 风险融资（WO-05）在仓库已落地**，需一次 VPS 同步与 API 探测闭环；**2026-10-15 审计中的基础设施 P0（PG、RiskOS3 单轨）尚未执行**。

---

## 3. 安全与质量审计（2026-10-16）

| 项 | 结果 |
|----|------|
| pytest 全量 | 37 passed |
| 用户密码 | `users.json` 无明文密码（`test_p0_security`） |
| 登录限速 | `erm_rate_limit` 有测试覆盖 |
| 开放重定向 | 服务端 `_safe_next` 已有；**已修** 登录页改用 API 返回的 `next` |
| 匿名 API | `GET /api/history` 仅演示档案（`filter_history`）；单条记录有 `can_read_record` |
| 本地 Excel 导入 | `..` 拒绝；写接口需登录+写角色 |
| 密钥 | 生产应设 `ERM_SECRET_KEY`、`ERM_ADMIN_TOKEN`；勿提交 `.secret` |
| 依赖漏洞 | 未跑全量 `pip audit`；建议 CI 增加 |

**建议后续 P0 安全：** 将 `GET /api/import/local` 限管理员；生产强制 `ERM_AUTH_MODE=on`；定期轮换 admin token。

---

## 4. 与国际顶流 GRC/ERM 的差距（1–5 分，5=顶流）

| 能力 | 本系统 | 顶流参考（ServiceNow GRC、Archer、MetricStream、Diligent） | 增强方向 |
|------|--------|--------------------------------------------------------------|----------|
| 风险登记与主数据 | 2.5 | 5 — 企业级风险库、版本、属主、KRIs 绑定 | 统一风险 ID、与 RiskOS3 单轨；PG 持久化 |
| 控制与残余风险 | 2.8 | 5 — 控制库、测试、残余自动计算 | 加强 `erm_control_residual` 产品化与 UI |
| 量化与模型治理 | 2.5 | 4.5 — 模型审批、回溯、监管文档 | 量化结果入报告门禁；模型版本与校准审计轨迹 |
| 监测与预警 | 2.3 | 5 — 实时 KRI、阈值工作流、升级 | 开长期 KRI 趋势运营；与通知/工单打通 |
| 董事会与披露 | 2.5 | 4.5 — 委员会包、监管模板 | EN 摘要已有；需披露模板与签字流 |
| 保险与风险融资 | 2.8→3.0 | 4 — 可保性、限额、自留、RFQ | 完成 WO-05 产线 + insurance 28 险种闭环 |
| 集成与身份 | 2.5 | 5 — SSO/SAML、SOAR、ITSM | Enterprise JWT 已支持；推广 SSO |
| 多实体/集团 | 2.0 | 5 — 法人 roll-up、隔离 | 集团维度与租户隔离 |
| 审计轨迹 | 2.5 | 5 — 不可篡改日志 | 评估/审批/字段级 audit log |

**综合：** 约 **2.6–2.8 / 5**（顾问交付与中小企业 ERM 够用；距顶流差 **1.2–1.5 级**，主要在数据平台、监测运营、集团治理与集成深度）。

---

## 5. 2026-10-16 平台能力前端化（已上线）

- 仪表盘顶栏 **「平台能力与集成」** + 区块 **「规则评估 · 量化 · 证据 · 桥接」**（默认展开量化/治理）。
- API：`/api/platform/capabilities`、`/api/platform/tenant`、`/api/governance/audit-log`、`/api/bridge/insurance/deep-link`。
- 侧栏 **租户** 选择 → 集团 `group_roll_up`；档案写入 `tenant_id` / `enterprise_id` / `model_version` + 治理留痕 JSONL。
- WO-05：按钮 **「WO-05 融资策略」**（需登录）调用 `risk-financing-strategies`；保险深链跳转 28 险种目录站。
- 静态缓存：`erm-platform-20261016`。

## 6. 建议增强路线图（简）

1. **Phase 2 收尾：** 登录态下点验融资策略表 + 保险深链带参；更新 `erm_architect_poll_state` → `VERDICT`。
2. **Phase 3 数据平台：** PostgreSQL 主存、评估与 KRI 时序表；可选 MinIO 证据对象存储。
3. **单轨 RiskOS3：** 采集→canonical→董事会/KRI/保险同一 `record_id` 血缘。
4. **保险产品化：** `erm_risk_bridge` 维度与 scorer 自动契约测试进 CI；残余→RFQ 一键跳转 insurance-proposal。
5. **运营监测：** KRI 阈值告警 → 复评任务闭环（已有雏形，需默认开启与 SLA 看板）。

---

*本报告由代码扫描 + pytest + 审计文档交叉生成，非对外合规认证。*
