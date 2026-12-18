// ZZMarketing 路由注册
// 文件位置：web/src/router/index.js

// 在 realViews 对象中添加以下行：

Object.assign(realViews, {
  SmartTodo: () => import('@/views/SmartTodo.vue'),
  SmartReport: () => import('@/views/SmartReport.vue'),
  SmartCode: () => import('@/views/ProgrammingCenter.vue'),
  SmartAiOrder: () => import('@/views/AiOrder.vue'),
  SvcGuide: () => import('@/views/Onboarding.vue'),
  AbsorbGjp: () => import('@/views/AbsorbGjp.vue'),
  SealStamp: () => import('@/views/SealStamp.vue'),
  CostRecalc: () => import('@/views/CostRecalc.vue'),
  StockClosing: () => import('@/views/StockClosing.vue'),
  SystemBackup: () => import('@/views/SystemBackup.vue'),
  SystemInit: () => import('@/views/SystemInit.vue'),
  Overview: () => import('@/views/OverviewDashboard.vue'),
  AiSmartCenter: () => import('@/views/AiSmartCenter.vue'),
  AiCustomerHome: () => import('@/views/AiCustomerHome.vue'),
  EssenceRouter: () => import('@/views/smart/essence/EssenceRouter.vue'),
  AIGroupLeader: () => import('@/views/AIGroup/AIGroupLeader.vue'),
  AICustomerBusiness: () => import('@/views/AIGroup/AICustomerBusiness.vue'),
  AITaskCenter: () => import('@/views/AIGroup/AITaskCenter.vue'),
  AIAgentsCenter: () => import('@/views/AIGroup/AIAgentsCenter.vue'),
  AIFreefallCenter: () => import('@/views/AIGroup/AIFreefallCenter.vue'),
  AIRAGFlowCenter: () => import('@/views/AIGroup/AIRAGFlowCenter.vue'),
  AIMemoryCenter: () => import('@/views/AIGroup/AIMemoryCenter.vue'),
  AISkillsCenter: () => import('@/views/AIGroup/AISkillsCenter.vue'),
  AIAnalyticsCenter: () => import('@/views/AIGroup/AIAnalyticsCenter.vue'),
  AIProgrammingCenter: () => import('@/views/AIGroup/AIProgrammingCenter.vue'),
  AIGateCenter: () => import('@/views/AIGroup/AIGateCenter.vue'),
  AISystemMonitor: () => import('@/views/AIGroup/AISystemMonitor.vue'),
  // ← 新增：ZZMarketing 路由注册
  ZZMarketing: () => import('@/views/ZZMarketing/ZZMarketing.vue'),
});
