# ERM 世界级对齐 · 路线图与交付记录（2026-12-13，v2.8）

## 差距评估结论（对标 Big4 / Marsh·Aon / 全球银行 ERM）

| 维度 | v2.7 前 | v2.8 后 | 顶级参照 | 剩余差距 |
|---|---|---|---|---|
| 方法论框架 | 4.0 | 4.0 | ISO 31000 + 独立验证 | 小 |
| **量化分析** | 2.0 | **3.2** | FAIR/OpenFAIR 金额级 | 中（先验→实测频率） |
| **数据与证据** | 1.5 | **2.5** | 实时商业数据 API | 大（需采购源） |
| 动态监测 | 3.5 | **4.0** | ERP/BI 实时对接 | 小 |
| **模型治理** | 2.0 | **3.2** | SR 11-7 独立验证 | 中（外部鉴证） |
| **多实体/集团** | 1.5 | **3.0** | 监管口径并表 | 中 |
| 解决方案交付 | 4.0 | 4.2 | 量化 ROI 处置 | 小 |
| 国际化 | 2.0 | **3.0** | 全文多语言 | 中 |
| 平台工程 | 2.5 | 2.5 | HA/SSO | 中 |

**总评**：单企业评估场景已达国际一线工具水准；对齐「顶级」的剩余主线是 B/C 阶段的数据源采购、外部模型鉴证与监管口径合并。

## v2.8 已交付（本次）

| 项 | 模块 | 说明 |
|---|---|---|
| **A1 财报自动接入** | `data_financials.py` + `/api/financials/import` + 数据录入页导入卡 | 粘贴年报文本/表格行 → 科目别名归一（元/万/亿折算）→ 派生比率（资产负债率/流动/速动/净利率/毛利率/ROE/ROA/应收周转/短借占比/利息保障）→ **只预填空白字段**，附证据与置信度 |
| **A2 FAIR-lite 损失量化** | `risk_fair.py` + `/api/analysis/loss-quantification[/id]` + 仪表盘面板 | 频率（泊松 λ=先验×评分带）×强度（三角分布锚点×规模因子）→ **年化损失 ALE P50/P90（万元）**、Top 贡献排序；置信度 <40% 诚实门禁封堵；假设全明示 |
| **A3 租户绑定 ACL** | `erm_auth.user_allowed_tenants` + `set_tenant_session(user)` + `filter_history` | users.json `"tenants":[...]` 绑定；越权切换回退授权租户；非 admin 档案列表按租户过滤（演示档案保留） |
| **A4 模型验证包** | `model_validation.py` + `/api/model/validation`（admin） | 权重表溯源（20+ 维度）、敏感性分析（权重 ±20% → 综合分变动排序）、映射覆盖校验、6 条已知局限；artifact 留痕 |
| **A5 EN 董事会报告** | `report_english.py` + `/api/analysis/en-board-report/<id>` | 结构化英文行文（数字+固定标签，非机翻），四节：Scorecard / Loss Quantification / KRI / Methodology；打印就绪；dimensions 兼容 dict/list 两种存储 |
| **B7 集团风险传导** | `erm_group_graph.py` + `/api/group/graph` GET/PUT | 实体依赖图（equity/supply/guarantee 通道因子 0.25/0.35/0.30）多轮传导收敛 → 集团综合分 + Top 传导路径；配置 `config/group_entities_v1.json` |
| **B8 KRI 直推** | `erm_kri_intake.py` + `/api/integrations/kri/push`（机器令牌） | ERP/BI 推送实测值 → 阈值评估（config 覆盖 > 目标档近似）→ 告警返回 + 时序库落盘 |
| **B10 场景库** | `scenario_library.py` + `/api/scenarios[/apply]` + 仪表盘叠加面板 | **31 个行业压力场景**（地缘断供/勒索/利率/坏账/安全/环保/监管/汇率/巨灾/制裁/舞弊…），三档强度 ×0.5/1.0/1.5，维度上浮 clip 1–4 + KRI 冲击表 + 应对要点 |

测试：54 → **66 passed**（`tests/test_v28_worldclass.py` 12 项）。

## 剩余深化（按优先级）

1. **数据源采购落地**（B6）：配置 `TIANYANCHA_TOKEN` 即激活司法/失信证据；追加气象 natcat、招聘信号
2. **外部模型鉴证**（C13）：把 `/api/model/validation` 输出交第三方复核——「评级机构级」信任门票
3. **监管口径合并**：集团图 → 央企 ERM 考核 / 银行业操作风险报文模板
4. **实测频率回填**：企业接入事故/理赔历史后替换 FAIR-lite 先验 λ（接口已预留 assumptions 更新点）
5. **CSRD/TCFD 披露包**：气候模块 → 欧盟披露级输出
6. **平台工程**：PG 切换、SSO(JWKS)、共享限流
