# ZZCore 部署状态

> **日期**: 2026-12-18  
> **状态**: ⚠️ 警告 - VPS SSH连接失败

## 当前状态

| 项目 | 状态 | 说明 |
|------|------|------|
| ZZCore代码 | ✅ 已创建 | `zzcore/` 目录完整 |
| ZZCore本地服务 | ✅ 正常运行 | `http://localhost:8766/` |
| GitHub提交 | ✅ 已提交 | Commit 8659ef2 |
| VPS前端部署 | ✅ 成功 | https://erp.zzjt.net |
| VPS ZZCore服务 | 🔴 失败 | SSH连接失败 |

## 部署脚本

已创建 `scripts/deploy_zzcore.sh`，支持自动检测SSH连接方式。

### 使用方法

```bash
# 当VPS SSH正常时
bash scripts/deploy_zzcore.sh

# 手动部署（通过代理）
ssh vps-new-via-vps "cd /srv/zzerp && git clone /Users/kk/AI_Workspace/zezong-zhiguan/zzcore || cd zzcore && git pull"
cd zzcore && python3 -m pip install --user -r requirements.txt
nohup python3 -m uvicorn src.zzcore.api.app:app --host 0.0.0.0 --port 8766 --log-level error > /srv/zzerp/data/zzcore.log 2>&1 &
```

## VPS SSH连接问题

### 症状
- SSH连接频繁重置（`Connection reset by 72.60.232.173 port 22`）
- VPS服务在运行（ERP网站正常）
- SSH通过代理跳转也失败

### 可能原因
1. VPS防火墙配置
2. SSH服务配置限制
3. 网络层限流

### 临时解决方案

使用 `vps-new-via-vps` 代理跳转：

```bash
ssh vps-new-via-vps "command"
```

## ZZCore功能验证

### 本地测试

```bash
# 健康检查
curl http://localhost:8766/health

# 资源状态
curl http://localhost:8766/api/zzcore/v1/resource

# 模型列表
curl http://localhost:8766/api/zzcore/v1/model
```

### 预期VPS测试

```bash
# 需要nginx配置代理后才能访问
curl https://erp.zzjt.net/api/zzcore/v1/health
curl https://erp.zzjt.net/api/zzcore/v1/resource
curl https://erp.zzjt.net/api/zzcore/v1/model
```

## 下一步行动

1. **等待VPS SSH服务恢复**
2. **配置nginx代理** - 添加ZZCore服务代理
3. **自动化部署脚本** - 更新`deploy_zzerp_dual.sh`
4. **服务监控** - 添加ZZCore健康检查监控

## 停机维护计划

需要重启VPS的SSH服务以恢复连接。建议在业务低峰期（凌晨2-5点）进行。
