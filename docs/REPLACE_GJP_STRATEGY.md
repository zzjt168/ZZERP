# 管家婆 → 泽众自建 ERP · 终局策略（老板口径 2026-07-25）

> **策略不变：一边偷师管家婆接口，一边做成我们自己的、带 API 的 ERP——最终彻底取代。**  
> **2026-07-25 补：** 管家婆学明白之后，再借鉴 VPS 上 **Odoo**（已有正式 API）的优点，把泽众做成：**通用性强 · 有 API · 易用**。  
> **2026-07-25 夜补：** 对标 iShop = **移动优先、极简开单**；**演进不重写**。见 `docs/ISHOP_SAAS_STRATEGY.md`。

旧文「不换 ERP / 不做抓包」作废，以本文件 + `docs/gjp-learning/PARITY_ROADMAP.md` + `docs/ODOO_BORROW.md` 为准。

## 三轨（顺序不能乱）

| 阶段 | 做什么 | 学谁 | 目标 |
|------|--------|------|------|
| **① 对得上** | 抄管家婆：单据、库存、对账、员工会用的日常 | 管家婆网页 API | 能替班开单，再谈停租 |
| **② 接得住** | 开放 API，给人效/网站/AI 取数写数 | 已有 `docs/OPEN_API.md` | 其它系统不绑管家婆 |
| **③ 做得开** | 借鉴 Odoo：模块清晰、JSON-RPC/REST、多公司、权限、可扩展 | VPS Odoo 17（`:8069`） | **通用 · 有 API · 易用** |

过渡期：管家婆 + 泽众双开；Odoo 先当「教员」不急着替日常开单。  
终局：员工只开泽众智管；其它系统只调泽众 API。

## 两轨并行（①② 当前正在干）

| 轨 | 做什么 | 产物 |
|----|--------|------|
| **A 偷师** | 登录网页版抓 XHR：列表 reportname、详情 path、公式、状态机 | `docs/gjp-learning/*` · `zezong/gjp_bill_sync.py` |
| **B 自建** | 泽众进销存库 + **正式开放 API** | `zezong_erp.db` · `docs/OPEN_API.md` · `:8765` |

## 已啃下（2026-07-25 晚）

- 四单详情：进货/销售 订单+正式单（`Bill.*PC` + `/apc/bill/*/detail`）
- **退货 API 钉死**：销售退货 `Bill.SaleReturnPC` + `/apc/bill/salereturn/detail`；进货退货 `Bill.BuyReturnPC` + `/apc/bill/buyreturn/detail`（见 `return_api_live.json`）
- 网页会话本机落盘：`gjp_web_session.local.json`（gitignore）→ `--live` / `--pending` 可直灌
- 明细覆盖（本轮灌完）：进货/销售订单·正式单·退货·收付款 **全部 100%**（`GET /api/erp/gjp/coverage`）
- 开放 API：`coverage` / `pending_details` / `live_sync(mode=pending|live|pull)` 已通
- 对账 / 分析 / 订单执行表已接真数据；开单过账分抬到约 65（停租仍 0）

## 下一啃

1. ~~「吸收管家婆」一键稳定~~ **已做**（`gjp_one_click` + 顶栏/手机/电脑同通道）
2. ~~定时增量~~ **已做**（每小时 `zezong.gjp_auto_sync` / crontab）
3. ~~费用单 / 其它出入库~~ **已齐 100%**（列表 `OtherIn/OutBillPC`；费用详情可用）
4. **停租前硬骨头（2026-07-26）**：~~出库移动加权成本~~ **已做** → 期初开账 → 双轨日对账  
   详见 `docs/CUTOVER_PHASES.md` · 验收标准 `docs/OPENING_AND_COST_ACCEPTANCE.md` · 测试 `tests/test_moving_avg_cost.py`
5. 仓存调拨等更边角；开放平台 app_key 若有则再加官方通道
6. **① 稳了之后再开 ③**：对照 VPS Odoo，摘「权限/多公司/标准业务对象/API 契约」进泽众（见 `docs/ODOO_BORROW.md`）

## 给老板的一句话

**库齐了只是半成品：能对账、能给别的系统取数；还不能说「泽众已经等于管家婆」。**  
菜单大约三成可用；手机已能开进销主单并过账；停租要等开单稳定用一周。详见 `docs/CAPABILITY_TRUTH.md`。  
**Odoo 记得住：先抄明白管家婆，再偷 Odoo 的「通用 + API + 好用」，做成自己的。**
