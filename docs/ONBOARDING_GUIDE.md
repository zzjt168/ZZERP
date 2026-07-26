# 新手入门（对齐管家婆四步精髓）

让新员工按固定顺序上手：**建档案 → 录期初 → 做业务 → 看报表**。

## 入口

| 入口 | 说明 |
|------|------|
| 工作台红钮「新手入门 · 四步上手」 | 首页一眼可见 |
| 服务 → 新手入门（`svc_guide`） | 与管家婆「服务」位一致 |
| AI智管 → 新手入门（`smart_onboard`） | badge「入门」 |

## 交互精髓（学自管家婆）

1. **总进度条**：四步一眼看清做到哪
2. **子任务 Tab**：建档案下分员工 / 商品 / 客户 / 供应商 / 科目
3. **为什么要做**：每条任务带说明（不是只丢菜单）
4. **去新增 / 去办理**：一键跳到真实模块开干
5. **我已完成 + 自动点亮**：有数据自动勾；也可手动勾，进度进库

## 铁律（页内常显）

- 销售开单不出库；采购开单不收货
- 库存变动只能仓库过账
- 草稿不过账不进库存/应收；过账才算数

## 实现

| 层 | 路径 |
|----|------|
| 步骤与自动检测 | `zezong/onboarding_guide.py` |
| API | `GET /api/erp/onboarding` · `POST /api/erp/onboarding/mark` |
| UI | `zezong/static/gjp_web.html` → `renderOnboardingGuide` |
| 样式 | `zezong/static/gjp_web.css`（`.ob-*`） |
| 进度落库 | setting `onboarding_progress`（按操作员分桶） |

业务闭环详解见 [`ERP_CORE_FLOW_AND_ER.md`](ERP_CORE_FLOW_AND_ER.md)。
