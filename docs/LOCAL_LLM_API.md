# 本地 LLM 接口合同（ZZERP）

> 对齐 mac-ai-kit `API.md` 思路：单一入口、只绑本机回环、安装≠验收。  
> 修订：2026-12-10（Asia/Shanghai）· 本机 M3 Ultra 96GB；线上 VPS 反向隧道

## 白话

ERP / 电子继承**只认一个地址**。现在网关端口定为 **`18080`**（避开本机 ERP `:8080` 反代槽位）。网关没装好之前，客户端会自动落到已常驻的 Unsloth **`:1234`**（Qwen4-35B-A3B Q8）。

## 端点

| 角色 | Base URL | 说明 |
|------|----------|------|
| **统一入口（目标）** | `http://127.0.0.1:18080/v1` | llama-swap；OpenAI 兼容 |
| **当前主力上游** | `http://127.0.0.1:1234/v1` | Unsloth Studio → llama-server（Qwen4） |
| **可选 oMLX** | `http://127.0.0.1:8000/v1` | 默认**关闭**；本机 `:8000` 现为 zzgate |

### 常用路径

- `GET  /v1/models`
- `POST /v1/chat/completions`
- （若上游提供）`GET /health`（无 `/v1` 前缀）

## 模型名

默认：`Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002`

短回复建议请求体加：

```json
"chat_template_kwargs": {"enable_thinking": false}
```

## 鉴权

- Header：`Authorization: Bearer <key>`
- Unsloth key 在本机 `~/.unsloth/studio/auth/.cli_api_key_cli_*`（**勿写入 Git**）
- 配置项 `llm.api_key=CHANGE_ME` 时，客户端会自动读上述文件
- 环境变量覆盖：`ZZERP_LLM_API_KEY` / `ZZERP_LLM_BASE_URL` / `ZZERP_LLM_MODEL` / `ZZERP_LLM_PREFER`

## 超时

默认 `timeout_sec=180`（`config.json` → `llm`）。

## 客户端

- 实现：`zezong/local_llm_client.py`（`LocalLlmClient`）
- 兼容旧名：`zezong/omlx_client.py` → `OmlxClient = LocalLlmClient`
- 探测：`zezong/omlx_ensure.py` → `ensure_local_llm`（默认不自动起 oMLX）

优先顺序（默认）：**gateway → unsloth**。把 `enable_omlx_fallback` / `prefer_order` 配上 `omlx` 才走 oMLX。

## 禁止

- **禁止**把 `:18080` / `:1234` / `:11234` 暴露到公网或非 127.0.0.1
- **禁止**与 Comfy Wan / 双暖 oMLX 叠跑大模型
- **禁止**把 `sk-unsloth-…` 全文写进仓库、手册、截图
- **禁止**占用 `:8080`（留给 ERP 反代 / 隧道）
- **禁止**用 Cloudflare 隧道 / 新开公网端口把本机 Qwen 暴露出去（线上走 SSH 反向转发）

## 线上 VPS 经反向隧道访问

线上泽众智管（vps-new / `zzerp`）**不直连 Mac 公网**。由 Mac 主动发起 SSH **反向端口转发**：

| 端 | 地址 | 说明 |
|----|------|------|
| VPS（仅本机） | `http://127.0.0.1:11234/v1` | sshd 监听；`GatewayPorts` 必须为 `no` |
| Mac Unsloth | `http://127.0.0.1:1234/v1` | 反向转发目标 |

- Mac LaunchAgent：`com.zz.qwen-tunnel`（`ssh -N -R 127.0.0.1:11234:127.0.0.1:1234`，专用密钥 `~/.ssh/zz_qwen_tunnel`；连 IP 避开 Clash fake-IP）
- VPS `config.json` → `llm.base_url=http://127.0.0.1:11234/v1`；`timeout_sec` 建议 **15–20**（隧道断时快速回退规则录单）
- Bearer key 只放 VPS 本机（如 `/root/.zzerp_llm_api_key` + `config.json`，`chmod 600`），**不进 Git**
- Mac 关机 / 隧道断开 → 线上 `/api/health` 仍应 200；一句话录单 `llm.used=false` 回退规则，**不得 500**
- 运维细节与停用/回滚：项目商店 `docs/vps-qwen-tunnel.md`

## 冒烟（无认证网关未起时，直接打 Unsloth）

```bash
KEY=$(tr -d '[:space:]' < ~/.unsloth/studio/auth/.cli_api_key_cli_*)
curl -sS http://127.0.0.1:1234/v1/models -H "Authorization: Bearer $KEY"
curl -sS http://127.0.0.1:18080/v1/models -H "Authorization: Bearer $KEY" || true
```

网关就绪后，把 Base URL 换成 `http://127.0.0.1:18080/v1` 即可；ZZERP 无需再改调用点。

## 电子继承

将来也只接同一网关 `http://127.0.0.1:18080/v1`（详见商店落地清单）。
