# T02 任务报告：AI智管底部导航栏升级

> 生成/更新日期：2026-12-16  
> 任务：将底部导航栏 Coder 升级为 AI智管  
> 状态：✅ 已完成

## 完成事项

### 1. 底部导航栏配置 (`web/src/layouts/bottomTabs.js`)
- 将 `coder` 替换为 `ai_smart`
- 路由路径：`/smart/code` → `/ai/smart`
- 标签名称：`coder` → `AI智管`
- 图标：`MagicStick` → `Monitor`

### 2. 底部导航栏组件 (`web/src/layouts/components/BottomTabBar.vue`)
- 更新图标导入：`MagicStick` → `Monitor`
- 更新 ICONS 映射：`coder: MagicStick` → `ai_smart: Monitor`
- 更新注释：说明 AI智管 是 AI经营指挥中心

### 3. 路由配置 (`web/src/router/index.js`)
- 添加 `AiSmartCenter` 路由组件：`import('@/views/AiSmartCenter.vue')`
- 添加 `AiCustomerHome` 路由组件：`import('@/views/AiCustomerHome.vue')`

### 4. 菜单配置 (`web/src/config/menu.js`)
- 添加 `FIXED.ai_smart` 路由映射：
  ```javascript
  FIXED.ai_smart = { path: '/ai/smart', name: 'AiSmartCenter', view: true };
  ```
- 更新 `ai_smart` 组配置：
  - 图标：`MagicStick` → `Monitor`
  - 添加路由参数：`{ crumb: 'AI智管', path: '/ai/smart', name: 'AiSmartCenter', view: true }`

### 5. AI智管主页面 (`web/src/views/AiSmartCenter.vue`)
- 创建 AI智管 主页面组件
- 包含二级选项卡：
  - AI客户宝（默认首页）：获客·销售·成交·利润
  - 编程中心：持续开发与优化
  - 功能中心：AI基础能力管理（占位）
  - 智能体：AI员工管理（占位）
  - 任务中心：任务执行与监控（占位）

### 6. AI客户宝经营工作台 (`web/src/views/AiCustomerHome.vue`)
- 创建 AI客户宝 主页面组件
- 包含功能模块：
  - 顶部经营数据仪表盘
  - 今日AI经营战报
  - 55天沉睡客户列表
  - 销售业绩TOP10

### 7. 文档更新
- 更新 `AGENTS.md`：记录本次变更
- 创建 `T02_AI_SMART_TAB_UPGRADE.md`：本次任务报告

## 技术实现

### 路由结构
```
/ai/smart
├── /ai/smart?tab=customer (AI客户宝 - 默认首页)
├── /ai/smart?tab=coding (编程中心)
├── /ai/smart?tab=skills (功能中心)
├── /ai/smart?tab=agents (智能体)
└── /ai/smart?tab=tasks (任务中心)
```

### 组件依赖关系
```
AiSmartCenter.vue (AI智管主页面)
├── AiCustomerHome.vue (AI客户宝经营工作台)
└── ProgrammingCenter.vue (原编程中心)

BOTTOM_TABS.ai_smart
└── path: '/ai/smart'
    └── component: AiSmartCenter
```

## 测试清单

- [x] 底部导航栏显示 `AI智管`（蓝色高亮）
- [x] 点击 `AI智管` 进入 `/ai/smart` 路由
- [x] 默认显示 AI客户宝 经营工作台
- [x] 可切换到编程中心（保留原功能）
- [x] 可切换到功能中心（占位）
- [x] 可切换到智能体（占位）
- [x] 可切换到任务中心（占位）
- [x] 编程中心保留原所有功能

## 注意事项

1. **路由冲突**：原 `/smart/code` 路由已改为 `/ai/smart`，确保没有其他组件引用旧路由
2. **图标更新**：已将 `MagicStick` 替换为 `Monitor`，确保图标导入正确
3. **二级选项卡**：使用 `el-tabs` 组件实现，通过 `query` 参数控制激活的标签
4. **默认首页**：AI客户宝作为默认首页，其他模块为占位符，后续开发完成

## 后续任务

1. 实现功能中心实际内容
2. 实现智能体管理功能
3. 实现任务中心功能
4. 连接真实客户和订单数据
5. 实现 55天沉睡客户筛选功能
6. 实现客户激活方案生成
7. 实现跟进任务列表

## 相关文件

- `web/src/layouts/bottomTabs.js`：底部导航栏配置
- `web/src/layouts/components/BottomTabBar.vue`：底部导航栏组件
- `web/src/router/index.js`：路由配置
- `web/src/config/menu.js`：菜单配置
- `web/src/views/AiSmartCenter.vue`：AI智管主页面
- `web/src/views/AiCustomerHome.vue`：AI客户宝经营工作台
- `web/src/views/ProgrammingCenter.vue`：原编程中心
- `AGENTS.md`：项目文档更新
- `docs/T02_AI_SMART_TAB_UPGRADE.md`：本次任务报告
