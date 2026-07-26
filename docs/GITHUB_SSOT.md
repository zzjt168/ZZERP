# ZZERP · GitHub SSOT

- **权威仓库：** https://github.com/zzjt168/ZZERP（私有）
- **本机工作副本：** `/Users/admin/AI_Workspace/zezong-zhiguan`
- **远程：** `git@github-zzerp:zzjt168/ZZERP.git`（SSH Host `github-zzerp`，密钥 `~/.ssh/id_ed25519_zzerp`）

## 规矩

1. **自动上 GitHub（默认）：** 功能改完且本地验证通过 → `git commit` → `git push origin main`；以 GitHub `main` 为代码权威源（SSOT）
2. 不推：`.venv`、`tmp`、`dist`、手机 `build/`、截图包、`config.json`、密钥、**数据库 `*.db`、用户临时测试章**（`user_seal_*.png`）
3. 新模块（进销存 / 盖章 / 智管 / 网店短信嫁接）都进本库，不另开散落目录当权威源
4. **数据不在 GitHub**：资料库 `/Users/admin/ai-hq/泽众人效管理系统` 须单独备份。详见 [`DATA_NOT_ON_GITHUB.md`](DATA_NOT_ON_GITHUB.md)（丢 Mac 复原清单）
5. 老板说「只改本地 / 不要推」时跳过 push；其余默认推满 `zzjt168/ZZERP`

## 代码 SSOT 指针（本库内）

| 主题 | 路径 |
|------|------|
| 菜单 live/soon | `zezong/erp_menu.py` · `docs/MENU_CLOSURE_AUDIT.md` · `docs/FEATURE_CATALOG.md` |
| 能力真相 / 停租分 | `docs/CAPABILITY_TRUTH.md` · `docs/REPLACE_READY_GATE.md` |
| 扩展模块（网店/短信/会员等） | `zezong/addon_store.py` · `GET/POST /api/erp/addon` |
| 沙箱 / 细测 | `zezong/sim_pollution.py` · `zezong/feature_deep_test.py` |
| 单据与库存口径 | `zezong/erp_store.py` · `docs/ERP_CALC_口径.md` |
| 业务闭环 / ER / 状态机 | `docs/ERP_CORE_FLOW_AND_ER.md`（学习·吸收·应用） |
| 操作员账号 / 登录配权 | `zezong/operators_store.py` · `docs/OPERATORS_SSOT.md` |
| 岗位权限（红亮黑灭） | `zezong/post_perm_catalog.py` · `docs/POST_PERMISSIONS_UI.md` |
| AI 助手录单 | `zezong/ai_order_assist.py` · `docs/AI_ORDER_ASSIST.md` |
| 新手入门（四步上手） | `zezong/onboarding_guide.py` · `docs/ONBOARDING_GUIDE.md` |
| 停租维度清单 | `docs/STOP_RENT_DIMENSIONS.md` |
| 期初开账 | `zezong/opening_import.py` · `docs/OPENING_AND_COST_ACCEPTANCE.md` |
| 双轨日对账 | `zezong/dual_track_recon.py` |
| 对账/执行表抽查（D3） | `zezong/recon_exec_audit.py` · `docs/RECON_EXEC_AUDIT.md` |
| 销售/财务报表加厚 | `zezong/erp_store.py`（`sales_report` / `finance_statements`）· `GET /api/erp/sales-report` |
| Mac 桌面 Claude 启动器（镜像） | `ops/mac-desktop/`（本机权威：`AI-HQ/scripts/desktop/`；全权默认 **122B**） |

## 日常命令

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan
git status
git add -A && git commit -m "说明"
git push origin main
```
