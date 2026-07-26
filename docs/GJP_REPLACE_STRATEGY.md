# 取代管家婆 · 双轨策略（2026-07-25）

> 一边**偷师**管家婆网页接口，一边做成**我们自己的、带 API 的 ERP**。终局：彻底取代。

## 双轨

| 轨 | 做什么 | 现状 |
|----|--------|------|
| **偷师** | 登录网页 → 抓 `v9754api.graspishop.com` 列表/详情 → 灌泽众库 | 已摸透四单 + 商品；公式 SSOT 已立；本机可 `--from-pull` / `--live` |
| **自建** | 泽众 `OPEN_API.md`：开单/过账/转单/商品/库存，给人效/盖章等调用 | 读写 API 已通；壳对齐手机+电脑 |

## 本机命令

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan
source .venv/bin/activate
# 经营历程 billid 回填（只需偶尔跑）
PYTHONPATH=. python -m zezong.gjp_backfill_billids
# 吸收浏览器已落盘的包（无密钥）
PYTHONPATH=. python -m zezong.gjp_web_client --from-pull
# 微信登录 CDP 后：按空明细主通道灌（销售单缺口优先）
bash scripts/gjp_chrome_cdp.sh   # 扫码
PYTHONPATH=. python -m zezong.gjp_web_client --pending --kinds outbound --limit 500
# 探针退货 API 后灌退货/收付款
PYTHONPATH=. python -m zezong.gjp_web_client --discover-returns
PYTHONPATH=. python -m zezong.gjp_web_client --pending --kinds sales_return,purchase_return,receipt,payment --limit 200
```

覆盖率：`GET /api/erp/gjp/coverage`  
API：`POST /api/erp/gjp/live_sync`（`mode=pending`）· `POST /api/erp/gjp/session`

## 证据与公式

- `zezong/gjp_api_sync.md` — 接口表
- `docs/gjp-learning/FORMULA_SSOT.md` — 折扣/毛利/四卡
- `docs/gjp-learning/PARITY_ROADMAP.md` — 阶段一复制 / 阶段二一键增量
- `docs/OPEN_API.md` — 给其它应用的稳定契约

## 进度快照（2026-07-25 晚）

| 单别 | 明细覆盖 | 说明 |
|------|----------|------|
| 进货订单/进货单/销售订单 | 100% | 已齐 |
| 销售单 | ~75% | 约 3532 空明细，billid 已齐，登录后 `--pending` 可灌 |
| 退货/收付款 | 表头齐、明细 0% | billid 已齐，路径待登录探针 |

## 下一步（继续啃）

1. Chrome CDP 微信登录一次 → `--pending` 拉满销售单空明细  
2. `--discover-returns` 钉死退货/收付款详情路径并灌库  
3. 开放 API 加「按日期增量」+ 顶栏一键吸收新数据