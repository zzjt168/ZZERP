# ERP Clone Pipeline · 数字孪生复刻流水线

> **Priority A · Customer Zero**  
> **裁决**：`DEC-0011`  
> **放弃**：截图 → AI 猜布局  
> **统一**：源码（Render HTML）→ 结构化资产 → Vue3 + Element Plus  

目标：打开原 ERP 任意页面，**约 10 分钟**产出一版 ZZERP 对应页，进入人工 Review。

---

## 流水线

```
原 ERP 页面
    │
Playwright / CDP 登录（已有 gjp_chrome_cdp + capture）
    │
抓取 Render 后 HTML + CSS + Screenshot
    │
提取 Table / Form / Icon → JSON Schema
    │
写入 page_assets/<page_id>/
    │
生成标准化 prompt.md
    │
ChatGPT：拆组件 / 命名 / 业务抽象
Cursor：生成 Vue
Codex：HTML vs Vue Diff（Clone Accuracy）
Claude：UX 是否更顺（不改 1:1 铁律前只建议）
    │
人工确认 → 进入 ZZERP
```

## 目录

```
erp-clone/
  README.md                 ← 本文件
  PAGE_INDEX.json           ← 老板看：多少页未复刻
  CLONE_ACCURACY.json       ← 完成度 / 一致性 KPI
  capture/                  ← 原始抓取暂存（可清）
  transform/                ← HTML→fields/components 脚本产出
  prompts/                  ← 全局 prompt 模板
  page_assets/<page_id>/    ← **长期资产**（不是只存 HTML）
  generated/                ← AI 生成的 Vue 草稿
  verify/                   ← Diff / 一致性报告
```

### page_assets/<page_id>/（长期保存）

| 文件 | 用途 |
|------|------|
| `page.html` | Render 后主内容 HTML（中间产物也归档） |
| `styles.css` | 提取/内联 CSS |
| `screenshot.png` | 对拍证据（辅助，不是主输入） |
| `components.json` | 组件树 |
| `fields.json` | 表单字段 schema |
| `routes.json` | 路由 |
| `metadata.json` | 菜单/标题/抓取时间 |
| `prompt.md` | 标准化生成提示（全员直接消费） |

**HTML 是中间产物；JSON + prompt 才是二次免分析资产。**

## 命令

```bash
# 1) 登录管家婆 CDP（9226）
bash scripts/gjp_chrome_cdp.sh 9226

# 2) 抓单页并打包成 page_assets（推荐）
PYTHONPATH=. python scripts/erp_clone_pipeline.py capture \
  --cdp http://127.0.0.1:9226 \
  --route '#/purchase/order/list' \
  --id purchase_order_list

# 3) 仅从已有 html-skeleton 打包资产
PYTHONPATH=. python scripts/erp_clone_pipeline.py pack --id sell_order_list

# 4) 刷新 PAGE_INDEX / Clone Accuracy 看板
PYTHONPATH=. python scripts/erp_clone_pipeline.py index
PYTHONPATH=. python scripts/erp_clone_pipeline.py accuracy
```

底层抓取仍用：`scripts/gjp_capture_page_html.py`（CDP = Playwright 同路）。

## 状态机（PAGE_INDEX）

`pending` → `captured` → `packaged` → `prompted` → `generated` → `verified` → `merged`

## AI 分工（本流水线）

| AI | 职责 |
|----|------|
| **Marvis** | ERP Clone Engineer：每日自动抓包打包 |
| **ChatGPT** | 分析 HTML → 拆组件 / 命名 / 业务抽象（不写大段 Vue） |
| **Cursor** | 生成 Vue3 + Element Plus |
| **Codex** | Diff 原 HTML vs Vue → Clone Accuracy |
| **Claude** | UX 建议（1:1 阶段不擅自改布局） |
| **Gemini** | 竞品交互研究（靠后） |

## KPI：Clone Accuracy

见 `CLONE_ACCURACY.json`。与管家婆替代率并行：一个管「像不像」，一个管「能不能不用管家婆干活」。
