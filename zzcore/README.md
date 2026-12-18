# ZZCore - 泽众智管 AI 交易内核

高性能任务调度、资源管理、并发处理。

## 架构

ZZCore采用三层分离架构：

```
┌─────────────────────────────────────────────────────────────────┐
│                        ZZCore Layers                            │
├─────────────────────────────────────────────────────────────────┤
│  Frontend (Vue)   │  Business (Python)  │  Core (Rust)       │
│  AI智管界面       │  ZZMarketing/AI       │  ZZCore高性能      │
│  /ai/smart        │  策略/分析/执行       │  交易/调度/监控    │
└─────────────────────────────────────────────────────────────────┘
```

## 功能

- **资源监控**：CPU、内存、磁盘、GPU使用情况
- **服务检查**：oMLX、ZZGate等服务状态
- **任务调度**：任务提交、状态查询、结果获取
- **模型管理**：模型注册、调用、性能监控
- **性能统计**：每GB内存处理任务数、每小时有效任务量等

## 安装

```bash
# 安装依赖
pip install -r requirements.txt
```

## 使用

### CLI工具

```bash
# 系统健康检查
python -m zzcore.cli health

# 资源状态
python -m zzcore.cli resource status

# 模型注册表
python -m zzcore.cli model registry

# 提交任务
python -m zzcore.cli task submit

# 任务列表
python -m zzcore.cli task list
```

### FastAPI服务

```bash
# 启动服务
cd zzcore/src
python -m zzcore.api.app

# 或直接运行
python -m uvicorn zzcore.api.app:app --host 127.0.0.1 --port 8766
```

### API接口

```bash
# 健康检查
curl http://localhost:8766/health

# 获取资源状态
curl http://localhost:8766/api/zzcore/v1/resource

# 获取模型列表
curl http://localhost:8766/api/zzcore/v1/model
```

## 评估指标

| 指标 | 意义 | 目标 |
|------|------|------|
| 每GB内存处理任务数 | 硬件利用效率 | ≥10任务/GB |
| 每小时有效任务量 | 系统生产效率 | ≥100任务/小时 |
| 每元AI成本获得的询盘 | 获客效率 | ≥5询盘/元 |
| 每万元订单的AI成本 | 成交效率 | ≤500元/万元 |
| AI净贡献利润 | 最终商业价值 | >0 |

## 项目结构

```
zzcore/
├── src/
│   └── zzcore/
│       ├── __init__.py           # 包初始化
│       ├── __main__.py           # CLI入口
│       ├── cli.py                # CLI实现
│       ├── api/                  # FastAPI服务
│       │   ├── __init__.py
│       │   ├── app.py            # FastAPI应用
│       │   └── routes.py         # API路由
│       ├── models/               # 数据模型
│       │   ├── __init__.py
│       │   └── task.py           # Task/Resource/Model模型
│       ├── resources/            # 资源监控
│       │   ├── __init__.py
│       │   └── monitor.py        # ResourceMonitor
│       ├── services/             # 业务逻辑
│       │   └── __init__.py
│       └── tasks/                # 任务调度
│           └── __init__.py
├── requirements.txt
└── README.md
```

## 下一步开发

1. **任务调度引擎**：实现任务队列、优先级、并发控制
2. **模型共享网关**：多智能体共享模型，避免重复加载
3. **Polars性能测试**：接入真实ERP数据进行验证
4. **AI智管界面**：在前端实现资源管理中心
5. **商业交易协议**：定义智能体、商品、任务、佣金等数据标准

## 相关文档

- [ZZCore设计文档](../docs/ZZCORE_DESIGN.md)
- [会话接管日志](../HANDOVER.md)
- [开发进度](../PROGRESS.md)
- [已知问题](../KNOWN_ISSUES.md)
