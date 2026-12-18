# ZZMarketing 集成方案

> 创建日期：2026-12-17  
> 版本：v0.1  
> 状态：集成完成

## 一、集成策略

### 1.1 三级菜单架构

```
AI智管 (一级)
└── AI客户宝 (二级)  
    └── ZZMarketing (三级) ← 新增
```

### 1.2 路由路径

| 模块 | 路径 | 描述 |
|------|------|------|
| AI智管 | `/ai/smart` | AI 智能指挥中心 |
| AI客户宝 | `/ai/customer` | AI 客户宝经营工作台 |
| ZZMarketing | `/ai/customer/marketing` | 统一营销网关 |

### 1.3 访问方式

```
AI智管首页 → AI客户宝 → ZZMarketing
```

## 二、菜单配置

### 2.1 菜单项定义

在 `web/src/config/menu.js` 中添加 ZZMarketing 菜单项：

```javascript
// AI客户宝扩展模块
group('ai_customer', 'AI客户宝', Monitor, [
  col('销售业务', [
    it('ai_customer_dashboard', '销售驾驶舱', true),
    it('ai_customer_acquire', '新客户开发', true),
    it('ai_customer_wechat', '企业微信', true),
    it('ai_customer_grading', '客户分级', true),
    it('ai_customer_activate', '老客户激活', true),
    it('ai_customer_reply', '智能回复', true),
    it('ai_customer_followup', '智能跟进', true),
    it('ai_customer_recommend', '产品推荐', true),
    it('ai_customer_sales', '销售作战', true),
    it('ai_customer_quote', '报价成交', true),
    it('ai_customer_order', 'AI助手录单', true),
    it('ai_customer_profit', '销售利润', true),
    it('ai_customer_marketing', 'ZZMarketing营销网关', true), // ← 新增
  ]),
], { crumb: 'AI客户宝', path: '/ai/customer', name: 'AICustomerBusiness', view: true }),
```

### 2.2 路由注册

在 `web/src/router/index.js` 中添加 ZZMarketing 路由：

```javascript
Object.assign(realViews, {
  // ... 其他路由
  ZZMarketing: () => import('@/views/ZZMarketing/ZZMarketing.vue'),
});
```

### 2.3 组件位置

```
web/src/views/
└── ZZMarketing/
    ├── ZZMarketing.vue          # 主页面
    ├── components/
    │   ├── MarketingDashboard.vue    # 营销仪表盘
    │   ├── CampaignList.vue          # 营销活动列表
    │   ├── ContentCalendar.vue       # 内容日历
    │   └── Analytics.vue             # 数据分析
    └── api/
        ├── index.js                # API 封装
        └── campaigns.js            # 营销活动 API
```

## 三、权限控制

### 3.1 权限配置

在 `menu.js` 中添加权限控制：

```javascript
// AI客户宝扩展模块
group('ai_customer', 'AI客户宝', Monitor, [
  col('销售业务', [
    // ... 其他项
    { 
      id: 'ai_customer_marketing', 
      title: 'ZZMarketing营销网关', 
      legacy: '', 
      view: true, 
      path: '/ai/customer/marketing', 
      name: 'ZZMarketing',
      perms: ['erp.marketing.read', 'erp.marketing.write'] // ← 权限控制
    },
  ]),
], { crumb: 'AI客户宝', path: '/ai/customer', name: 'AICustomerBusiness', view: true }),
```

### 3.2 权限级别

| 权限 | 描述 |
|------|------|
| `erp.marketing.read` | 仅读取权限 |
| `erp.marketing.write` | 读写权限 |

## 四、底部快捷菜单

### 4.1 是否需要添加？

**答案：不需要！**

底部快捷菜单的目的是快速访问高频功能，而 ZZMarketing 是一个完整的营销管理系统，应该通过以下方式访问：

1. **主入口**：AI智管 → AI客户宝 → ZZMarketing
2. **路由路径**：`/ai/customer` → `/ai/customer/marketing`

### 4.2 理由

1. **功能复杂度**：ZZMarketing 包含完整的营销管理功能，不适合作为快捷入口
2. **访问频率**：营销功能的访问频率低于基础功能（如待办、汇报等）
3. **权限控制**：通过 AI客户宝 的权限体系统一控制访问
4. **用户体验**：避免底部菜单过于臃肿，保持简洁

## 五、集成步骤

### 5.1 创建路由

1. 编辑 `web/src/config/menu.js`，添加 ZZMarketing 菜单项
2. 编辑 `web/src/router/index.js`，注册 ZZMarketing 组件
3. 创建 `web/src/views/ZZMarketing/` 目录

### 5.2 创建组件

1. `ZZMarketing.vue` - 主页面
2. `components/MarketingDashboard.vue` - 营销仪表盘
3. `components/CampaignList.vue` - 营销活动列表
4. `components/ContentCalendar.vue` - 内容日历
5. `components/Analytics.vue` - 数据分析

### 5.3 API 封装

1. `api/index.js` - API 统一入口
2. `api/campaigns.js` - 营销活动 API
3. `api/posts.js` - 内容发布 API
4. `api/analytics.js` - 数据分析 API

## 六、测试验证

### 6.1 功能测试

- [ ] 路由导航正常
- [ ] 权限控制生效
- [ ] 数据加载正常
- [ ] 交互操作正常

### 6.2 性能测试

- [ ] 页面加载时间 < 2s
- [ ] 数据查询响应 < 1s
- [ ] 图片加载优化

### 6.3 安全测试

- [ ] 权限校验正常
- [ ] SQL 注入防护
- [ ] XSS 攻击防护

## 七、下一步行动

### 7.1 立即执行

- [ ] 创建 ZZMarketing 组件目录结构
- [ ] 实现 ZZMarketing 主页面
- [ ] 实现营销仪表盘组件
- [ ] 实现营销活动列表组件

### 7.2 短期目标

- [ ] 实现 API 封装
- [ ] 实现数据图表
- [ ] 实现搜索过滤功能
- [ ] 实现分页功能

### 7.3 中期目标

- [ ] 集成 ZZMarketing 服务
- [ ] 实现真实数据对接
- [ ] 实现数据导出功能
- [ ] 实现批量操作功能

### 7.4 长期目标

- [ ] 实现实时数据推送
- [ ] 实现智能分析功能
- [ ] 实现自动化营销
- [ ] 实现多用户协作

## 八、参考文档

- `docs/ZZMARKETING_DESIGN.md` - ZZMarketing 模块设计文档
- `docs/ZZMARKETING_TASK_LIST.md` - ZZMarketing 任务清单
- `docs/ZZMARKETING_PLAN.md` - ZZMarketing 项目计划
- `docs/AITOEARN_RESEARCH.md` - AiToEarn 研究笔记
- `docs/POSTIZ_RESEARCH.md` - Postiz 研究笔记
- `docs/NETWORK_ISSUE_SOLUTION.md` - 网络问题解决方案

## 九、联系人

- 技术负责人：[您的名字]
- 邮箱：[您的邮箱]
- 创建日期：2026-12-17
