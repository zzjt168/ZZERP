# AI Factory · 算力工厂（Q3）

> **升级**：从「AI 工位」→ **AI 算力工厂**  
> **铁律**：任何硬件不能空闲，任何 AI 不能空闲——但必须**分车道**，禁止叠到黑屏。  
> **共同目标**：提高 ZZERP 对管家婆的真实替代率，直到泽众集团稳定脱离管家婆。  
> **裁决**：`DEC-0010` · 衔接 `WARTIME_Q3.md` / `HARDWARE_CAPACITY.md`

---

## 四层架构

### L1 · 云端 AI（思考）— 不占本机 GPU

| AI | 工作 |
|----|------|
| ChatGPT | 产品、架构、Review、决策 |
| Claude | 业务分析、流程梳理 |
| Gemini | 行业研究、竞品分析 |

特点：推理深、上下文长、不占 GPU。

### L2 · 本地大模型（生产）— 全在本机

| 模型 | 工作 |
|------|------|
| oMLX 主模型 | 主推理、Agent 调度 |
| Ollama Qwen | 中文业务助手 |
| DeepSeek（本地） | Routing、规则推理 |
| nomic-embed | 全站 Embedding、RAG |

只做生产任务，不负责联网研究。

### L3 · 视觉 AI（独立车道）

| 工位 | 建议 |
|------|------|
| ComfyUI / Draw Things | 图片生成与批处理（**禁与 oMLX 同载 Wan**） |
| OCR | 发票、合同、快递单 |
| PDF 解析 | 合同、报价单结构化 |

视觉任务不得拖垮业务推理。

### L4 · 自动化工位

| 角色 | 职责 |
|------|------|
| **Marvis = Automation Engineer** | 安装·升级模型·清盘·检内存·重启异常·Hardware Daily Report |
| **OpenClaw** | 派活 / 收日报 / 空闲领活 |
| **AIOps** | 24h 工厂稳定：可用率·利用率·延迟·CZ 支撑率 |

---

## 新增永久工位

### RAG Engineer
新文档入库 · 删旧版 · 版本索引 · 知识冲突检测。  
手册一改，AI 自动知道。

### Benchmark Engineer
每日同题跑 ChatGPT / Claude / Gemini / Qwen / DeepSeek → 准确率·速度·Token·成本 → **动态推荐**今日谁干哪类活。

### AIOps（永久）
不是开发、不是业务。只保证工厂 24h 绿。

每日四指标：

1. **AI 可用率** Availability  
2. **模型利用率** Utilization  
3. **平均响应时间** Latency  
4. **Customer Zero 支撑率**（今天多少业务由 AI 完成）

---

## Marvis 下一阶段安装清单

1. 统一模型注册中心（自动发现 / 注册 / 状态）  
2. 统一日志中心（Ollama · oMLX · Marvis · OpenClaw）  
3. 性能监控（CPU/内存/磁盘/加载时间/延迟）  
4. 模型缓存管理（清长期不用）  
5. 一键恢复脚本（新机恢复整个工厂）

权威实现入口：

```bash
PYTHONPATH=. python scripts/ai_center.py factory
PYTHONPATH=. python scripts/ai_center.py factory --hardware-report
bash scripts/ai_factory_recover.sh --help
```

老板看：`/ai` → **Factory**（不用登录终端）

---

## Q3 终局状态

- 云端：决策 / 研究 / 架构  
- 本地：业务处理 / RAG / 推理  
- 视觉：图 / 视频 / OCR（独立车道）  
- 自动化：安装 / 维护 / 调度 / 监控  
- **唯一成功标准**：管家婆真实替代率持续上升
