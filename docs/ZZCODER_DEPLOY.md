# ZZCoder 编程中心 · 上线与反代

> 更新：2026-12-15  
> 适用：`/smart/code`（底栏「coder」）

## 现在是什么状态

| 层 | 位置 | 状态 |
|---|---|---|
| 页面 | ERP Vue 包（`web/dist` → `https://erp.zzjt.net/web/`、`https://cn.zzjt.net:8443/web/`） | ✅ 已部署（原生工作台：会话 / 节点 / 任务 / 终端 / OpenChamber） |
| 后端 | ZZCoder（Node 20 + Express + ws）→ **vps-new `/srv/zzcoder`**，systemd `zzcoder.service`，`127.0.0.1:8770` | ✅ 已上线（2026-12-15） |
| 反代 | `erp.zzjt.net/zzcoder-api/` → `127.0.0.1:8770`；`cn.zzjt.net:8443/zzcoder-api/` → `https://erp.zzjt.net` | ✅ 两个入口都通（HTTP + WS 101 已验证） |
| OpenChamber | 外部 Web UI（:3000） | ❌ 未安装；`/code/` 也还没有反代（页签保留，暂显示不可用） |

线上现状（2026-12-15 实测）：

```bash
curl -s https://erp.zzjt.net/zzcoder-api/health              # {"status":"ok",...}
curl -s https://erp.zzjt.net/zzcoder-api/api/node/list       # {"success":true,"data":[...]}
curl -sk https://cn.zzjt.net:8443/zzcoder-api/health         # 同上（cn 反代到 vps-new）
# WS: wss://erp.zzjt.net/zzcoder-api/ws?nodeId=x  → 101 + {"type":"welcome",...}
```

页面顶栏会显示当前 API 基址与在线状态；「地址」按钮可临时指向局域网地址（只存本机浏览器）。

## 本机联调（今天就能用）

```bash
bash scripts/zzcoder-daemon.sh start      # 起后端，127.0.0.1:8770
cd web && npm run dev                     # vite 已把 /zzcoder-api 代理到 127.0.0.1:8770
```

手机与 Mac 同一 WiFi：页面「地址」→ 工作台 API 填 `http://<Mac 局域网 IP>:8770`（如 `http://192.168.1.51:8770`）。

> 后端对 `/api/*` 返回 `{success,data}`；客户端请求路径自带 `/api` 前缀，所以反代只需去掉 `/zzcoder-api` 前缀。

## 上公网：两条路，二选一

### A. 后端跑在 VPS（**当前生产采用的就是这条**，不依赖隧道）

已落地形态：

```
vps-new (srv2186159)
  /srv/zzcoder/index.js            # import './server/index.js'
  /srv/zzcoder/server/**           # 与仓库 web/src/server 同源
  /srv/zzcoder/node_modules        # express / ws / uuid
  systemd: zzcoder.service → /usr/bin/node /srv/zzcoder/index.js  (PORT 8770, Restart=always)
  nginx:   /etc/nginx/sites-available/zzerp  →  location /zzcoder-api/ → http://127.0.0.1:8770/

vps-cn (VM-0-14-ubuntu)
  nginx:   /etc/nginx/sites-enabled/erp.zzjt.net → location /zzcoder-api/ → https://erp.zzjt.net
           （保留原始 URI，带 proxy_ssl_server_name / Upgrade，1.5ms 级回源；单实例，数据不分裂）
```

重复部署：`bash scripts/zzcoder-vps-deploy.sh`（rsync → npm install → restart → health）。

关键 nginx 片段（**注意 `proxy_pass` 结尾的 `/`**，只去前缀，客户端自己带 `/api`）：

```nginx
map $http_upgrade $connection_upgrade {   # 放在 /etc/nginx/conf.d/ 下，http 上下文
    default upgrade;
    ''      close;
}

location /zzcoder-api/ {
    proxy_pass http://127.0.0.1:8770/;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_read_timeout 3600s;
    proxy_buffering off;
}
```

> 注意：这条路的工作台只能管理「会话 / 节点 / 任务」这类元数据，**不会**在 VPS 上执行命令（后端没有 exec 接口）。

### B. 后端留在 Mac，用隧道暴露（能让工作台真正驱动 Mac）

1. cloudflared 加一条 ingress（`~/.cloudflared/<tunnel>.yml`）：

```yaml
- hostname: zzcoder.zzjt.net
  service: http://localhost:8770
```

2. `cloudflared tunnel route dns <tunnel> zzcoder.zzjt.net`，重启隧道。
3. VPS nginx 同 A 的片段，把 `proxy_pass` 换成 `https://zzcoder.zzjt.net/`（并加 `proxy_ssl_server_name on;`）。

**涉及 Cloudflare DNS / 隧道，按项目硬规则需要明确授权后再动。**

> ⚠️ **2026-12-15 实测：B 路在这台 Mac 上用不了。** 本机在 APer 类代理的假 IP/TUN 模式下，
> `SRV _v2-origintunneld._tcp.argotunnel.com` 查询超时、`https://1.1.1.1` 直接不通（`cloudflare-dns.com` 正常），
> 而 cloudflared 建新连接必须先解析 SRV → 新起的隧道 100% 卡在 `edge discovery: looking up edge SRV record`。
> 已排除：`protocol: quic`、`--dns-resolver-addrs 127.0.0.1:5354`（本机 DoH stub 收不到它的查询）、URL 形式 resolver。
> 结论：**只要 APer 还开着，就不要重启任何 cloudflared 隧道**（`jev-wechat` 之所以还活着，是因为连接是 11/25 建立的）。
> 详见 `KNOWN_ISSUES.md` F6。

## 安全红线（先看这个再决定）

- 当前 ZZCoder **没有认证**（`KNOWN_ISSUES.md` P1 #3）。上公网等于把一个无鉴权的开发 API 挂在 `erp.zzjt.net` 下。
- 影响面有限：接口只做会话 / 节点 / 任务的内存记账，**没有任何执行 shell 的入口**；但会话与任务列表可被读取、可被灌垃圾任务。
- 建议顺序：先 Phase 2 补 JWT + 持久化，再开公网；在此之前优先用 A/B 的局域网或隧道 + 仅自己可用的入口。

## 回滚

- 关掉反代：删掉 nginx 里的 `location /zzcoder-api/`，`nginx -t && systemctl reload nginx`。
- 停后端：`bash scripts/zzcoder-daemon.sh stop`（VPS 上 `systemctl disable --now zzcoder`）。
- 页面不会白屏：后端不可达时只显示「后端离线」+ 地址入口。
