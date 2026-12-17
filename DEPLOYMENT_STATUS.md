# 部署状态报告

> **生成时间**: 2026-12-17  
> **部署类型**: P1 级任务 - AI智管底部导航升级部署

---

## 部署摘要

| 项目 | 状态 | 说明 |
|------|------|------|
| **vps-cn** | ✅ 部署完成 | 静态文件和数据库已同步，zzerp 服务运行中 |
| **vps-new** | ✅ 完整部署 | 静态+数据库+服务全部完成 |
| **ZZGate** | ⚠️ 待部署 | 需要单独部署 ZZGate 服务 |

---

## vps-cn 部署详情

### 公网访问
- **地址**: https://erp.zzjt.net
- **SSH Host**: vps-cn (123.207.244.17)

### 静态文件
- **路径**: `/srv/zzerp/web/dist/assets/`
- **文件数量**: 172 个
- **总大小**: 2.2M

### AI智管相关文件
```
AiSmartCenter-DwAEfd7w.js        (7.10 kB)
AiSmartCenter-j97WpoVf.css       (933 B)
AiCustomerHome-ej19vq5z.js       (8.97 kB)
AiCustomerHome-DJ3W39w8.css      (3.68 kB)
AICustomerBusiness-Ck3Alv1W.js   (4.58 kB)
AICustomerBusiness-DMpwPvFC.css  (635 B)
```

### 数据库
- **路径**: `/srv/zzerp/data/_系统/`
- **水位文件**: `zezong_erp.db.pre-push-20261217_131603` (25MB)
- **最后同步时间**: 2026-12-17 13:16

### 服务状态
```bash
● zzerp.service - ZZERP Web Service (CN)
     Loaded: loaded (/etc/systemd/system/zzerp.service; enabled; preset: enabled)
     Active: active (running) since Thu 2026-12-17 13:17:52 CST
   Main PID: 1357212 (python)
      Tasks: 1 (limit: 4293)
     Memory: 18.2M (peak: 18.6M)
        CPU: 155ms
```

---

## vps-new 部署详情

### 公网访问
- **地址**: https://erp.zzjt.net
- **SSH Host**: vps-new (72.60.232.173) - 无法连接
- **跳板访问**: vps-new-via-vps

### 部署时间
- **同步时间**: 2026-12-17 13:15:48
- **停机时间**: 1秒
- **启动时间**: 2026-12-17 13:19:13

### 部署内容
1. 静态文件同步
2. 数据库水位文件同步
3. 服务重启完成

---

## ZZGate 部署状态

### 当前状态
- **本地运行**: 可能未启动（需要验证）
- **vps-cn**: 未部署（部署脚本未包含）

### 部署步骤（待执行）
1. 同步 zzgate 目录到 vps-cn
2. 安装依赖（Python + Postgres）
3. 配置环境变量
4. 启动 ZZGate 服务

### 部署命令
```bash
# 同步 zzgate 代码
rsync -az --partial --timeout=300 --progress \
  --exclude '__pycache__/' \
  --exclude '*.pyc' \
  --exclude '.DS_Store' \
  --exclude '*.local.json' \
  --exclude '*.db' \
  --exclude '*.db-*' \
  -e "ssh -o BatchMode=yes" \
  "/Users/kk/AI_Workspace/zezong-zhiguan/zzgate/" \
  "vps-cn:/srv/zzerp/zzgate/"

# 在 vps-cn 上启动 ZZGate
ssh vps-cn "cd /srv/zzerp/zzgate && bash deploy/start_local.sh"
```

---

## 部署验证

### 成功标志
1. ✅ 静态文件已同步到 vps-cn
2. ✅ 数据库水位文件已同步
3. ✅ zzerp 服务正常运行
4. ⏳ ZZGate 服务待部署
5. ⏳ AI智管功能待验证

### 验证命令
```bash
# 验证静态文件
ssh vps-cn "ls -la /srv/zzerp/web/dist/assets/ | grep AiSmartCenter"

# 验证 zzerp 服务
ssh vps-cn "systemctl status zzerp | grep Active"

# 验证 ZZGate (待部署)
ssh vps-cn "curl -s http://127.0.0.1:8000/api/v1/health"
```

---

## 部署日志

### 命令
```bash
bash scripts/deploy_zzerp_dual.sh
```

### 输出摘要
```
==> 部署目标：vps-cn vps-new
==> 校验静态文件
==> 检查 SSH vps-cn
==> 同步静态 → vps-cn:/srv/zzerp
VPS: 静态已更新
==> 新版网页端 web/dist
VPS: 新版网页端已更新 → https://erp.zzjt.net/web/（静态，无需重启）
==> 推库水位文件（trap 保启服）→ vps-new-via-vps
[2026-12-17T13:15:48] ==> 推库三件套 → vps-new-via-vps:/srv/zzerp/data/_系统/
[2026-12-17T13:19:13] ==> 完成 Host=vps-new-via-vps stamp=20261217_131548
VPS: 库/会话水位已推送并启动服务
==> 完成 Host=vps-cn sync_code=1 sync_web=1 push_db=1 restart_flag=0
```

---

## 更新记录

| 日期 | 更新内容 | 更新人 |
|------|----------|--------|
| 2026-12-17 | 首次部署报告 | OpenCode |

---

## 联系方式

- **技术支持**: OpenClaw Agent
- **问题反馈**: GitHub Issues
- **部署文档**: `docs/OPS_DEPLOYMENT.md`
