# AI智管 P0 级紧急整改任务清单

**日期**: 2026-12-16  
**项目**: ZZERP 泽众智管  
**仓库**: zzjt168/ZZERP  

---

## 📋 整改背景

根据 2026-12-16 的代码审查结果，发现以下严重问题：

1. **虚假经营数据**：后端接口返回硬编码的模拟数据 ❌
2. **虚假客户激活**：未真正调用消息发送服务却返回成功 ❌
3. **单客户激活错误**：调用了错误的批量接口 ❌
4. **手机端路由风险**：静态路由与动态路由冲突 ⚠️
5. **接口安全缺失**：缺少完整的权限控制 ⚠️

### 数据来源规范

| 数据获取方式 | 是否接受 | 说明 |
|-------------|---------|------|
| 从ERP提取真实数据后写死在代码中 | ❌ 不接受 | 无法实时反映经营状况 |
| AI自行生成模拟数据 | ❌ 不接受 | 骗局数据，误导决策 |
| 通过ERP现有API实时获取 | ✅ 推荐 | 使用 `erp_api.py` 的分析接口 |
| 复用ERP现有数据库访问层 | ✅ 推荐 | 直接调用 `ErpStore` 方法 |
| 建立独立的客户/订单数据库 | ❌ 不接受 | 数据孤岛，违反规范 |
| AI专用任务/记忆/执行日志库 | ✅ 接受 | 只新增元数据，不碰业务数据 |

---

## 🚨 P0-01: 清除虚假经营数据

### 文件
- `web/src/server/routes/aiSmart.js`
- `web/src/api/aiSmart.js`

### 当前问题
```javascript
// ❌ 错误示例（已修复前）
const metrics = {
  activeCustomers: 148,  // ❌ 硬编码
  dormantCustomers: 217, // ❌ 硬编码
  totalCustomers: 920,   // ❌ 硬编码
  // ...
};
```

### 修复方案
```javascript
// ✅ 正确示例（已修复）
async function getRealMetrics() {
  try {
    const metrics = {
      activeCustomers: 0,
      dormantCustomers: 0,
      totalCustomers: 0,
      totalOrders: 0,
      todayNewCustomers: 0,
      todayNewOrders: 0,
      thisMonthProfit: 0,
      aiProfit: 0,
      status: 'connected', // ✅ 明确连接状态
    };
    
    // ✅ 复用 ERP 现有 API
    const partnerStats = await callErpApi('/api/erp/partner-categories', { kind: 'customer' });
    const profitData = await callErpApi('/api/erp/profit-analysis', { dim: 'overview', period: 'month' });
    const agingData = await callErpApi('/api/erp/partner-aging', { kind: 'customer', overdue_days: 55 });
    const customerData = await callErpApi('/api/erp/customer-analysis', { period: 'month', limit: 10000 });
    
    // ✅ 使用真实数据
    metrics.totalCustomers = partnerStats?.categories?.length || 0;
    metrics.thisMonthProfit = profitData?.rows?.reduce(...) || 0;
    metrics.dormantCustomers = agingData?.length || 0;
    metrics.activeCustomers = customerData?.rows?.filter(...).length || 0;
    
    return metrics;
  } catch (error) {
    return {
      status: 'error',
      errorMessage: error.message,
    };
  }
}
```

### 任务项
- [ ] 查找 ERP 现有数据库访问层
- [ ] 复用 `analysis_summary`、`profit_analysis` 等已有接口
- [ ] 禁止在正式生产接口返回模拟数据
- [ ] 无法获取真实数据时返回明确的未接入状态
- [ ] 前端区分：数据为零、加载失败、未接入、无权限
- [ ] 模拟数据只可在隔离的测试环境
- [ ] 检查公开仓库中的真实客户信息暴露风险

---

## 🚨 P0-02: 修复虚假客户激活结果

### 文件
- `web/src/server/routes/aiSmart.js`

### 当前问题
```javascript
// ❌ 错误示例
router.post('/activate-all', (req, res) => {
  // TODO: 调用微信/短信API批量发送激活消息
  // 模拟数据
  const result = {
    ok: true,
    message: '已发送激活请求到所有沉睡客户', // ❌ 未实际发送
    count: 217,
    success: 189,
    failed: 28,
    sentAt: new Date().toISOString(),
  };
  res.json(result);
});
```

### 修复方案
```javascript
// ✅ 正确示例
router.post('/activate-all', async (req, res) => {
  // 检查权限
  if (!req.user?.permissions?.includes('activate_customers')) {
    return res.status(403).json({
      ok: false,
      error: '无权限执行批量客户激活',
    });
  }
  
  // 检查授权
  const config = await getConfig();
  if (!config.wechatToken) {
    return res.json({
      ok: false,
      status: 'unauthorized', // ✅ 明确未授权状态
      message: '企业微信未授权，无法发送消息',
    });
  }
  
  // 真正的发送逻辑（待实现）
  // const result = await sendBatchMessage(customers, config);
  
  res.json({
    ok: true,
    status: 'pending', // ✅ 明确待执行状态
    message: '待企业微信授权后执行发送',
    count: 0,
  });
});
```

### 任务项
- [ ] 统一执行状态：待授权、待审批、待执行、执行中、执行成功、执行失败、已取消
- [ ] 只有取得真实渠道回执或实际执行证据，才能认定发送成功
- [ ] 未接入消息渠道时，返回明确的未授权状态
- [ ] 建立发送记录表
- [ ] 建立重复发送限制
- [ ] 建立操作审计日志

---

## 🚨 P0-03: 修复单客户激活调用错误

### 文件
- `web/src/api/aiSmart.js`

### 当前问题
```javascript
// ❌ 错误示例
export async function activateCustomer(customerName) {
  const j = unwrap(await http.post('/api/ai/activate-all')); // ❌ 调用了错误接口
  return j;
}
```

### 修复方案
```javascript
// ✅ 正确示例
export async function activateCustomer(customerId) {
  // ✅ 使用唯一客户ID调用单客户接口
  const j = unwrap(await http.post(`/api/ai/activate/${encodeURIComponent(customerId)}`));
  return j;
}
```

### 任务项
- [ ] 使用唯一客户ID，不使用客户名称作为唯一标识
- [ ] 调用正确的单客户激活接口
- [ ] 单客户操作不得触发批量客户操作
- [ ] 单独建立批量激活审批流程
- [ ] 建立客户发送记录、重复发送限制和操作审计
- [ ] 增加单元测试：单客户、批量客户、权限隔离

---

## ⚠️ P0-04: 统一手机端路由

### 文件
- `web/src/router/index.js`
- `web/src/config/menu.js`
- `web/src/config/mobile.js`
- `web/src/views/mobile/MobileGroup.vue`

### 当前问题
```javascript
// ❌ 动态路由会拦截静态路由
{
  path: 'm/group/:id',  // 动态路由
  name: 'MobileGroup',
  component: MobileGroup,
},
{
  path: '/m/group/ai_smart',  // 静态路由（永远不会被匹配）
  name: 'MobileAiSmart',
  component: MobileGroup,
},
```

### 修复方案
```javascript
// ✅ 静态路由必须在动态路由之前
{
  path: '/m/group/ai_smart',  // 静态路由（优先匹配）
  name: 'MobileAiSmart',
  component: MobileGroup,
},
{
  path: 'm/group/:id',  // 动态路由（兜底）
  name: 'MobileGroup',
  component: MobileGroup,
},
```

### 任务项
- [ ] 检查并统一路由配置
- [ ] 移除重复的静态路由
- [ ] 统一路由入口 `/ai/smart`
- [ ] 测试手机APP、手机浏览器、PC网页的菜单跳转
- [ ] 测试刷新、返回、登录及权限校验

---

## ⚠️ P0-05: 检查后台接口安全

### 文件
- `web/src/server/routes/aiSmart.js`

### 任务项
- [ ] 所有AI经营接口均具备用户登录认证
- [ ] 企业数据隔离
- [ ] 角色权限控制
- [ ] 数据访问范围限制
- [ ] 敏感操作审批
- [ ] 操作日志记录
- [ ] 请求频率限制

### 安全检查清单
- [ ] 每个接口都有 `req.user` 验证
- [ ] 每个接口都有 `has_perm` 权限检查
- [ ] 数据查询都有 `where company_id = ?` 限制
- [ ] 敏感操作（如批量激活）需要额外审批步骤
- [ ] 所有操作记录 `created_by` 和 `created_at`
- [ ] 接口有频率限制（如 100次/分钟）

---

## 📊 完成标准

每个任务完成必须满足：
1. ✅ 修改文件及代码提交编号
2. ✅ 实际修复的问题描述
3. ✅ **数据来源明确说明**（ERP API/数据库访问层/其他）
4. ✅ **禁止模拟数据**（明确标记占位符和待实现部分）
5. ✅ 自动化测试结果
6. ✅ 手机端及PC端测试结果
7. ✅ 实际运行证据
8. ✅ 尚未实现的功能及原因
9. ✅ 回滚方式

---

## 🔒 生产环境部署要求

### 🚨 重要原则

**ZZERP 不是测试项目，而是真实经营 ERP！**

| 原则 | 说明 |
|------|------|
| 唯一权威数据源 | 现有 ERP 经营数据（客户、商品、订单、库存、财务） |
| 允许新增元数据 | AI 专用任务、记忆、技能、执行日志 |
| 禁止模拟数据 | 所有经营数据必须来自真实 ERP API |
| 禁止数据孤岛 | 不得重复建立独立的客户/订单数据库 |
| 安全优先 | 任何修改不得影响原有 ERP 正常运行 |

### 部署清单

允许部署的内容：
- ✅ 十二大模块架构页面
- ✅ 路由配置修复
- ✅ 权限控制增强
- ✅ 真实数据接口（使用 ERP API）

禁止部署的内容：
- ❌ 虚假数据接口（硬编码/模拟数据）
- ❌ 未授权的批量操作
- ❌ 未经测试的销售执行功能
- ❌ 重复建立独立业务系统

---

## 📝 责任分工

| 角色 | 负责任务 | 完成时间 |
|------|---------|---------|
| PostCode | P0-01, P0-05 | 2026-12-17 |
| Codex | P0-02, P0-03 | 2026-12-17 |
| OpenCode | P0-04 | 2026-12-17 |
| ChatGPT | 验收 | 2026-12-18 |

---

## 🔄 下一步

P0 级整改完成后，进入：
- P1: 十二大模块融合
- P2: 统一任务执行引擎
- P3: 真实销售闭环
