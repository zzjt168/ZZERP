// ZZMarketing 菜单项配置
// 文件位置：web/src/config/menu.js

// 在 group('ai_customer', 'AI客户宝', Monitor, [...]) 中添加以下项：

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
    // ← 新增：ZZMarketing 营销网关
    { 
      id: 'ai_customer_marketing', 
      title: 'ZZMarketing营销网关', 
      legacy: '', 
      view: true, 
      path: '/ai/customer/marketing', 
      name: 'ZZMarketing',
      // 权限控制：erp.marketing.read(读取), erp.marketing.write(读写)
      perms: ['erp.marketing.read', 'erp.marketing.write']
    },
  ]),
], { crumb: 'AI客户宝', path: '/ai/customer', name: 'AICustomerBusiness', view: true }),
