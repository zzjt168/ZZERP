# Decision Log

> 机器 SSOT：`decisions/DECISION_LOG.json` · runtime 镜像 `runtime/decisions.json`
> Cursor **不得违反** must_not_violate。

## DEC-0001 · 2026-07-27

- **决定**：采用 ai-center/ 为 AI 组织接口；ChatGPT 任组织层
- **Owner**：ChatGPT
- **Reason**：老板不当传话筒；共享真相面
- **禁止违反**：
  - 绕过 ai-center 用聊天当任务权威

## DEC-0002 · 2026-07-27

- **决定**：建立 AI Organization Runtime（JSON 给 AI，Markdown 给人）
- **Owner**：ChatGPT
- **Reason**：静态文档不足以支撑多 AI 自治开发
- **禁止违反**：
  - 只改 md 不同步 runtime JSON
  - 把业务码塞进 ai-center/

## DEC-GJP-COPY · 2026-07-27

- **决定**：100% 复制管家婆交互与布局（无感切换）
- **Owner**：Boss
- **Reason**：降低培训成本；员工不用重新学位置
- **禁止违反**：
  - 擅自发明不同菜单位置/开单流程
  - 为“更好看”破坏对齐

## DEC-SSOT-HANDBOOK · 2026-07-26

- **决定**：docs/泽众ERP技术手册系统逆向重构.md 为公司应用技术指南唯一 SSOT
- **Owner**：Boss+Cursor
- **Reason**：禁止平行总手册打架
- **禁止违反**：
  - 另起总手册 v2
  - 知识与手册冲突不回写

## DEC-NO-FAKE-CUTOVER · 2026-07-27

- **决定**：replace_ready<100 禁止对外宣布正式停租
- **Owner**：Boss
- **Reason**：误停租是业务事故
- **禁止违反**：
  - 对外宣称已停租
  - 跳过真人试用周

## DEC-0003 · 2026-07-28

- **决定**：建立 AI Native / Project Brain（第五层 Intelligence）；实体用稳定 UUID；Merge 前必须回答四问
- **Owner**：ChatGPT
- **Reason**：共享机器可理解工程知识，不是共享 Markdown
- **禁止违反**：
  - AI 启动只读 README 不读 brain.json
  - 用文件名代替 entity UUID 作为跨 AI 引用
  - 答不出四问仍 Merge

## DEC-0004 · 2026-07-28

- **决定**：ZZERP 定位为 AI Native Business OS；卖 AI 员工不是卖 ERP；六层含 AI Employees；永远先服务泽众
- **Owner**：Boss+ChatGPT
- **Reason**：商业价值差一个数量级；ERP 只是第一步
- **禁止违反**：
  - 以功能数量定义产品价值
  - 未服务好泽众就对外售卖喧宾夺主
  - 助手级工具包装成 AI 员工对外收费
  - 另起与 docs/VISION.md 冲突的平行愿景

## DEC-0005 · 2026-07-28

- **决定**：进入 Product Native；建立 product/ 产品化层与产品宪法；泽众是第一位客户不是唯一客户
- **Owner**：ChatGPT
- **Reason**：决定卖软件还是卖项目；功能登记/多租户/可替换 AI/可配置收费
- **禁止违反**：
  - 违反 product/CONSTITUTION.md
  - 新功能不进 FEATURE_REGISTRY
  - 行业逻辑写死进 zezong 内核
  - 为当前方便做成不可百企复用的泽众专用死结

## DEC-0006 · 2026-07-28

- **决定**：PHASE 4 Customer Zero；ChatGPT=CPO+CAO；Measurable AI Native ERP；停止堆架构层；代码必须带 ROI
- **Owner**：ChatGPT
- **Reason**：最大风险是为了未来设计未来；成交/续费靠可量化价值
- **禁止违反**：
  - 继续加无成交贡献的架构层
  - 合入模块无 customer-zero/roi 卡片
  - 把泽众只当内部用户不当第一客户
  - 优先 Marketplace 规模化而忽视 Customer Zero

## DEC-0007 · 2026-07-28

- **决定**：集团经营用 Multi Legal Entity，不是 Multi Tenant；Business Case 中心；四流合一可报警；禁止备注当主体路由
- **Owner**：ChatGPT+Boss
- **Reason**：一个老板多法人是民企常态；管业务走对，不只管账记对；与管家婆分水岭
- **禁止违反**：
  - 把泽众/泽连/港源拆成互不可见租户
  - 用备注『泽连发』代替 Entity Routing
  - 先做凭证再补 Business Case / Legal Entity
  - 四流合一只写口号不落异常中心

## DEC-0008 · 2026-07-28

- **决定**：Project Rule-001：70% Customer Zero / 30% 产品+平台；主 KPI=管家婆替代率+Business Coverage；Q3 唯一目标=不依赖管家婆稳定跑 ZZERP；不下平台 TASK-0008
- **Owner**：ChatGPT+Boss
- **Reason**：底层能力已够；再堆框架则业务价值变慢；先替换经营方式再复制再卖
- **禁止违反**：
  - 精力倒置成平台优先
  - 以 Smoke/代码覆盖率当老板主 KPI
  - 无泳道 A 价值时继续加 Brain/Runtime/SDK 层
  - 宣称可停租但 replace_ready 未到 100

## DEC-0009 · 2026-07-28

- **决定**：AI 战时生产线：同一目标不同工位；KPI 按工位推 Customer Zero；Rule-002 24h空闲自动领 backlog；日报/周报制度
- **Owner**：ChatGPT
- **Reason**：AI 不要空闲，但不要做同一件事；共同产出=替代管家婆真实业务
- **禁止违反**：
  - 多 AI 抢同一任务
  - 为平台而平台
  - 以代码量当 KPI
  - 24h 无任务仍不领 Customer Zero 待办

## DEC-0010 · 2026-07-28

- **决定**：升级为 AI Factory 四层：云端思考/本地生产/视觉独立/自动化+AIOps；Marvis=Automation Engineer；新增 RAG与Benchmark；老板看 Hardware Daily
- **Owner**：ChatGPT+Boss
- **Reason**：吃满 M3 Ultra 但分车道；硬件与 AI 皆不可空闲；共同目标仍是管家婆替代率
- **禁止违反**：
  - 视觉 Wan 与 oMLX 同载
  - 用云端模型占本机 GPU 叙事
  - 无健康日报仍要求老板登终端查
  - 固定模型分配拒绝 Benchmark 动态推荐

## DEC-0011 · 2026-07-28

- **决定**：ERP Clone Pipeline：弃截图猜布局；Render HTML→page_assets→Vue；Clone Accuracy KPI；Marvis=ERP Clone Engineer
- **Owner**：ChatGPT
- **Reason**：源码复刻效率数量级高于截图猜；长期资产是 JSON+prompt
- **禁止违反**：
  - 以截图+AI猜布局作为默认主路径
  - 只收藏 HTML 不产 fields/components/prompt
  - 无 Clone Accuracy 仍凭感觉说一比一
