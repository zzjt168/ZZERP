# 泽众 vs 管家婆 · 能力真相（持续啃停租）

> 「库齐了」≠「能干管家婆所有事」。停租尺子：`docs/REPLACE_READY_GATE.md`。

## 一句话给老板

| 问题 | 答案 |
|------|------|
| 现在能停租吗？ | **还不能正式停。** `replace_ready=50`（**2026-07-27 复验：冒烟 43/43 全绿**）；代理人 7/7 已绿；**真人试用周 07-28 启动**（李荣/林凤娟/裴衣非）→ 无翻车后再 **100**。 |
| 这轮在干什么？ | **管家婆 1:1 复刻总攻**：crawl4ai+Mano 已通；报表真路由/表头已挖；泽众销售分析·日报列对齐中。作战计划 `docs/GJP_1TO1_BATTLE_PLAN.md`。 |
| 一共有多少功能？ | 侧栏飞出叶子 **150**（已接通 150）；以 `python -m zezong.sim_pollution catalog` → `docs/FEATURE_CATALOG.md` 为准。总手册 SSOT：`docs/泽众ERP技术手册系统逆向重构.md`。 |

## 模拟污染（可清）

标记：`[ZEZONG_SIM]` · 往来/货号前缀 `SIM-`

```bash
# 先看真实功能清单（不是上万）
PYTHONPATH=. python -m zezong.sim_pollution catalog

# 细枝末节深测（建单位/仓/设置/单据/报表…默认测完硬删）
PYTHONPATH=. python -m zezong.sim_pollution deep

# 主路径沙箱
PYTHONPATH=. python -m zezong.sim_pollution sandbox

# 只清残留 / 看清单
PYTHONPATH=. python -m zezong.sim_pollution purge
PYTHONPATH=. python -m zezong.sim_pollution list
```

深测覆盖：建客户/供应商/商品/仓/业务员/科目档案/分类 · 退换货设置读写还原 · 19 类单据开单+过账+列表（含订单转单、草稿作废）· 报表/财务三表/分析/执行表 · 库存对账账龄/成本演练/结存。

网页 API（仅老板岗）：`GET /api/erp/sim/pollution` · `POST /api/erp/sim/run` · `POST /api/erp/sim/purge`

**已实测（2026-07-26 张正博）：深测 122/122 全绿**；污染已清（docs/products/partners=0）。本轮未啃出红项。

## 停租冒烟

`python -m zezong.cutover_smoke` → **全绿**（结束自动清污染）。

2026-07-27 复核订单执行表 600 张：硬伤 0；历史多单位导致的 50 万/6.08 万假超转已按同 SKU 金额比例折回订单单位。仍保留 1 张真实超收警告 `JHDD2606020004`（4025→5025）供采购人工核查。

## 分数（诚实）

| 维度 | 分 | 含义 |
|------|-----|------|
| menu_live_pct | **100.0** | 计入分菜单 |
| self_billing_ops | **80** | 开单+仓存闭环 |
| **replace_ready** | **50** | **代理人试用已绿 · 等老板确认日常无翻车 → 100** |

## 过渡期铁律

**双开；replace_ready&lt;100 别停租。**  
下一关：填管家婆昨日销额/库存数，连跑双轨对账 ≥7 天；老板确认真人日常后抬到 100。老板登录用所有权帐号 **委外审计 / 19315214308**（本机别名张正博、试用号张永昊已从操作员名册删除）。
期初开账：`PYTHONPATH=. python -m zezong.opening_import --from payload.json`  
双轨对账：`PYTHONPATH=. python -m zezong.dual_track_recon --gjp-sales … --gjp-qty …`  
维度清单：`docs/STOP_RENT_DIMENSIONS.md`
