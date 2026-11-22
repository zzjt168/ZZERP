# migrate_vps — VPS 迁移可执行脚本包

郑总在**新 VPS（root）**或 **Mac** 上整包跑完，把 stdout（含末行 `RESULT: OK|FAIL|NEED_INPUT`）贴回即可，不必一步步问。

生产唯一源站：`72.60.232.173` · 旧机冷备：`31.220.60.129` · 生产不用隧道 · **橙云保持**（脚本不改灰）· **零密钥入库**。

对照文档（Project store）：`docs/cf-dns-cutover.md` · `docs/migration-acceptance-checklist.md` · `docs/migrate-vps-scripts.md`

---

## Token 放置（必读）

```bash
mkdir -p ~/.config/cloudflare
# 把只读/DNS Edit Token 写入（不要提交 git、不要贴聊天）
printf '%s' 'YOUR_TOKEN_HERE' > ~/.config/cloudflare/api_token.local
chmod 600 ~/.config/cloudflare/api_token.local
```

脚本通过 `00_env.sh` 的 `load_cf_token` 读取；**绝不**硬编码 Token。可用环境变量 `CF_API_TOKEN` 覆盖（仍勿写入仓库文件）。

---

## 怎么跑

### A. 新 VPS（root @ `72.60.232.173`）

```bash
cd /srv/zzerp   # 或仓库实际路径
git pull
cd scripts/migrate_vps
chmod +x *.sh

# 1) 只读/准备（不改 DNS）— 把整段输出贴回
bash run_all_safe.sh

# 2) 第2步已切完：单独复查 erp/zz
bash 02_check_erp_zz.sh
# 手机打开 https://erp.zzjt.net 与 https://zz.zzjt.net，确认后再继续官网

# 3) 官网 nginx + LE（DNS-01，与 erp 一致）
export LE_EMAIL='ops@zzjt.net'   # 换成真实邮箱
APPLY_NGINX=YES ISSUE_CERT=YES bash 10_prepare_sites_nginx.sh
# HTTP-01 备选：LE_METHOD=http-01 APPLY_NGINX=YES ISSUE_CERT=YES bash 10_prepare_sites_nginx.sh

# 4) hosts/--resolve 自检通过后打标
bash 11_hosts_preview.sh
CONFIRM_HOSTS_OK=YES bash 11_hosts_preview.sh --mark-ok

# 5) 官网切 DNS（需显式确认）
CONFIRM_CUTOVER=YES bash run_cutover_sites.sh
# 或: CONFIRM_CUTOVER=YES bash 12_cutover_apex_dns.sh

# 6) 验收汇总
bash 60_acceptance.sh
```

### B. Mac（本机有 Token / 复查）

```bash
cd /path/to/ZZERP/scripts/migrate_vps
chmod +x *.sh

# Token 同上 ~/.config/cloudflare/api_token.local
bash 01_verify_token.sh
bash 02_check_erp_zz.sh
bash run_all_safe.sh          # 扫本机路径亦可

# 紧急回滚 erp/zz → 原隧道 CNAME
CONFIRM_ROLLBACK=YES bash 03_rollback_erp_zz.sh

# 官网回滚（依赖 12 生成的 state/rollback_state.json）
CONFIRM_ROLLBACK=YES bash 13_rollback_apex_dns.sh
```

---

## 脚本一览

| 脚本 | 作用 | 改 DNS？ |
|------|------|----------|
| `00_env.sh` | 公共变量 / Token 加载 / `RESULT` 助手 | 否 |
| `01_verify_token.sh` | CF token verify + 列三区（einherit 可能不在） | 否 |
| `02_check_erp_zz.sh` | 验收 erp/zz HTTPS/301/源站 | 否 |
| `03_rollback_erp_zz.sh` | 5 分钟回滚 erp/zz → 原 tunnel CNAME | **是**（需 `CONFIRM_ROLLBACK=YES`） |
| `10_prepare_sites_nginx.sh` | 官网 nginx + LE 准备 | 否 |
| `11_hosts_preview.sh` | `/etc/hosts` 预览 + curl 自检；可打标 | 否 |
| `12_cutover_apex_dns.sh` | apex A→新 IP，dump 旧值 | **是**（需标记 + `CONFIRM_CUTOVER=YES`） |
| `13_rollback_apex_dns.sh` | 按 dump 回滚官网 | **是**（需 `CONFIRM_ROLLBACK=YES`） |
| `20_einherit_probe.sh` | einherit 指向与建议 | 否 |
| `30_find_node_modules.sh` | 缺 node_modules → 打印 `npm ci` | 否 |
| `31_npm_ci_fix.sh` | 对目录执行 `npm ci` | 否 |
| `40_backup_status.sh` | 大备份 / rsync partial 线索 | 否 |
| `50_find_app_tradedocs.sh` | 搜 tradedocs/zhiguan；补丁步骤或「源码不可恢复」 | 否 |
| `60_acceptance.sh` | 域名表 curl 汇总 | 否 |
| `run_all_safe.sh` | 01、02、20、30、40、50、60 | 否 |
| `run_cutover_sites.sh` | 10→11 标记→12 | **是**（仅当确认） |

每脚本 stdout **末行**打印：

```text
RESULT: OK
RESULT: FAIL
RESULT: NEED_INPUT
```

状态文件落在 `scripts/migrate_vps/state/`（已 gitignore）：`rollback_state.json`、`hosts_preview.ok`、日志等。

---

## 节奏（与第2步对齐）

1. **先** `02_check_erp_zz.sh` 复查（第2步已切 erp/zz）。
2. **手机确认** erp / zz 正常后，口令「通过，继续」。
3. **再** `run_cutover_sites.sh` 做官网（zzjt.net / rbjtglobal.com）。
4. 出问题：erp/zz 用 `03`；官网用 `13`（依赖 `12` 的 dump）。

---

## 约束

- 脚本内 **零密钥**；Token 只读本机文件。
- **不擅自**把橙云改灰。
- 旧机 `31.220.60.129` 冷备不删。
- `einherit.cn` 不在本 CF 账号时，`20` 只给建议，不改解析。
