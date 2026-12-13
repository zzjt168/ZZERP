# 登录库同步：国内主站 → 海外备选

## 现状（如实）
- 目标架构：**国内主站 = 腾讯云广州 `zzjt-cn-gz`（SSH 别名 `vps-cn`）**，**海外 `vps-new` = 备选**。
- **当前生产主站仍在海外**（`erp.zzjt.net` 的 DNS 指向 `vps-new`）。广州机已部署同一份代码和库，但 HTTPS 443 对带 SNI 的握手会被腾讯云入口重置（备案未通过），**备案通过后再把 DNS 切到广州**。切流前广州机仅作内部测试。
- 因此本文的约定「改密只在国内主站发生」是**切流后**的约定；切流前，用户在哪台机器上改密，就只改那台机器的登录库。

## 为什么要单独同步
- 登录库 `/srv/zzerp/data/_系统/zezong_login.local.json`（只存加盐哈希）**不在**推库三文件（`zezong_erp.db` / `last_auto_sync.json` / `gjp_web_session.local.json`）里，`deploy_zzerp_dual.sh`、`push_zzerp_db_vps.sh` 都不会带它。
- 设置页「修改我的密码」（`POST /api/auth/change-password`）只写当前服务所在机器的登录库。两台各有各的库、各自的盐，**哈希不能逐条合并**，只能整文件覆盖。

## 约定
1. 切流后：用户**只在国内主站**改密；海外是备选，不接受日常改密。
2. **故障切换前**（DNS 要切到海外备选）先跑：
   ```bash
   bash scripts/sync_login_cn_to_overseas.sh
   ```
   单向：国内 → 海外。先在两台各备份 `zezong_login.local.json.bak.<时间戳>`（权限 600），再整文件原子替换海外，最后比对两边 sha256。不打印文件内容 / 哈希，不重启服务。
3. 只想预检（备份 + 校验、不替换）：`ZZERP_SYNC_DRY_RUN=1 bash scripts/sync_login_cn_to_overseas.sh`。
4. 反向（海外 → 国内）不提供脚本：现在国内还不是生产主站；若要把海外的库作为底（如 2026-12-13 那次一次性同步），人工备份后再覆盖，并在 runbook 记录。
5. 退出码：`0` 成功；`1` 前置 / 校验失败（海外未改）；`2` 替换后 sha256 不一致（请人工用海外 `*.bak.*` 恢复）。

## 注意
- 脚本不重启服务：登录库每次登录都会重读。
- 不要把登录库、备份、`zezong_login_初始密码.local.txt` 放进 git 或贴到聊天 / 报告。
- 海外直连被设备重置时，脚本会自动改用 `vps-new-via-vps`。
