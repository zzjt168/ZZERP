# ZZCoder 编程中心 · 上线与反代

> 更新：2026-12-14  
> 适用：`/smart/code`（底栏「coder」）

## 现在是什么状态

| 层 | 位置 | 状态 |
|---|---|---|
| 页面 | ERP Vue 包（`web/dist` → `https://erp.zzjt.net/web/`） | ✅ 已部署（原生工作台：会话 / 节点 / 任务 / 终端 / OpenChamber） |
| 后端 | ZZCoder（`web/src/server`，Node + Express + ws） | ✅ 本机可跑（默认 `127.0.0.1:8770`） |
| 反代 | nginx `/zzcoder-api/` → 后端 | ❌ 未配置（所以线上页面显示「后端离线」） |
| OpenChamber | 外部 Web UI（:3000） | ❌ 未安装；`/code/` 也还没有反代 |

页面顶栏会显示当前 API 基址与在线状态；「地址」按钮可临时指向局域网地址（只存本机浏览器）。

## 本机联调（今天就能用）

```bash
bash scripts/zzcoder-daemon.sh start      # 起后端，127.0.0.1:8770
cd web && npm run dev                     # vite 已把 /zzcoder-api 代理到 127.0.0.1:8770
```

手机与 Mac 同一 WiFi：页面「地址」→ 工作台 API 填 `http://<Mac 局域网 IP>:8770`（如 `http://192.168.1.51:8770`）。

> 后端对 `/api/*` 返回 `{success,data}`；客户端请求路径自带 `/api` 前缀，所以反代只需去掉 `/zzcoder-api` 前缀。

## 上公网：两条路，二选一

### A. 后端跑在 VPS（无需隧道，最省事）

1. VPS 装 Node 20（官方 tarball 解到 `/opt/node`，别用 apt 的老版本）。
2. 把 `web/src/server/` + `web/package.json` 依赖（express / ws / uuid）同步到 `/srv/zzerp/zzcoder/`，`npm ci --omit=dev`。
3. systemd（`/etc/systemd/system/zzcoder.service`）：

```ini
[Unit]
Description=ZZCoder backend
After=network.target

[Service]
WorkingDirectory=/srv/zzerp/zzcoder
Environment=ZZCODER_PORT=8770
ExecStart=/opt/node/bin/node src/server/index.js
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

4. nginx（`server_name erp.zzjt.net` 那个 server 块内）：

```nginx
location /zzcoder-api/ {
    proxy_pass http://127.0.0.1:8770/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 3600s;
}
```

5. `sudo nginx -t && sudo systemctl reload nginx`。

> 注意：这条路的工作台只能管理「会话 / 节点 / 任务」这类元数据，**不会**在 VPS 上执行命令（后端没有 exec 接口）。

### B. 后端留在 Mac，用隧道暴露（能让工作台真正驱动 Mac）

1. cloudflared 加一条 ingress（`~/.cloudflared/<tunnel>.yml`）：

```yaml
- hostname: zzcoder.zzjt.net
  service: http://localhost:8770
```

2. `cloudflared tunnel route dns <tunnel> zzcoder.zzjt.net`，重启隧道。
3. VPS nginx 同 A 的第 4 步，把 `proxy_pass` 换成 `https://zzcoder.zzjt.net/`（并加 `proxy_ssl_server_name on;`）。

**涉及 Cloudflare DNS / 隧道，按项目硬规则需要明确授权后再动。**

## 安全红线（先看这个再决定）

- 当前 ZZCoder **没有认证**（`KNOWN_ISSUES.md` P1 #3）。上公网等于把一个无鉴权的开发 API 挂在 `erp.zzjt.net` 下。
- 影响面有限：接口只做会话 / 节点 / 任务的内存记账，**没有任何执行 shell 的入口**；但会话与任务列表可被读取、可被灌垃圾任务。
- 建议顺序：先 Phase 2 补 JWT + 持久化，再开公网；在此之前优先用 A/B 的局域网或隧道 + 仅自己可用的入口。

## 回滚

- 关掉反代：删掉 nginx 里的 `location /zzcoder-api/`，`nginx -t && systemctl reload nginx`。
- 停后端：`bash scripts/zzcoder-daemon.sh stop`（VPS 上 `systemctl disable --now zzcoder`）。
- 页面不会白屏：后端不可达时只显示「后端离线」+ 地址入口。
