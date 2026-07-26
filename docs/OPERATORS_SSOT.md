# 操作员登录 / 配权 SSOT

对齐管家婆 iShop「操作员信息 + 账号权限」；权威实现：`zezong/operators_store.py`（落库键 `operators_registry`）。

## 核心约定

| 概念 | 字段 | 规则 |
|------|------|------|
| 登录唯一键 | `account` | **仅英文或数字**（可含 `. _ -`），如 `18071566168`、`zzgfdsa` |
| 会话真名 | `name` | 单据 `created_by`、任职、人效仍用真名 |
| 所属角色 | `role_post` | 老板/CEO、销售主管、采购经理… → 岗位码 |
| 联系方式 | `mobile` / `phone` | 可与账号同为手机号 |
| 账号权限 | `perms` | 成本可见、价格可改、仓库范围、他人单据、应收应付掩码等 |

**登录下拉**：`value = account`，展示 `姓名（账号）`。输入账号或真名均可解析到会话真名。

## 种子示例

| 账号 | 姓名 | 角色 | 说明 |
|------|------|------|------|
| `18071566168` | 张正博 | 老板/CEO | 实际老板；可管操作员分权 |
| `zzgfdsa` | 张永昊 | 老板 | 试用周管理员账号（保留） |

## API

- `GET /api/users` → `choices[]`（含 account / label / value）
- `GET /api/erp/operators` → 岗位卡片 + `role_options` + 成员含 `perms`
- `POST /api/erp/operators` → 新增/更新操作员
- `POST /api/erp/operators/enable` → 启停
- `GET /api/me` / 会话 RBAC → `operator_account` + `account_perms`

## 两层权限

1. **岗位模块权**（菜单/功能码）：`erp_rbac` 岗位模板 +「岗位权限设置」
2. **账号字段权**（成本 `***`、折扣上限、仓库、他人单据）：`perms`；底座已落库，运行时逐步强制

## 与任职名册

保存操作员时同步 `roles.APPOINTMENTS`（主角色头衔置顶；张正博保留「委外审计管理员」）。
