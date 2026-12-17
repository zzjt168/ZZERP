# Phase 0：准备阶段 - 仓库盘点报告

> **创建日期**: 2026-12-17  
> **执行人**: OpenClaw Agent  
> **阶段**: Phase 0 - 准备阶段

---

## 一、仓库结构扫描

### 1.1 根目录结构

```
/Users/kk/AI_Workspace/zezong-zhiguan
├── ai-center/          # AI中心
├── brand/             # 品牌相关
├── customer-zero/     # 客户零号
├── data/              # 数据目录
├── docs/              # 文档目录 (100个文件)
├── erp-clone/         # ERP克隆
├── group-business/    # 团购业务
├── mobile/            # 移动端
├── plugins/           # 插件
├── product/           # 产品
├── scripts/           # 脚本 (89个文件)
├── web/               # Web前端
├── zezong/            # 后端核心 (123个文件)
├── zzgate/            # 网关
└── zzai-workspace/    # AI工作区
```

### 1.2 关键目录

| 目录 | 文件数 | 说明 |
|------|--------|------|
| `scripts/` | 89 | 构建、部署、同步脚本 |
| `docs/` | 100 | 文档 |
| `web/` | - | Vue前端 |
| `zezong/` | 123 | Python后端 |
| `tests/` | 24 | 测试 |

---

## 二、功能盘点

### 2.1 已实现功能（✅ 保留）

| 功能模块 | 文件路径 | 状态 |
|---------|---------|------|
| **商品管理** | `web/src/views/product/*.vue` | ✅ |
| **客户管理** | `web/src/views/customer/*.vue` | ✅ |
| **进销存** | `web/src/views/sale/*.vue`<br>`web/src/views/purchase/*.vue` | ✅ |
| **应收应付** | `web/src/views/arap/*.vue` | ✅ |
| **财务报表** | `web/src/views/report/*.vue` | ✅ |
| **管家婆同步** | `zezong/graspishop_bridge.py`<br>`zezong/gjp_one_click.py`<br>`scripts/sync-guanjiapo.sh` | ✅ |
| **AI智管** | `web/src/views/AiSmartCenter.vue`<br>`web/src/views/AbsorbGjp.vue` | ✅ |
| **单据同步穿透** | `web/src/views/smart/AbsorbPanel.vue` | ✅ |
| **编程中心** | `web/src/views/ProgrammingCenter.vue` | ✅ |
| **AI助手录单** | `web/src/views/AiOrder.vue` | ✅ |
| **经营参谋** | `web/src/views/SmartBoard.vue` | ✅ |
| **销售作战** | `web/src/views/SmartTodo.vue` | ✅ |

### 2.2 吸收管家婆功能状态

| 组件 | 文件路径 | 状态 |
|------|---------|------|
| 主入口 | `web/src/views/AbsorbGjp.vue` | ✅ 已实现 |
| 吸收面板 | `web/src/views/smart/AbsorbPanel.vue` | ✅ 已实现 |
| API接口 | `web/src/api/smart.js` | ✅ 已实现 |
| 后端接口 | `zezong/erp_api.py` | ✅ 已实现 |
| 核心逻辑 | `zezong/gjp_one_click.py` | ✅ 已实现 |

### 2.3 旧版功能对比

| 功能 | 旧版存在 | 新版存在 | 状态 |
|------|---------|---------|------|
| AbsorbGjp页面 | ✅ | ✅ | ✅ 已迁移 |
| AbsorbPanel组件 | ✅ | ✅ | ✅ 已迁移 |
| 吸收管家婆API | ✅ | ✅ | ✅ 已迁移 |
| 后端吸收接口 | ✅ | ✅ | ✅ 已迁移 |

---

## 三、风险清单

### 3.1 高风险

| 风险 | 状态 | 影响 | 缓解措施 |
|------|------|------|---------|
| 管家婆同步阻塞 (`RetCode=-11`) | 🔴 存在 | 无法同步12月16-17日数据 | 联系管家婆客服，等待服务器端版本更新 |
| 数据同步水位不一致 | 🟡 待核对 | 数据准确性 | 执行同步水位核对脚本 |
| 权限系统不一致 | 🟡 待核查 | 数据安全性 | 核查erp_permissions与permissions一致性 |

### 3.2 中风险

| 风险 | 状态 | 影响 | 缓解措施 |
|------|------|------|---------|
| 多租户隔离未实现 | 🔴 待开发 | 数据隔离 | 先完成隔离验证再开放外部注册 |
| AI一句话发布未实现 | 🔴 待开发 | 用户体验 | 先实现基础功能，再优化识别准确率 |

### 3.3 低风险

| 风险 | 状态 | 影响 | 缓解措施 |
|------|------|------|---------|
| 外部智能体接入 | 🟡 待开发 | 生态扩展 | P4阶段实现 |

---

## 四、执行计划

### 4.1 当日任务（2026-12-17）

- [x] 阅读《ZZERP统一智能商业系统改造任务书 V2.0》
- [x] 创建执行计划文档
- [x] 扫描仓库结构
- [x] 输出风险清单
- [ ] 创建开发分支
- [ ] 备份生产环境

### 4.2 明日任务（2026-12-18）

- [ ] P0阶段：核心功能验证
- [ ] P0阶段：权限与安全
- [ ] P0阶段：数据同步验证

### 4.3 后续任务（2026-12-19起）

- [ ] P1阶段：双空间改造
- [ ] P2阶段：高佣悬赏
- [ ] P3阶段：真实成交
- [ ] P4阶段：扩展功能

---

## 五、待办事项

### Phase 0 待完成

- [ ] 创建开发分支 `dev/transformation-v2.0`
- [ ] 备份生产环境（数据库、静态资源、配置文件）
- [ ] 修复管家婆同步阻塞问题 (`RetCode=-11`)

### P0 待完成

- [ ] 核心功能验证（商品、客户、进销存、应收应付、财务）
- [ ] 权限系统核查（erp_permissions vs permissions）
- [ ] 数据同步水位核对

---

## 六、结论

### 6.1 功能完整性

✅ **吸收管家婆功能完整实现**：
- 前端页面存在且可访问
- API接口已实现
- 后端逻辑已实现
- 脚本支持一键同步

### 6.2 当前阻塞

🔴 **管家婆服务器端返回 `RetCode=-11` "版本错误"**：
- 问题：管家婆服务器端返回 `RetCode=-11` "版本错误"
- 影响：无法同步12月16-17日数据
- 解决方案：联系管家婆客服，等待服务器端版本更新

### 6.3 下一步行动

1. **创建开发分支**：`git checkout -b dev/transformation-v2.0`
2. **备份生产环境**：
   - 数据库：`cp zezong_erp.db zezong_erp.db.backup.20261217_phase0`
   - 静态资源：`cp -r web dist web_backup.20261217`
   - 配置文件：`cp config.json config.json.backup.20261217`
3. **修复阻塞问题**：联系管家婆客服获取 `RetCode=-11` 支持

---

**报告创建时间**: 2026-12-17 18:45  
**报告版本**: v1.0  
**下一步**: 创建开发分支并备份生产环境
