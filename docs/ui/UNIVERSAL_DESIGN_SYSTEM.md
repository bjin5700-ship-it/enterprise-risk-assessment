# Universal Design System — ERM 接入版

本文件为 **enterprise-risk-assessment** 对「全系统 UI 卓越工程」的落地映射；其他项目复用 **令牌命名** 与 **验收清单**，布局按业务调整。

## 设计令牌（`static/css/erm-design-tokens.css`）

### Color

- 背景 `--erm-bg`、表面 `--erm-card`、边框 `--erm-border`
- 正文 `--erm-text` / 强调 `--erm-text-bright` / 辅助 `--erm-text-muted`
- 品牌强调 `--erm-accent`（仅 CTA、激活态、关键边框）
- 语义 `--erm-success` / `--erm-warn` / `--erm-danger` / `--erm-info`

### Typography

```text
font-family: Inter, "Noto Sans SC", "PingFang SC", "Microsoft YaHei", system-ui, sans-serif;
```

| 用途 | Token / 类 |
|------|------------|
| 页面标题 | `.page-title` 30px / 600 |
| 区块标题 | `.ui-section-title` 17px / 600 |
| 正文 | 14px / line-height 1.6 |
| 辅助 | 12–13px / muted |

### Spacing（4px 基准）

`--space-1` (4px) … `--space-8` (32px)

### Radius / Shadow

`--erm-radius` 8px · `--erm-radius-lg` 12px · `--erm-shadow` 轻阴影（无大面积渐变）

### Motion

`--erm-ease` 150ms — 仅 hover/focus，禁止装饰动画

## 组件映射（复用现有类）

| 规范组件 | ERM 类名 |
|----------|----------|
| Button | `.btn` `.btn-primary` `.btn-outline` `.btn-sm` |
| Card | `.card` |
| Notice | `.notice` `.notice-info` `.notice-success` |
| Table | `.dim-table` `.jobs-table` |
| Form | `.form-grid` `.form-group` |
| Empty | `.empty-state` |
| Tabs | `.sheet-tabs` `.sheet-tab` |

## 页面类型策略

| 类型 | ERM 页面 | 布局原则 |
|------|----------|----------|
| 控制台仪表盘 | `/` | KPI + 可折叠 section |
| 高密度表单 | `/data-entry` | 进度置顶、集成区可折叠、表单全宽 |
| 报告 | `/report` | 打印友好、封面克制 |
| 登录 | `/login` | 居中卡片、隐藏侧栏干扰（`.layout-auth`） |

## 其他系统接入

1. 复制 `erm-design-tokens.css` 为 `*-design-tokens.css`，替换 accent
2. 实现 `docs/ui/UI_QUALITY_CHECKLIST.md` 自检
3. **不要**强行统一侧栏宽度与营销站 Hero
