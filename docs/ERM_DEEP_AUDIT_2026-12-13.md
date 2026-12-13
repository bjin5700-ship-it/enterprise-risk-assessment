# ERM 企业风险动态评估系统 · 深度审计报告（2026-12-13，v2.7）

审计范围：`/opt/enterprise-risk-assessment`（sentinel-risk.cn/erm/，Flask :8091，nginx Basic Auth 之后）
方法：四路并行审计（应用安全 / 风险数学 / Web 层 / 数据报告管线）+ 逐条人工复核修复。测试基线 45 → **54 passed**。

## P0 修复（可利用 / 结论错误）

| # | 问题 | 修复 |
|---|------|------|
| S1 | **Flask SECRET_KEY 提交进 git**（`web_app/data/.secret` 被跟踪）→ 可伪造 admin 会话 | 从 git 移除并 .gitignore（`.secret`/oauth/设备/调度等全部运行态文件）；生产部署时轮换密钥 |
| M1 | **`run_assessment` 按注册表键取 sheet**：别名工作簿（法律合规风险/技术风险/行业政策风险）被评成空 → 法律合规 5 件诉讼仍显示「1.0 低风险」；空 sheet 恒计权 37，拖低总分；同函数多 sheet 双重计权 | 按 `canonical_dim_name` 归一化遍历实际 sheet；同名维度取数据最全者**只计权一次**（risk_engine.py + assess_profile.py） |
| M2 | **相关矩阵恒为空**（`matrix.append(row)` 缺失）→ 热力图/传导分析全空 | 补 append；回归测试断言行数=维度数、对角=1 |
| W1 | **全站渲染阻塞三件套**：jsdelivr Chart.js + Google Fonts + cdnjs Font Awesome（中国区阻塞），且 Chart.js 失败时全站图表崩 | Chart.js/FA 全部 vendor 到 `static/vendor/`；去 Google Fonts 换系统字体栈；`defer` 加载 |
| D1 | `report_generator.py` **语法损坏**（`_suggest_action` 空函数体 IndentationError）→ 模块不可导入 | 补全实现（按维度分档给处置建议） |

## P1 修复（防御纵深 / 边界错误）

**安全**：OIDC 回调不再为未验证 id_token 回退建会话（原回退成 assessor）；JWT 强制 `exp/nbf` + 拒绝 >30 天超长令牌；异步评估 webhook 防 SSRF（拒私网/环回/链路本地，`ERM_WEBHOOK_ALLOW_PRIVATE=1` 可放行）；`/api/import/local` 路径遏制（拒绝对路径/盘符 + realpath 前缀校验）；`DELETE /api/history/<id>` 仅创建人或管理员（新增 `can_delete_record`，写入时落 `created_by`）；`/api/platform/capabilities` 匿名剥离租户/集团/档案信息；`/api/bridge/riskos3/status`、`/api/external-risk`、`/api/phase1/closure` 移出公开面；`/api/objects/<oid>` 补对象级鉴权；写请求 Origin 同源校验（CSRF 防线）；记录 id 改全长度 uuid hex（防枚举）；限流键改用 X-Real-IP（nginx 后不再全站共桶）。

**风险数学**：KRI 零值不再误报琥珀（0 处罚/0 泄露=正常）；3 个 KRI 字段名与表单实际表头对齐（原永远「未填报」）；`parse_scale` 严格匹配 1-5（"40-60%" 不再截断成 4）；贝叶斯解读文案区分观测值与后验；流动性情景字段语义修正（月度现金流缓冲，非资金跑道）；风险偏好边界统一（>突破口径）；数值强转 `except` 收窄。

**Web**：`escapeHtml` 补引号转义（属性上下文注入）；3 处存储型 XSS 插值转义；`/api/bridge/latest` 损坏档案 503 而非 500；latest 发布原子化；sw.js 通知轮询改 scope 相对 URL；`load_kri_thresholds` 坏文件容错；模板端点容错；仪表盘对稀疏档案渲染防崩 + 明确提示；只读角色跳转带 `?denied=` 提示；`优于约 null%` 空值兜底。

**数据报告**：reportlab `Paragraph` 全量 XML 转义（`A&B` 公司名曾致导出 500）；PDF 中文字体增加 Linux 候选 + `ERM_PDF_FONT` 覆盖（VPS 中文不再空白）；`_safe_filename` 截断 60 字符/剔除控制符/随机后缀（防 ENAMETOOLONG 与并发互踩）；`erm_store._json_save` 与 `sync_schedule` 临时文件+原子替换（并行 worker 丢更新/写撕裂）；集成日志保留清理（曾 5234 文件，>14 天删除）；异步任务看门狗（1h 超时 + 终态回收）；export/bridge 写路径补齐。

## UI 华尔街升级（v2.7）

- 设计 token 全量换血：藏青 `#0B1F3A` 主色 + 金 `#C4A35A` 眉线 + 象牙白 `#FBFAF7` 底；衬线标题（Georgia/华文中宋栈）+ 系统无衬线正文；CVD 安全图表调色板（与保险建议书系统同一体系）
- 侧栏：藏青渐变机构条 + 金色发丝线 + `CIRI · SENTINEL` 字距眉标 + 金色激活指示条
- 卡片/表格/按钮/表单/通知全链路重制：白面发丝边卡片、藏青表头、tabular-nums、藏青主按钮/金描边次按钮、金 wash 通知条
- 新增报告页 `?id=` 深链（桥接/收藏夹直达档案）；打印样式隐藏侧栏

## 已知限制（诚实边界）

1. 跨租户 IDOR 未完全闭环：登录用户仍可读全部档案（团队制部署可接受）——需后续账号-租户绑定与记录级 ACL。
2. CSRF 采用 Origin 校验而非 token 体系；极老旧浏览器无 Origin 头时依赖 SameSite=Lax。
3. OIDC 仍以 HS256+本地密钥验签，未接 IdP JWKS；生产启用 SSO 前需补 RS256/JWKS 校验。
4. `erm_control_residual` 残余风险计算因表单无「控制措施」字段而恒走 pending 分支——模块如实输出 null，属数据缺口而非错误。
5. 限流器仍为进程内存版；多 worker 部署需换共享存储。

## 部署

- commit `v2.7` → GitHub origin/main + VPS main（`git push vps main`，updateInstead）
- VPS：`systemctl restart erm-assessment`；**轮换 `web_app/data/.secret`**（已泄漏进历史提交；现有会话将失效需重登）
- 生产冒烟：127.0.0.1:8091 全路由 + 公网 Basic Auth 链路
