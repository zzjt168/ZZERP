# AI 战时组织 · Q3 生产线

> **总目标**：泽众集团脱离管家婆，稳定运行 ZZERP。  
> **唯一成功标准**：今天又替代了管家婆哪些**真实业务**——不是新增多少框架。  
> **裁决**：`DEC-0009` · 衔接 `PROJECT_RULE_001` / `DEC-0008`  
> **刷新**：`python scripts/ai_center.py wartime`

---

## 生产线原则

1. **同一目标，不同工位** — 禁止多个 AI 做同一件事。  
2. **Customer Zero 唯一目标** — 不允许为平台而平台。  
3. **空闲即领活** — 任一 AI 连续 24 小时无明确任务 → 自动领取 Customer Zero backlog 最高优先级（Rule-002）。  
4. **日报必交** — 没有日报 = 当天无效工时。  
5. **老板看周报** — 替代率曲线 + 节约小时 + 痛点关闭数，不看代码行数。

---

## 工位表（禁止串岗抢活）

| AI | 战时角色 | 当前只做 | KPI | 禁止 |
|----|----------|----------|-----|------|
| **ChatGPT** | CPO + CAO | 日 Review CZ · 宪法闸门 · 集团/四流/Case 架构 · 产品化判断 · 控技术债 | 产品决策完成率 | 大段业务码 |
| **Cursor** | Chief Implementation | 泳道 A：销售·应收·应付·发票·集团法人·四流异常 | **管家婆替代率 73.1%→90%+** | 平台堆栈 |
| **Codex** | Verification | 现网破坏 · Case/Entity 字段遗漏 · 四流闭环 | 缺陷拦截率（Bug 不进生产） | 用 ChatGPT 账号 |
| **Claude** | Business Analyst | 泽众 vs 管家婆流程；删步骤；优化 | 业务优化建议采纳率 | **不写代码** |
| **Gemini** | Knowledge Research | SAP/Oracle/Odoo/金蝶/用友/管家婆「为何这么设计」 | 研究成果转化率 | 抄功能清单当目标 |
| **Qwen** | 中文业务 AI | 财务制度·中国发票·四流·经营知识库 | 中文知识库完整度 | 抢 Cursor 施工 |
| **DeepSeek** | Reasoning | Business Case / Entity Routing 推理 | 路由推理准确率 | 空泛建议无案例 |
| **OpenClaw** | Agent Orchestrator | 派活、收日报、空闲自动领 | 调度成功率 | 自己写业务大码 |
| **Ollama / 本地** | 24h 值班 | OCR·Embedding·搜索·RAG·向量 | 本地 AI 可用率 | 与 Comfy Wan 叠载 |
| **Marvis** | Hardware & Automation | 安装/保活本机 AI · 浏览器对拍 | 工位可用率 | oMLX 热时开 Wan |
| oMLX | 本机大模型底座 | 按需推理 | 服务可用 | 与 Wan 同载 |

保留辅岗（不抢主线）：QClaw 爬取 · WorkBuddy 审计 · Kodee 巡检 · Hermes。

硬件产能：`HARDWARE_CAPACITY.md` · 开机：`scripts/local_ai_wartime_boot.sh`

---

## AI Daily（每人每天）

落盘：`ai-center/daily/YYYY-MM-DD/<agent>.md`  
汇总：`ai-center/daily/YYYY-MM-DD/SUMMARY.md`（OpenClaw / Cursor 可生成）

模板见 `ai-center/daily/_AGENT_TEMPLATE.md`。

示例口径：

- ChatGPT：Review 了 2 个模块  
- Cursor：销售推进，替代率 +1.2%  
- Claude：采购仍有 4 个人工步骤  
- Gemini：SAP 销售 3 个可借鉴点  
- Codex：查 17 处变更，拦 2 个风险  
- DeepSeek：Entity Routing 推理准确率 92%

---

## AI Weekly（老板只看这个）

落盘：`ai-center/weekly/YYYY-Www.md`

必含：

| 项 | 例 |
|----|-----|
| 替代率 | 73% → 81% |
| AI 节约 | 46 小时 |
| 减少人工 | 38 次 |
| 关闭痛点 | 17 个 Customer Zero |

---

## Rule-002 · 24h 空闲自动领活

任一登记 AI 连续 **24 小时**无 `claimed`/`in_progress` 任务且无当日日报 →  
OpenClaw（或值班脚本）从 `customer-zero/backlog/BACKLOG.json` 取 **priority 最高且 status=open** 的项，自动派给该工位允许的任务类型。

```bash
PYTHONPATH=. python scripts/ai_center.py wartime --idle-check
```

---

## Cursor 本周硬指标

替代率：**73.1% → 90%+**  
只啃：销售 / 应收 / 应付 / 发票 / 集团法人 / 四流异常。
