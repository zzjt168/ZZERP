# 泽众 vs 管家婆 · 能力真相（持续啃停租）

> 「库齐了」≠「能干管家婆所有事」。停租尺子：`docs/REPLACE_READY_GATE.md`。

## 一句话给老板

| 问题 | 答案 |
|------|------|
| 现在能停租吗？ | **还不能正式停。** 自动化 **50**；**张永昊（zzgfdsa）代理人试用 7/7 已全绿**，待老板确认真人日常无翻车再到 **100**。 |
| 这轮在干什么？ | 建试用管理员 **张永昊 / zzgfdsa**，代跑一周全功能；测试单据已清，**帐号保留**。新增 **AI智管 → AI助手录单**（一句话出销售/采购草稿）。 |
| 一共有多少功能？ | 侧栏入口 **136**（已接通）；详见 `docs/FEATURE_CATALOG.md`。 |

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

## 分数（诚实）

| 维度 | 分 | 含义 |
|------|-----|------|
| menu_live_pct | **100.0** | 计入分菜单 |
| self_billing_ops | **80** | 开单+仓存闭环 |
| **replace_ready** | **50** | **代理人试用已绿 · 等老板确认日常无翻车 → 100** |

## 过渡期铁律

**双开；replace_ready&lt;100 别停租。**  
下一关：老板点头确认真人日常后，再抬到 100。试用管理员帐号 **张永昊/zzgfdsa 保留**。
