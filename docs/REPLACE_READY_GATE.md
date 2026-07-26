# 可停租门槛（REPLACE_READY）

> 老板指令 2026-07-25：往可停租前进，持续开干，直到啃成可停租。  
> **现在仍不可停租。** 本文件是唯一「何时能停」的尺子。

## 停租定义（全部满足才算）

| # | 门槛 | 怎么验 |
|---|------|--------|
| 1 | 日常进销存开单闭环 | 进货订单/进货单/销订/销售单/退货/收付款/费用/其它出入/移仓/盘点/调整：草稿→过账→库存对、可作废回滚 |
| 2 | 菜单真能干活 | 进货/销售/库存/财务主路径 live 且点开有真数据；智能模块（盖章/汇报/人效等）网页能进 |
| 3 | 对账与执行表可用 | 客户/供应商对账、订单执行表与管家婆抽查误差可解释 |
| 4 | 吸收+开放 API | 一键吸收稳定；外人按 `OPEN_API.md` 能读写主路径 |
| 5 | 服务不掉线 | 手机/网页 `:8765` LaunchAgent 保活；体检绿 |
| 6 | **员工实战一周** | 至少 1 人日常只开泽众、不开管家婆，连续 7 天无致命差错 |

脚本分 `replace_ready`：

- `0`：未达 1–5  
- `50`：1–5 自动化全绿，等人试一周  
- `100`：第 6 条人工确认后，才建议停租  

## 当前状态

见 `docs/CAPABILITY_TRUTH.md` 与 `_系统/capability_audit_latest.json`。  
**停租可执行操作手册：** `docs/CUTOVER_EXECUTABLE.md`  
**多角色冒烟：** `PYTHONPATH=. python -m zezong.cutover_smoke`

## 每日啃法（自动化）

```bash
# 长跑体检（建议 24h+，间隔 10 分钟）
PYTHONPATH=. python -m zezong.marathon_6h --hours 24 --interval 600

# 手机服务保活
bash scripts/install_seal_mobile_daemon.sh
```

Agent 持续回路：每约 15 分钟按本门槛清单修缺口，直到 `replace_ready>=50`，再进入「等人试用一周」。
