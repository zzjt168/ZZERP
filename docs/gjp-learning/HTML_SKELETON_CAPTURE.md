# 抓管家婆页面图纸（SingleFile 同级）

## 为什么不用 wget / 普通插件

管家婆是**登录墙 + Vue SPA**。没登录态时，wget/httrack/裸爬只有登录页。  
我们用 **已登录 Chrome CDP**（和 Puppeteer/Playwright 一条路）。

## 一键流程

```bash
# 1) 开专用浏览器（端口 9226，不碰泽众 :9222）——或直接用已登录的 :9222
bash scripts/gjp_chrome_cdp.sh 9226
# → 窗口里微信登录，进到工作台

# 2) 先抓核心页（含工作台 + 优先清单；带内联 CSS）
# 若 /json/list 看不到页签，脚本会自动走 Target.getTargets + attach（9222 常见）
python3 scripts/gjp_capture_page_html.py \
  --cdp http://127.0.0.1:9222 \
  --batch-priority --mode singlefile

# 3) 再批量（骨架轻量，可加 --limit）
python3 scripts/gjp_capture_page_html.py \
  --cdp http://127.0.0.1:9222 \
  --batch-all --limit 40 --mode skeleton
```

## 产出

` /Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/html-skeletons/ `

| 文件 | 用途 |
|------|------|
| `*.html` | 主内容 outerHTML（喂 AI） |
| `*.full.html` | 整页 + 内联 CSS（对布局） |
| `*.meta.json` | URL、class、控件 computed style |

已抓齐（2026-07-28）：`workSpace`、概况、商品、收付款、进销货单/订单、业务员业绩、销售分析 等 11 页 SingleFile。

## 合法性

仅抓本公司已租用的管家婆租户页面，用于停租迁移 1:1 复刻，不对外传播。

## 还原口径

**HTML/CSS 是图纸，md 是字典。** 改工作台先对 `workSpace.full.html`，再动 `gjp_web.html` / `gjp_web.css`。
