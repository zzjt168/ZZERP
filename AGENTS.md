# 项目：泽众智管（ZZERP / 泽众智管 ERP）

> 权威根目录：`/Users/kk/AI_Workspace/zezong-zhiguan`  
> 由 bootstrap 选定为权威版本；其他副本仅保留说明，未删除。  
> 生成/更新日期：2026-12-17

## 技术栈

- iOS：Xcode / Swift（见仓库内 `*.xcodeproj`）
- 后端/脚本：以仓库实际为准（Python / Node 等，见根目录依赖清单）
- 相关产品：工厂 ERP、工序指引；含合同签章扫描子树

探测摘要：xcode=True package.json=False python=True ios-seal=True

## 目录结构说明

顶层目录（截断）：ai-center, brand, customer-zero, data, docs, erp-clone, graphify-out, group-business, memory, mobile, plugins, product, scripts, temp, tests, zezong, zzgate

- `mobile/`：移动端相关（含 ios / ios-seal 等）
- 其他目录以仓库 README 为准

## 常用命令（构建 / 运行 / 部署）

- iOS：用 Xcode 打开对应 `.xcodeproj` / `.xcworkspace`，选目标设备后 Run
- 本机 ERP 服务（若已部署）：按项目 README；对外演示常见为 `erp.zzjt.net`，局域网常见 `:8765`
- 部署：仅在任务明文授权时执行；改完静态资源注意 bump 版本查询参数

> Agent：实际命令以本机 README / scripts 为准；执行后贴真实输出。

## 端口与服务（如有后端）

- 以运行中的进程与项目文档为准；改端口前备份配置为 `.bak.YYYYMMDD`

## 本项目特有约束

- **改 UI 硬规则**：动手改任何界面（HTML/CSS/JS 列表/开单/壳）前必须先读根目录 `DESIGN.md`，严格遵守布局/密度/token/组件约定，**禁止自行发挥样式**；色与行高等以 `zezong/static/tokens.css` 变量名为准。
- 本项目含 `mobile/ios-seal`（或同树 ios-seal），即**合同签章扫描 APP**；保持嵌套，不要拆仓库。
- 不要修改 Info.plist Bundle ID
- 不要擅自改 Cloudflare 隧道 / DNS / SSL
- 双端上映：`bash scripts/deploy_zzerp_dual.sh`（默认 **vps-new** / `NEW_VPS_HOST`，推静态+zezong 代码，并默认推库三文件到 `/srv/zzerp/data/_系统/`）。旧机 Host `vps` 不是生产目标。勿把密码/Token 写入仓库。登录库单向同步与「改密只在国内主站」约定见 `docs/OPS_LOGIN_SYNC.md`（`scripts/sync_login_cn_to_overseas.sh`）。
- 运维巡检：`bash scripts/ops_health_check.sh`（公网 HTTP / VPS 服务 / 同步水位 / 隧道子域；白话报告；不改 CF DNS）。
- **管家婆同步硬规则**：凡涉及管家婆登录/拉数/增量/推库/水位，必须先读 `docs/guanjiapo-api.md`，按文档流程与本机凭据操作；**禁止凭记忆猜接口**。一键：`bash scripts/sync-guanjiapo.sh`。密码/Token 只在本机 `*.local.json`（chmod 600），禁止写入仓库/聊天/PR。

## 已知坑

- 多副本并存时，以 `~/zezhong/README.md` 标明的权威路径为准，勿改错树
- 配置文件覆盖前必须备份
- 管家婆是「复制窗口/App 会话」不是官方公开 REST；SSH 全量推库易超时→增量/分块；token 过期需主账号重登；单会话勿多开挤下线——详见 `docs/guanjiapo-api.md` §6

## 参见母本模块2/4/5

验证清单、凭证分级、长任务交接的完整细则见规范母本 `module-2-4-5.md`（与 `module-1-and-3.md` 配套）。本机全局行为摘要在 `~/.cursor/rules/zezong-ai-collab.mdc`；冲突时取更严者，并记入 `AGENTS.CHANGELOG.md`。

## 2026-12-16 更新：AI智管底部导航栏升级

- **底部导航栏**：`Coder` → `AI智管`（蓝色高亮设计，Monitor 图标）
- **路由路径**：`/smart/code` → `/ai/smart`
- **组件结构**：
  - `AiSmartCenter.vue`：AI智管主页面（二级选项卡容器）
  - `AiCustomerHome.vue`：AI客户宝经营工作台（默认首页）
  - `ProgrammingCenter.vue`：原编程中心（AI智管内部模块）
- **功能模块**：
  - AI客户宝：获客·销售·成交·利润
  - 编程中心：持续开发与优化（保留原功能）
  - 功能中心：AI基础能力管理（开发中）
  - 智能体：AI员工管理（开发中）
  - 任务中心：任务执行与监控（开发中）

