# 风险融资策略比较引擎（Phase 2 · Task 2）

**模块：** `erm_risk_financing.py`  
**API：** `GET /api/risks/{risk_id}/risk-financing-strategies`

## 四类策略

| strategy_id | 含义 |
|-------------|------|
| risk_retention | 风险自留 |
| control_mitigation | 控制与缓释 |
| insurance_transfer | 保险转移（询价路径，非承保） |
| hybrid | 混合方案 |

## 适用性状态

`APPLICABLE` · `CONDITIONAL` · `NOT_RECOMMENDED` · `INSUFFICIENT_DATA` · `REQUIRES_REVIEW` · `NOT_MAPPED` · `OUT_OF_SCOPE`

保险转移 **不会** 仅因 ERM 评分返回 `APPLICABLE`；映射缺失时为 `NOT_MAPPED`。

## 排序

`ranking.ranking_status`：

- `INSUFFICIENT_DATA` — 缺可信 `gross_loss_estimate`
- `REQUIRES_REVIEW` — 有损失线索但自留意愿等未核验
- `provisional_suggestion` — 仅供讨论的顺序，**非统计最优**

## 依赖

- Task 1 输入包 `build_risk_financing_input`
- 只读 `build_transfer_assessment`（险种候选提示，非承保确认）

## 产物

`artifacts/erm_risk_financing_strategy_tests.json` ← `scripts/erm_risk_financing_strategy_report.py`
