# 管家婆「复制窗口」API 说明书（记忆锚点）

> **事实声明（必读）**：泽众**不是**调用管家婆官方公开 REST 产品 API。  
> 我们复用的是 **iShop 网页 / App 同款会话**（复制窗口）：登录拿 `token`+`esn`，再打网页同款 `apc/report540` 列表与单据详情，把数据**只读复制**进泽众库。  
> 禁止凭记忆猜 Base URL / 路径；改同步前先读本文，再对照仓库脚本。

更新日：2026-12-09（Asia/Shanghai）

---

## 1. 凭据（禁止明文密码进仓库）

| 项 | 约定 |
|---|---|
| 手机号 | `18550127168`（可写进文档） |
| 角色 | `委外审计`（主账号 / 所有权帐号） |
| 密码 | **见本机忽略文件**，仓库正文不得出现密码字符串 |
| 本机路径（SSOT） | `{data_hub}/_系统/gjp_main_account.local.json` → 现网 `data_hub=/Users/kk/zzerp/data`，即 `/Users/kk/zzerp/data/_系统/gjp_main_account.local.json` |
| 权限 | `chmod 600`（读写仅本人） |
| Git | 已由根目录 `.gitignore` 的 `*.local.json` 排除；勿提交、勿贴聊天/PR |
| 可选别名 | 若习惯 `~/.guanjiapo/credentials.json`：可软链或复制到上述 ignore 路径；**以 `gjp_main_account.local.json` 为准**（`zezong.gjp_main_account_login` 只读该路径 / 环境变量） |
| 环境变量备选 | `GJP_MAIN_PHONE` / `GJP_MAIN_PASSWORD` / `GJP_MAIN_ROLE`（仅本机进程，勿写入仓库） |

会话文件（登录成功后写入，同样 `chmod 600` + gitignore）：

- `{data_hub}/_系统/gjp_web_session.local.json`
- 字段（无密码）：`token`、`esn`、`api_base`、`phone`、`role`、`user_code`、`source`、`updated_at` 等

示例结构（占位，非真实密钥）：

```json
{
  "updated_at": "2026-12-09T00:00:00",
  "phone": "18550127168",
  "role": "委外审计",
  "password": "<ONLY_ON_DISK_CHMOD_600>",
  "login_method": "main_account"
}
```

---

## 2. Base URL 与登录（复制路径，非官方文档）

### 2.1 身份网关（主账号换会话）

- Identity：`https://gateway.graspishop.com/identitysvc`
- 登录：`POST /token/login`（对齐网页 `#/accountLogin`）
- 密码变换：`MD5(MD5(plain).upper()).upper()`；`type=PC`；`userCode` 优先角色「委外审计」对应操作员编码（常为手机号）
- 实现入口：`python -m zezong.gjp_main_account_login`（`zezong/gjp_main_account_login.py`）

### 2.2 业务 API（列表 / 详情）

- 默认业务基址：`https://v9756api.graspishop.com`（代码常量 `API_BASE_DEFAULT` / `API_BASE_BUSINESS`）
- 网页入口（人眼对拍）：`https://web.graspishop.com`
- 请求头（会话字段，不是 OAuth Bearer 官方契约）：`token`、`esn`、`client-src: pcweb`、`X-Locale: zh-CN`、`BizTimeZone: Asia/Shanghai`、`Currency: CNY`
- 列表：`POST {api_base}/apc/report540/summary?reportname={report}&pageindex=&pagesize=&ordertype=0&orderfield=billdate`
  - 现网注意：body 带日期过滤字段易「系统繁忙」→ 空 filter + 本地按日期裁切（见 `zezong/gjp_web_client.py`）
- 详情：`GET {api_base}{detail}?billId=`（各单据 `detail` 见 `zezong/gjp_bill_sync.py` 的 `BILL_KINDS`）

`reportname` 样例（完整表以代码为准）：

| kind | reportname | detail |
|---|---|---|
| outbound | Bill.SaleBillPC | `/apc/bill/salebill/detail` |
| so | Bill.SaleOrderPC | `/apc/bill/saleorder/detail` |
| inbound | Bill.BuyBillPC | `/apc/bill/buybill/detail` |
| po | Bill.BuyOrderPC | `/apc/bill/buyorder/detail` |

会话失效特征：`RetCode=-11` / 「登录已经失效」→ `SessionExpiredError`；需主账号重登或右侧浏览器导出会话。

---

## 3. 同步流程（脚本入口）

| 步骤 | 入口 | 作用 |
|---|---|---|
| 主账号换会话 | `python -m zezong.gjp_main_account_login` | 读本机凭据 → 写 `gjp_web_session.local.json` |
| 定时/补跑增量 | `bash scripts/run_gjp_auto_sync_1730.sh`（窗内 17:25–17:40；窗外 `GJP_SYNC_FORCE=1`） | 调 `python -m zezong.gjp_auto_sync` → `incremental_sync` |
| 一键包装（AI/人） | `bash scripts/sync-guanjiapo.sh` | FORCE 补跑 + 打印三校验数 |
| 安装定时 | `bash scripts/install_gjp_auto_sync.sh install` | LaunchAgent 北京时间约 17:30 |
| 网页客户端直拉 | `python -m zezong.gjp_web_client --live --kinds …` | 调试用；日常优先 auto_sync |
| 推生产水位库 | `bash scripts/push_zzerp_db_vps.sh`（auto_sync 成功后默认调用） | 三件套打包 → 先上传到 VPS /tmp 并校验 sha256 + 预解压 integrity_check，**通过后才** stop → mv 换库 → start → 等 health（停机秒级；传不过去根本不停服务，退出码 2/5）；`ZZERP_PUSH_DRY_RUN=1` 只演练传输段；本机演练 `bash scripts/test_push_zzerp_db_vps.sh` |

增量语义（`zezong.gjp_one_click.incremental_sync`）：

1. 跳过 Excel 导出
2. 吸收本机 `gjp_live_pull` 落盘包（若有）
3. 网页列表增量 + 空明细补齐 + 订单执行状态重算
4. 写水位报告（无密钥）

---

## 4. 水位 / 状态文件（真实路径）

均在 `{data_hub}/_系统/`（现网 `/Users/kk/zzerp/data/_系统/`），**不进 git**：

| 文件 | 含义 |
|---|---|
| `gjp_web_session.local.json` | 当前复制会话（敏感） |
| `gjp_main_account.local.json` | 主账号密码（敏感） |
| `last_auto_sync.json` | 最近一次定时增量摘要（覆盖率/错误，无 token） |
| `last_one_click_absorb.json` | 最近一键吸收摘要 |
| `sync_alert.json` | 会话失效等醒目告警（首页可读） |
| `gjp_live_pull/` | 浏览器已拉好的落盘包 |
| `/tmp/gjp_auto_sync.log` | 本机运行日志 |
| `/tmp/gjp_auto_sync.lock` | 防重入锁（僵尸锁 >2h 可清） |

Agent 水位查询（泽众侧，非管家婆）：`GET /api/agent/v1/data-watermark`

---

## 5. 校验基准（2026-12-09 本机实测）

在权威仓根目录、已加载本机库后核对。偏差 **>5%** 视为水位/口径异常，**报警停猜**，先查同步与会话再改业务逻辑。

| 指标 | 基准值 | 本机命令 / API |
|---|---|---|
| 齐套缺料货号 | **197** | `ErpStore.kitting_shortage_report()` → `total_short_skus`；或 `GET /api/agent/v1/kitting` |
| 应收超期 | **616 家 · 约 5176 万**（实测 `overdue_amt_sum≈51,757,877.97`） | `ErpStore.ar_collection_list()` → `overdue_partners` / `overdue_amt_sum`；或 `GET /api/agent/v1/ar/collection` |
| 交期逾期 | **2 单**：`XSDD2607290005`、`XSDD2607290006` | `ErpStore.delivery_risk_report()` → `overdue_n` / `items[].doc_no`；或 `GET /api/agent/v1/delivery-risks` |

一键打印三数（同步脚本末尾也会打）：

```bash
cd /Users/kk/AI_Workspace/zezong-zhiguan
PYTHONPATH=. .venv/bin/python - <<'PY'
from zezong.config import load_config
from zezong.erp_store import ErpStore
s = ErpStore(load_config())
kit = s.kitting_shortage_report()
ar = s.ar_collection_list()
due = s.delivery_risk_report()
print("kitting_skus", kit.get("total_short_skus"))
print("ar_partners", ar.get("overdue_partners"), "ar_amt", round(float(ar.get("overdue_amt_sum") or 0), 2))
print("delivery_overdue", due.get("overdue_n"), [i.get("doc_no") for i in (due.get("items") or []) if i.get("risk")=="overdue"])
PY
```

> Agent API 需有效泽众登录态（`X-Zezong-Token`）；无 token 时用上面 Python 直读库。

---

## 6. 已知坑

1. **SSH 全量推库易超时** → 用 `scripts/push_zzerp_db_vps.sh` 的**分块/打包三件套**路径；同步成功后再推；失败勿反复整库 rsync。可用 `GJP_SYNC_PUSH_VPS=0` 只同步不推。
   - **直连 vps-new 被设备干扰（kex RST / 传输卡死）时走跳板**：`push_zzerp_db_vps.sh`、`deploy_zzerp_dual.sh` 会在直连失败后自动改用 SSH 别名 `vps-new-via-vps`（`ProxyJump vps`，需在 `~/.ssh/config` 配好，示例见 `scripts/lib_vps_fallback.sh` 头部；别名不存在则跳过并写日志；`ZZERP_VPS_FALLBACK=0` 关闭）。
2. **token 过期** → 跑 `zezong.gjp_main_account_login` / `sync-guanjiapo.sh` 用主账号重登；或只在 Cursor **右侧**浏览器重登后导出到 `gjp_web_session.local.json`。
3. **APer / 单会话登录** → 管家婆同时只能一处在线。只允许 Cursor 右侧挂 `web.graspishop.com`；禁止另开 Chrome/Safari/微信/`gjp_chrome_cdp.sh` 扫码（会互挤）。细则：`.cursor/rules/gjp-single-login-cursor-side.mdc`。
4. **列表带日期 filter「系统繁忙」** → 保持空 body + 本地裁日期。
5. **发现缺口却「没有新数据」** → 增量窗口不够；需 `full_cover=True` 一键吸收，不要死循环增量。
6. **密码/Token** → 不进 git、不进本说明书明文、不进商店证据、不进聊天。

---

## 7. Agent 硬规则指针

- `AGENTS.md` / `.cursorrules`：涉及管家婆同步必须先读本文，按文档流程与本机凭据操作，禁止凭记忆猜接口。
- 一键执行：`bash scripts/sync-guanjiapo.sh`
