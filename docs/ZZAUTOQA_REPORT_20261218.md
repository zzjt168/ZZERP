# ZZAutoQA 自动验收报告

> **生成时间**: 2026-12-18 17:53:16
> **执行AI**: OpenCode + Qwen3
> **执行模式**: ZZAutoQA 自动验收

## 一、测试结果

| 测试项 | 状态 | 说明 |
|--------|------|------|
| ZZGate服务 | ✅正常 | /api/v1/health |
| ZZCore服务 | ✅正常 | /api/zzcore/v1/health |

## 二、功能测试

### 1. 健康检查
```json
{"code":0,"message":"ok","request_id":"21dc4853-a3c0-408f-b768-2a64118f223c","data":{"status":"degraded","version":"f84e239","checks":{"database":{"status":"degraded","detail":"ZZ_DB_URL not set"},"config":{"status":"ok","detail":"master_key configured","master_key_configured":true}}}}
```

### 2. ZZCore资源监控
```json
{"memory":{"total":103079215104,"available":31086297088,"used":65895530496,"percent":69.8},"cpu":{"percent":3.6},"disk":{"total":1995218165760,"used":13755392000,"free":752096595968,"percent":1.8}}
```

## 三、问题记录

| 问题 | 状态 | 修复情况 |
|------|------|----------|
| 待检查 | - | - |

## 四、截图记录

- 暂无截图（待实现）

## 五、结论

**测试状态**: [2026-12-18 17:53:16] \\033[0;32m[INFO]\\033[0m 自动发现问题...
[2026-12-18 17:53:17] \\033[1;33m[WARN]\\033[0m 发现警告: ZZ_DB_URL未设置
[2026-12-18 17:53:17] \\033[0;32m[INFO]\\033[0m 发现 0 个问题
❌失败

**是否可以上线**: 待老板验收

---

**报告生成时间**: 2026-12-18 17:53:16
**报告版本**: v1.0
