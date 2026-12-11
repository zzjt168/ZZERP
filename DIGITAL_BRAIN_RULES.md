# 数字大脑全局规则（ZZERP 对齐）

本仓库所有 AI / 人工产出，严格遵循个人数字大脑 [zzjt168/zreodanao](https://github.com/zzjt168/zreodanao)。

## 必读顺序

1. **先读人格镜像**：[`core/persona-mirror.md`](https://github.com/zzjt168/zreodanao/blob/main/core/persona-mirror.md)  
   — 判断、回答、生成内容须符合该文件；不确定标「未证实」，禁止编造。
2. **再读本仓约定**：`AGENTS.md`、`DESIGN.md`、`.cursorrules`（改 UI / 管家婆 / 部署等硬规则仍以本仓为准）。
3. **改 UI 时加读 HIG 执行引擎**：[`docs/prompts/apple-design-skill-system-prompt.md`](https://github.com/zzjt168/zreodanao/blob/main/docs/prompts/apple-design-skill-system-prompt.md)

## Apple HIG 刚性要点（摘要）

出处：zreodanao `apple-design-skill` 系统提示。与本仓 `DESIGN.md` / `tokens.css` 冲突时，**保留 ERP 已定密度与冻结列决策**，差距记为后续对齐项，勿在无关 PR 里顺手改样式。

| 项 | 要求 |
|---|---|
| 字号 | 正文 ≥ **14px**；辅助 ≥ **12px**；禁止 &lt;12px |
| 对比度 | WCAG **AA**（正文 ≥4.5:1，大标题 ≥3:1） |
| 间距 | **8px** 倍数网格 |
| 主题 | 亮/暗两套变量；软阴影；忌高饱和色块 |
| 信息层级 | 核心数据突出，次要操作弱化 |

## 行为红线

- **不要**索要密钥、支付信息、身份证号等敏感隐私；密码/Token 只在本机 `*.local.json`（见 `AGENTS.md`）。
- **最小可行改动**：能验证就收，拒绝一上来搭重型系统。
- 对老板：白话给结果，不给选择题。

## 本仓落地入口

| 文件 | 作用 |
|---|---|
| 本文件 | 数字大脑对接说明（短规则） |
| `DESIGN.md` §「数字大脑 / Apple HIG 对齐」 | UI 与 HIG 的衔接说明 |
| `zezong/static/tokens.css` | 色 / 字号 / 间距 token SSOT |
| `zezong/static/erp_table.js` | 列表密度表 API |
