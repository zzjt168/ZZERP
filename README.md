# 泽众智管 · ZZERP

本项目所有产出严格遵循个人数字大脑全局规则（见 DIGITAL_BRAIN_RULES.md）。泽众智管 UI 以本仓 `DESIGN.md` 密度与自家产品决策为先；Apple HIG 可选参考、非强制；管家婆仅作外部对标参考。

**GitHub SSOT：** [zzjt168/ZZERP](https://github.com/zzjt168/ZZERP)

> **愿景**：Measurable AI Native ERP / AI Native Business OS。  
> [`docs/VISION.md`](docs/VISION.md) · [`docs/PROJECT_RULE_001.md`](docs/PROJECT_RULE_001.md) · [`customer-zero/`](customer-zero/)  
> **泽众是第一位客户（Customer Zero），而不是唯一客户。**  
> **精力**：70% Customer Zero / 30% 产品+平台 · **Q3**：不依赖管家婆  

**Replace**：`python scripts/ai_center.py replace` · 网页 `/ai` 默认 Replace  
**集团**：[`group-business/`](group-business/) · `python scripts/ai_center.py group`  

---

## 商家直连功能 (ZZ Direct) - 新增 ✨

> **创建日期**: 2026-12-14  
> **状态**: 开发中  
> **作者**: OpenClaw Agent

### 功能概述

ZZ Direct 是泽众智管 ERP 系统的商家直连中心，支持 AI 驱动的商家连接，包括商品查询、库存、价格、订单等。

### 核心特性

- ✅ **AI建店**：AI 自动生成商家信息和商品描述
- ✅ **AI接单**：AI自动识别和确认订单
- ✅ **商品目录**：同步 ERP 商品到商家目录
- ✅ **订单管理**：完整的订单生命周期管理
- ✅ **AI营销**：AI 自动生成营销文案
- ✅ **AI财务分析**：基于交易数据的财务分析

### 快速开始

```bash
# 数据库迁移
psql -U postgres -d zzerp < zzgate/db/sql/zz_direct_init.sql

# 启动服务
cd zzgate
python -m zzgate.api

# 访问 API 文档
# http://localhost:8765/docs
```

### API 端点

- 商家管理：`/api/direct/v1/merchants`
- 商品目录：`/api/direct/v1/products`
- 订单管理：`/api/direct/v1/orders`
- AI能力：`/api/direct/v1/ai/*`

### 收费模式

| 版本 | 价格 | 功能 |
|------|------|------|
| 基础开店版 | 免费 | 商家建店、商品目录、基础订单管理 |
| 专业经营版 | 399元/年 | AI自动接单、AI商品描述、订单数据分析 |
| AI经营版 | 999元/年 | AI自动营销、AI财务分析、客户画像推荐 |
| 连锁企业版 | 2999元/年起 | AI经营版全部功能、多门店管理、数据看板 |

### 文档

- `docs/DIRECT_CONN_STRATEGY.md` - 完整实施策略
- `docs/DIRECT_CONN_SUMMARY.md` - 实施总结文档
- `publish/openapi-direct-v1.json` - OpenAPI 规范
- `publish/README-direct-zh.md` - 中文 README

---

## 丢 Mac 了？GitHub 能不能复现现有成果？

**不能单靠 GitHub 完整复现。**

| | GitHub 有没有 | 说明 |
|--|---------------|------|
| 程序源码、网页壳、菜单、盖章逻辑、手机工程 | **有** | clone 后可重新跑起来 |
| 进销存数据库 `zezong_erp.db` | **没有** | 在本机「资料库」 |
| 人效库 / 待办库 `zezong.db` · `zezong_oa.db` | **没有** | 同上 |
| 公司真章、已盖章合同 | **没有**（库里只有界面用缩略章） | 在资料库 `_系统/印章/` |
| `config.json`、登录密码、管家婆会话、独立站密钥 | **没有** | 故意不进库 |
| 工作汇报 Excel、部门台账 | **没有** | 在资料库各子目录 |

**完整复原最低标准 = GitHub 代码 + 资料库整目录备份。**

本机资料库正本（约 1.5GB+，**未进 GitHub**）：

```text
/Users/admin/ai-hq/泽众人效管理系统/
├── _系统/
│   ├── zezong_erp.db          ← 进销存主库（最重要）
│   ├── zezong.db              ← 人效指挥台
│   ├── zezong_oa.db           ← 待办/审批
│   ├── 印章/                  ← 真章 + 已盖章输出
│   ├── gjp_web_session.local.json
│   ├── zezong_login.local.json
│   └── *.local.json           ← 各类密钥
├── 工作汇报/
├── 部门台账/
└── …
```

本机运行配置（**未进 GitHub**）：

```text
/Users/admin/AI_Workspace/zezong-zhiguan/config.json
```

明细清单、丢机复原步骤 → **[`docs/DATA_NOT_ON_GITHUB.md`](docs/DATA_NOT_ON_GITHUB.md)**  
代码远程约定 → [`docs/GITHUB_SSOT.md`](docs/GITHUB_SSOT.md)

> 管家婆云端账号是另一套正本：丢 Mac ≠ 丢管家婆流水；但也 ≠ 自动拥有泽众本地库。两边都要各自有备份意识。

---

## 模块一览（都在本库 · 仅代码）

| 区域 | 路径 / 入口 | 说明 |
|------|-------------|------|
| 进销存网页壳 | `zezong/static/gjp_web.html` · `:8765` | 管家婆同款左侧栏（商品～短信 + 智管区） |
| 菜单 SSOT | `zezong/erp_menu.py` | 业务流程图飞出、live/soon |
| 岗位分权 | `zezong/erp_rbac.py` · `docs/ERP_RBAC_FROM_GRASP.md` | 对齐管家婆操作员/岗位权限 |
| 单据与库存 | `zezong/erp_store.py` · `zezong/erp_api.py` | 开单、过账、报表、档案（数据在资料库 db） |
| 吸收管家婆 | `zezong/gjp_*.py` · `zezong/absorb.py` | 导出/同步/探针 |
| 合同盖章扫描 | `mobile/ios-seal/` · `mobile/harmony-seal/` | 手机盖章/扫描（源码；构建产物不进库） |
| iOS 智管壳 | `mobile/ios-zezong/` | 手机工作台壳 |
| 人效 / 司令台 | `zezong/analyzer.py` · `zezong/command_ui.py` 等 | 汇报分析、资金风控等 |
| 设计 / 产品 | `DESIGN.md` · `PRODUCT_PLAN.md` | 品牌与路线 |
| **商家直连** | `zzgate/src/zzgate/api/v1/direct.py` · `docs/DIRECT_CONN*.md` | **AI驱动的商家连接中心** |

## 本机打开（稳定方式）

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan   # 或本仓库 clone 路径
cp -n config.example.json config.json         # 首次：复制配置后按本机改路径
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m zezong.seal_mobile_server
```

- 电脑：`http://127.0.0.1:8765/`
- 手机同 WiFi：`http://<本机IP>:8765/`
- LaunchAgent 保活（可选）：`com.zezong.seal-mobile`

生产数据路径请在 `config.json` 里把 `data_hub` / `database_path` 指到资料库（见上文），不要只靠仓库内空的 `./data_hub`。

## 配置与密钥

- 提交：`config.example.json`（无密钥）
- 本机：`config.json`（已 `.gitignore`，勿推）
- `*.local.json` / 签名证书 / `.env`：**禁止进库**

## 不推什么（防爆仓 / 防泄密）

`.venv/`、`tmp/`、`dist/`、`mobile/**/build/`、`docs/graspishop-shots/`、**全部 `*.db`**、真章与已盖章文件、密钥 —— 见 `.gitignore` 与 [`docs/DATA_NOT_ON_GITHUB.md`](docs/DATA_NOT_ON_GITHUB.md)。

## 双 App 策略

管家婆继续租用（日常开单正本）；泽众智管 = 同款菜单备份壳 + 智管扩展。详见 `docs/DUAL_APP_GUANJIAPO.md`。

**公司应用技术指南 SSOT（每日维护）**：[`docs/泽众ERP技术手册系统逆向重构.md`](docs/泽众ERP技术手册系统逆向重构.md)  
→ 资料库同步副本：`/Users/admin/ai-hq/泽众人效管理系统/_系统/泽众ERP技术手册系统逆向重构.md`（改完必须对齐）。  
专题分册（压力测试、停租门槛、Open API 等）挂在该手册 §9，**不得另起第二份总手册**。
