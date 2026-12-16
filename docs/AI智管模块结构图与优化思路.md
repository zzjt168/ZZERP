# AI智管模块结构图与优化思路

> 生成日期：2026-12-16  
> 所属项目：泽众智管（ZZERP）

---

## 一、当前架构概览

### 1.1 核心定位

**AI智管 = AI经营指挥中心**  
让AI主动获客、持续开发、促进成交、创造利润

### 1.2 路由结构

```
/ai/smart (AiSmartCenter.vue)
├── /ai/smart?tab=customer     → AI客户宝 (AiCustomerHome.vue) [默认]
├── /ai/smart?tab=coding       → 编程中心 (ProgrammingCenter.vue)
├── /ai/smart?tab=skills       → 功能中心 (开发中)
├── /ai/smart?tab=agents       → 智能体 (开发中)
└── /ai/smart?tab=tasks        → 任务中心 (开发中)
```

### 1.3 底部导航栏配置

**文件位置**：`web/src/layouts/bottomTabs.js`

```javascript
{ key: 'ai_smart', label: 'AI智管', to: '/ai/smart', match: (p) => p === '/ai/smart' || p.startsWith('/ai/smart/') }
```

- ✅ 替换了原来的 `Coder` 底部导航
- ✅ 使用蓝色高亮设计（`ai-highlight` 样式）
- ✅ Monitor 图标

---

## 二、模块结构图

### 2.1 一级结构（AiSmartCenter.vue）

```
AiSmartCenter.vue
├── 顶部标题栏
│   ├── 标题：AI智管 · 经营指挥中心
│   └── 副标题：让AI主动获客、持续开发、促进成交、创造利润
│
└── 二级选项卡 (el-tabs)
    ├── ① AI客户宝 (active by default)
    │   └── <AiCustomerHome />
    │
    ├── ② 编程中心
    │   └── <ProgrammingCenter />
    │
    ├── ③ 功能中心 ⚠️ (开发中)
    │   └── 占位符组件
    │
    ├── ④ 智能体 ⚠️ (开发中)
    │   └── 占位符组件
    │
    └── ⑤ 任务中心 ⚠️ (开发中)
        └── 占位符组件
```

### 2.2 AI客户宝结构（AiCustomerHome.vue）

```
AiCustomerHome.vue
├── 顶部经营数据仪表盘 (grid-4)
│   ├── 卡片1：客户总数 (蓝色)
│   ├── 卡片2：55天活跃客户 (蓝色)
│   ├── 卡片3：55天沉睡客户 (红色高亮)
│   └── 卡片4：历史订单总数 (绿色)
│
├── 今日AI经营战报
│   ├── 新增客户
│   ├── 新增订单
│   ├── 订单利润 (绿色)
│   ├── AI贡献利润 (绿色)
│   ├── AI投入成本
│   └── AI ROI (绿色，高亮)
│
├── 55天沉睡客户列表
│   ├── 表头：客户名称 | 最后成交 | 历史利润 | 操作
│   └── "一键激活"按钮
│
└── 销售业绩TOP10
    ├── 表头：排名 | 销售员 | 订单数 | 总金额 | 利润
    └── 降序排列（按利润）
```

### 2.3 编程中心结构（ProgrammingCenter.vue）

```
ProgrammingCenter.vue
├── 顶部状态栏
│   ├── 后端连接状态指示器 (圆点)
│   ├── 编程中心标题
│   └── 刷新 / 地址设置按钮
│
├── 五个页签 (v-for TABS)
│   ├── ① 会话 (session)
│   │   ├── 节点选择
│   │   ├── 设备名输入
│   │   └── 连接会话按钮
│   │   └── 会话列表 (状态、创建时间、断开按钮)
│   │
│   ├── ② 节点 (node)
│   │   ├── 节点名 / 平台 / 位置输入
│   │   ├── 注册节点按钮
│   │   └── 节点列表 (节点ID、平台、位置、状态、心跳)
│   │
│   ├── ③ 任务 (task)
│   │   ├── 标题 / 命令 / 工作目录 / 优先级输入
│   │   ├── 创建任务按钮
│   │   └── 任务列表 (状态标签、创建时间、控制按钮)
│   │
│   ├── ④ 终端 (terminal)
│   │   └── <Terminal /> 组件
│   │
│   └── ⑤ OpenChamber (iframe)
│       └── iframe 嵌入 OpenChamber 页面
│
└── 地址设置弹窗 (el-dialog)
    ├── 工作台 API 输入
    ├── OpenChamber URL 输入
    └── 恢复默认 / 取消 / 保存按钮
```

---

## 三、优化思路

### 3.1 短期优化（1-2天）

#### ① 数据对接

**问题**：AI客户宝中的数据是硬编码的

```javascript
const metrics = ref({
  activeCustomers: 148,  // 应该从 API 获取
  dormantCustomers: 217,
  totalCustomers: 920,
  // ...
});
```

**优化方案**：
```javascript
async function loadMetrics() {
  try {
    const res = await axios.get('/api/ai/metrics');
    metrics.value = res.data;
  } catch (err) {
    console.error('加载经营数据失败:', err);
  }
}
```

**需要后端支持的接口**：
- `GET /api/ai/metrics` - 经营数据总览
- `GET /api/ai/dormant-customers` - 沉睡客户列表
- `GET /api/ai/top-sellers` - 销售业绩 TOP10
- `POST /api/ai/activate-all` - 一键激活沉睡客户
- `POST /api/ai/activate` - 激活单个客户

#### ② UI/UX 改进

**当前问题**：
- 沉睡客户卡片使用了错误的图标 `<TrendingUp />`（应该是 `<User />`）
- 报表项缺少 `TrendingUp` 图标导入

**修复代码**：
```vue
<!-- AiCustomerHome.vue 第67-75行 -->
<el-icon><User /></el-icon> <!-- 修正为 User 图标 -->
<el-icon><TrendingUp /></el-icon> <!-- 添加 TrendingUp 导入 -->
```

```javascript
// 导入语句
import { Monitor, User, Box, TrendingUp, Plus, Refresh } from '@element-plus/icons-vue';
```

#### ③ 占位模块快速开发

**功能中心（skills）**：
```
- AI能力列表
  - 智能对话
  - 数据分析
  - 客户画像
  - 销售预测
  - 自动报告
- 能力调用配置
- 用量统计
```

**智能体（agents）**：
```
- AI员工列表
  - 客户经理
  - 销售助理
  - 数据分析师
  - 客服专员
- 智能体配置
  - 角色定义
  - 行为规则
  - 知识库绑定
- 执行日志
```

**任务中心（tasks）**：
```
- 任务列表
  - 实时任务
  - 定时任务
  - 批量任务
- 任务详情
  - 执行进度
  - 日志输出
  - 结果文件
- 任务模板
```

### 3.2 中期优化（1-2周）

#### ① 指标体系完善

**经营仪表盘扩展**：

| 指标分类 | 当前指标 | 建议新增 |
|---------|---------|---------|
| 客户 | 客户总数、活跃客户、沉睡客户 | 新增客户增长率、客户流失率、客户活跃度分布 |
| 销售 | 订单总数、今日新增订单 | 周/月环比、客单价、复购率 |
| 利润 | 历史利润、今日利润 | 利润率、毛利额、AI ROI |
| 客服 | - | 响应时间、解决率、满意度 |
| 库存 | - | 库存周转率、滞销库存占比 |

#### ② 智能建议系统

**在每个模块添加 AI 洞察卡片**：

```
┌────────────────────────────────────────┐
│ 💡 AI 智能建议                         │
├────────────────────────────────────────┤
│ 1. 7天内有 12 家沉睡客户有复购潜力    │
│    → 建议发送优惠券激活               │
│                                        │
│ 2. 贺青山本周订单下降 35%             │
│    → 建议联系了解客户需求             │
│                                        │
│ 3. 客单价低于平均水平 20%             │
│    → 建议推荐高客单价商品             │
└────────────────────────────────────────┘
```

**实现方式**：
```javascript
// AI洞察 API
async function loadAiInsights() {
  const res = await axios.get('/api/ai/insights');
  insights.value = res.data; // [{ title, content, action }]
}
```

#### ③ 沉睡客户激活流程

**当前**：点击"激活"按钮 → 发送客户激活请求

**优化**：AI 智能激活策略

```
1. 分析客户历史行为
   ├─ 近30天浏览记录
   ├─ 过去订单偏好
   └─ 最近沟通内容

2. 生成个性化话术
   ├─ 针对产品类型
   ├─ 针对价格敏感度
   └─ 针对购买周期

3. 选择唤醒渠道
   ├─ 微信消息（首选）
   ├─ 短信（次选）
   └─ 电话（高价值客户）

4. 发送并跟踪效果
   ├─ 记录发送时间
   ├─ 跟进阅读/回复
   └─ 记录成交结果
```

**伪代码实现**：
```javascript
async function activateCustomer(customerId) {
  // 1. 分析客户
  const analysis = await axios.get(`/api/ai/customer/${customerId}/analysis`);
  
  // 2. 生成话术
  const message = await axios.post('/api/ai/message/generate', {
    customerId,
    channel: 'wechat',
    purpose: 'activate'
  });
  
  // 3. 发送消息
  await axios.post('/api/message/send', {
    to: customerId,
    content: message.content,
    channel: message.channel
  });
  
  // 4. 记录激活事件
  await axios.post('/api/ai/activation/log', {
    customerId,
    action: 'activate',
    result: 'sent'
  });
  
  // 5. 更新列表
  await loadDormantCustomers();
}
```

### 3.3 长期优化（1个月+）

#### ① 完整 AI 智能体系统

**智能体架构**：

```
┌─────────────────────────────────────────────────────────┐
│                     AI 智能体系统                        │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  [客户经理智能体] ──→ [客户资料] → [销售策略] → [成交] │
│  [数据分析师智能体] ──→ [销售数据] → [趋势预测] → [预警]│
│  [客服智能体] ──→ [客户咨询] → [FAQ匹配] → [自动回复]  │
│  [市场洞察智能体] ──→ [竞品数据] → [市场分析] → [建议] │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

**每个智能体包含**：
- **角色定义**：职责、目标、知识库
- **能力清单**：可执行的操作
- **触发条件**：何时启动
- **执行流程**：步骤、决策点
- **反馈机制**：结果评估、持续学习

#### ② 智能任务调度系统

**任务类型**：

| 任务类型 | 触发方式 | 执行频率 | 优先级 | 示例 |
|---------|---------|---------|-------|------|
| 实时任务 | 用户触发 | 单次 | 高 | 激活单个客户 |
| 定时任务 | Cron | 每日/每周 | 中 | 沉睡客户批量激活 |
| 事件驱动 | API回调 | 按需 | 可变 | 新订单通知 → 发货提醒 |
| 批量任务 | 用户触发 | 批量 | 低 | 导入客户数据 |

**调度器设计**：
```javascript
// 伪代码
class TaskScheduler {
  async schedule(task) {
    if (task.type === 'timed') {
      cron.schedule(task.cron, () => this.execute(task));
    } else if (task.type === 'event') {
      eventBus.on(task.event, () => this.execute(task));
    } else if (task.type === 'batch') {
      await this.batchExecute(task);
    }
  }
  
  async execute(task) {
    // 1. 检查资源
    // 2. 执行命令
    // 3. 记录日志
    // 4. 更新状态
  }
}
```

#### ③ 数据可视化中心

**推荐可视化组件**：

| 指标类型 | 推荐图表 | 说明 |
|---------|---------|------|
| 趋势 | 折线图/面积图 | 客户数、订单量、利润随时间变化 |
| 分布 | 柱状图/饼图 | 客户分布、商品分类、区域占比 |
| 关系 | 散点图/气泡图 | 客单价 vs 复购率 |
| 排行 | 条形图 | TOP10 销售员、TOP10 商品 |
| 地理 | 地图 | 客户地域分布 |
| 预测 | 带置信区间折线图 | 销售预测、需求预测 |

**实现示例**：
```vue
<!-- 使用 ECharts 或 Chart.js -->
<template>
  <div class="ai-chart">
    <ve-pie :data="chartData" :settings="chartSettings" />
  </div>
</template>

<script setup>
import { VePie } from 'vue-echarts';

const chartData = computed(() => ({
  xAxis: ['贺青山', '王经理', '王好', '李蓉', '裴珩'],
  yAxis: [388960.22, 271524.43, 190377.91, 184167.32, 128392.30],
  colors: ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C', '#909399']
}));
</script>
```

#### ④ AI 模型集成

**可集成的模型**：

| 模型类型 | 用途 | 数据源 | 预期效果 |
|---------|------|-------|---------|
| 客户分群模型 | 客户画像、精准营销 | 历史订单、浏览记录 | 提高转化率 20%+ |
| 销售预测模型 | 需求预测、库存优化 | 历史销售、季节因素 | 减少库存 15%+ |
| 情感分析模型 | 客户评价分析、客服质检 | 微信聊天、评价内容 | 提升满意度 10%+ |
| 图像识别模型 | 商品识别、单据OCR | 商品图片、扫描件 | 提高效率 30%+ |

**集成方式**：
```javascript
// 使用 Transformers.js 或 ONNX Runtime
import { pipeline } from '@xenova/transformers';

// 客户情感分析
async function analyzeCustomerSentiment(text) {
  const classifier = await pipeline('sentiment-analysis');
  const result = await classifier(text);
  return result; // [{ label: 'POSITIVE', score: 0.95 }]
}

// 客户分群
async function clusterCustomers(customers) {
  const response = await axios.post('/api/ai/cluster', { customers });
  return response.data; // { clusters: [...] }
}
```

---

## 四、技术规划

### 4.1 前端技术栈

| 模块 | 技术 | 说明 |
|-----|------|------|
| 框架 | Vue 3 + TypeScript | 现有栈，继续使用 |
| 状态管理 | Pinia | 现有栈，继续使用 |
| 路由 | Vue Router | 现有栈，继续使用 |
| UI 组件 | Element Plus | 现有栈，继续使用 |
| 图表 | ECharts | 用于数据可视化 |
| 富文本 | TinyMCE | 编程中心代码编辑器 |
| 实时通信 | WebSocket | 任务状态推送、智能体通知 |

### 4.2 后端 API 设计

**推荐 RESTful 规范**：

```
GET    /api/ai/metrics              # 经营数据总览
GET    /api/ai/dormant-customers    # 沉睡客户列表
POST   /api/ai/activate-all         # 一键激活
POST   /api/ai/customer/:id/analyze # 客户分析
GET    /api/ai/top-sellers          # 销售业绩 TOP10
GET    /api/ai/insights             # AI 洞察
GET    /api/ai/sales-predict        # 销售预测
POST   /api/ai/message/generate     # 生成话术
GET    /api/ai/tasks                # 任务列表
POST   /api/ai/tasks                # 创建任务
```

### 4.3 数据流架构

```
┌─────────────────────────────────────────────────────────┐
│                    用户界面层 (Vue)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ AI客户宝     │  │ 编程中心     │  │ 智能体系统   │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                    业务逻辑层 (API)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ 经营分析API  │  │ 任务管理API  │  │ 智能体API    │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                    数据层 (Database)                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ 业务数据库   │  │ 操作日志     │  │ 模型训练数据 │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                   AI 模型层 (LLM)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ 客户分群模型 │  │ 销售预测模型 │  │ 情感分析模型 │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────┘
```

---

## 五、优先级建议

### 5.1 第一优先级（立即执行）

- [ ] **修复 UI Bug**
  - 修复 `TrendingUp` 图标导入问题
  - 修复沉睡客户卡片图标错误
  - 修复缺少的 `trending-up` 图标引用

- [ ] **数据对接**
  - 实现 `/api/ai/metrics` 接口
  - 实现 `/api/ai/dormant-customers` 接口
  - 实现 `/api/ai/top-sellers` 接口

- [ ] **占位模块快速开发**
  - 功能中心：AI能力列表页
  - 智能体：AI员工管理页
  - 任务中心：任务执行页

### 5.2 第二优先级（1周内）

- [ ] **智能建议系统**
  - AI洞察卡片组件
  - 洞察数据接口
  - 洞察操作联动

- [ ] **沉睡客户激活流程**
  - 客户分析 API
  - 话术生成 API
  - 激活执行流程

- [ ] **数据可视化**
  - 选择图表库（ECharts/Chart.js）
  - 基础图表组件
  - 指标图表集成

### 5.3 第三优先级（1个月内）

- [ ] **智能体系统**
  - 智能体架构设计
  - 核心智能体开发（客户经理、数据分析师）
  - 智能体调度系统

- [ ] **任务调度系统**
  - 任务类型设计
  - 调度器实现
  - 任务执行引擎

- [ ] **AI 模型集成**
  - 选择初始模型（推荐：客户分群）
  - 模型训练流程
  - 模型推理 API

---

## 六、风险与挑战

### 6.1 技术风险

| 风险 | 影响 | 缓解措施 |
|-----|------|---------|
| AI模型响应慢 | 用户体验差 | 添加加载状态、缓存结果、异步处理 |
| AI模型不准确 | 误导用户 | 添加置信度显示、人工复核机制 |
| 数据安全 | 法律风险 | 数据脱敏、权限控制、审计日志 |

### 6.2 业务风险

| 风险 | 影响 | 缓解措施 |
|-----|------|---------|
| 用户不信任 AI | 功能弃用 | 透明化 AI 决策过程、提供人工干预 |
| AI替代人工 | 员工抵触 | 定位为"AI助手"而非"AI替代" |
| 成本超支 | 财务压力 | 阶段性投入、ROI 监控 |

---

## 七、成功指标

### 7.1 用户满意度

- AI客户宝使用率 > 50%
- AI建议点击率 > 20%
- 用户满意度 > 80%

### 7.2 业务价值

- 沉睡客户激活率 > 15%
- AI ROI > 10x
- 销售预测准确率 > 85%

### 7.3 技术指标

- 页面加载时间 < 2s
- API 响应时间 < 500ms
- 系统可用性 > 99.9%

---

## 八、附录

### 8.1 相关文件清单

| 文件路径 | 说明 |
|---------|------|
| `web/src/views/AiSmartCenter.vue` | AI智管主页面 |
| `web/src/views/AiCustomerHome.vue` | AI客户宝 |
| `web/src/views/ProgrammingCenter.vue` | 编程中心 |
| `web/src/layouts/bottomTabs.js` | 底部导航配置 |
| `web/src/router/index.js` | 路由配置 |
| `web/src/config/menu.js` | 菜单配置 |

### 8.2 关键代码片段

**底部导航配置**：
```javascript
{ key: 'ai_smart', label: 'AI智管', to: '/ai/smart', match: (p) => p === '/ai/smart' || p.startsWith('/ai/smart/') }
```

**路由跳转**：
```vue
<el-tab-pane :name="tab.key" @click="switchTab(tab.key)">
```

**数据绑定**：
```vue
<div class="metric-value">{{ metrics.totalCustomers }}</div>
```

---

## 九、版本历史

- **v0.1** (2026-12-16)：AI智管模块上线，包含 AI客户宝、编程中心、占位模块
- **v0.2** (计划)：修复 UI Bug，数据对接
- **v0.3** (计划)：智能建议系统、沉睡客户激活流程
- **v1.0** (计划)：完整智能体系统、任务调度系统、AI模型集成

---

**文档生成时间**：2026-12-16  
**作者**：OpenClaw AI Agent  
**审核人**：__________
