# 没进 GitHub 的资料 · 丢 Mac 能否复原？

**一句话结论：**

| 问什么 | 答案 |
|--------|------|
| 只靠 GitHub `zzjt168/ZZERP`，能否重新跑出网页/盖章程序？ | **能**（代码 + 菜单 + 权限逻辑） |
| 只靠 GitHub，能否恢复进销存单据、库存、已盖章合同、登录密钥？ | **不能** |
| 完整复原还要什么？ | **资料库整目录备份**（见下方路径）+ 本机 `config.json` |

GitHub 是 **代码权威源**，不是 **数据仓库**。数据库、印章真章、密钥故意不进库（防泄密、防爆仓）。

---

## 本机资料库（真正装业务数据的地方）

当前 Mac 上由 `config.json` 指向：

```
/Users/admin/ai-hq/泽众人效管理系统
```

（配置键：`data_hub`。示例配置里写的是 `./data_hub`，本机已改成上面这条绝对路径。）

整库大约 **1.5GB+**，**不在 GitHub**。丢 Mac 后若没有这份目录的备份，业务数据无法从仓库自动长回来。

### 数据库（最重要）

| 文件 | 本机路径 | 干什么 | 进 GitHub？ |
|------|----------|--------|-------------|
| 进销存主库 | `…/泽众人效管理系统/_系统/zezong_erp.db` | 开单、库存、过账、档案（自建进销存） | **否** |
| 人效指挥台库 | `…/_系统/zezong.db` | 人效/奖金等旧指挥台数据 | **否** |
| 待办/审批库 | `…/_系统/zezong_oa.db` | 智管待办、审批 | **否** |
| 仓库内示例库 | `zezong-zhiguan/data/zezong.db` | 仅开发残留，非生产正本 | **否**（gitignore） |

### 印章与已盖章文件

| 内容 | 本机路径 | 进 GitHub？ |
|------|----------|-------------|
| 集团真章 PNG + 名录 | `…/_系统/印章/集团印章/` · `印章名录.json` | **否**（真章不进公网仓） |
| 已盖章合同输出 | `…/_系统/印章/已盖章/` | **否** |
| 原稿扫描备份 | `…/_系统/印章/原稿扫描/` | **否** |
| 网页预览用缩略章 | 仓库内 `zezong/static/seals/*.png` | **有一部分**（供界面显示；不能当唯一真章备份） |

### 密钥 / 会话（绝对不进库）

| 文件 | 本机路径 |
|------|----------|
| 运行配置 | `/Users/admin/AI_Workspace/zezong-zhiguan/config.json` |
| 登录密码哈希 | `…/_系统/zezong_login.local.json` |
| 管家婆网页会话 | `…/_系统/gjp_web_session.local.json` |
| 管家婆账号 | `…/_系统/graspishop_credentials.local.json` |
| 独立站后台 | `…/_系统/zzjt_credentials.local.json` |
| iOS 签名 | `mobile/ios-seal/signing/*.p12` 等（本机） |

以上均在 `.gitignore`（`config.json`、`*.local.json`、`*.db`）。

### 其它业务文件夹（资料库内）

| 目录 | 说明 |
|------|------|
| `工作汇报/` | Excel 工作汇报 |
| `部门台账/` · `销售贡献/` · `人效产出/` · `薪资/` | 台账与人效材料 |
| `_系统/gjp_live_pull/` · `gjp_backup/` · `gjp_parity/` | 吸收管家婆的拉取/对照缓存 |

### 大体积学习素材（可重建、非生产数据）

| 路径 | 说明 |
|------|------|
| `zezong-zhiguan/docs/graspishop-shots/` | 管家婆界面截图包（gitignore） |
| `.venv/` · `mobile/**/build/` | 虚拟环境与手机构建产物 |

---

## 丢 Mac 后：靠什么复原到什么程度

### A. 只有 GitHub（最坏情况）

能做到：

1. `git clone` → 装依赖 → 复制 `config.example.json` → `config.json`
2. 启动 `:8765` 网页壳、菜单、盖章**程序**
3. 空库起步，或重新「吸收管家婆」拉业务（前提：管家婆账号仍在、能重新登录）

做不到：

- 恢复本机已产生的 `zezong_erp.db` 单据/库存
- 恢复已盖章历史文件、真章原件（除非 static 里还有缩略章且你接受重建名录）
- 恢复本机密钥/会话（需重配）

### B. GitHub + 资料库备份（推荐最低标准）

定期备份这一整棵树（Time Machine / 移动硬盘 / NAS 均可）：

```
/Users/admin/ai-hq/泽众人效管理系统/
```

并另存一份：

```
/Users/admin/AI_Workspace/zezong-zhiguan/config.json
```

新 Mac 步骤：

1. clone `ZZERP` → 装依赖  
2. 还原资料库到相同或新路径  
3. 改 `config.json` 里的 `data_hub` / `database_path` / `reports_dir` 指向新路径  
4. 启动服务  

→ **程序 + 数据库 + 印章 + 汇报** 可对齐现网。

### C. 管家婆本身

日常开单正本仍在**租用的管家婆云端**。泽众库是自建备份壳 + 智管扩展。  
丢 Mac **不等于**丢管家婆账号里的流水；但**不等于**自动拥有泽众本地库的副本——两者要分开备份。

---

## 建议备份节奏（给老板）

1. **每天或接上硬盘就备份**：整个 `泽众人效管理系统`  
2. **每次改配置后**：再拷一份 `config.json`  
3. **代码**：照旧 `git push` 到 GitHub（已有）  
4. **不要**把真章、数据库、`.local.json` 推上 GitHub

---

## 和仓库内其它文档的关系

- 代码远程：`docs/GITHUB_SSOT.md`
- 双 App 策略：`docs/DUAL_APP_GUANJIAPO.md`
- 本文件：专门回答「GitHub 有没有数据库」
