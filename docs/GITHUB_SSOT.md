# ZZERP · GitHub SSOT

- **权威仓库：** https://github.com/zzjt168/ZZERP（私有）
- **本机工作副本：** `/Users/admin/AI_Workspace/zezong-zhiguan`
- **远程：** `git@github-zzerp:zzjt168/ZZERP.git`（SSH Host `github-zzerp`，密钥 `~/.ssh/id_ed25519_zzerp`）

## 规矩

1. 功能改动先落本库 → `git commit` → `git push origin main`
2. 不推：`.venv`、`tmp`、`dist`、手机 `build/`、截图包、`config.json`、密钥、**数据库 `*.db`、真章与已盖章文件**
3. 新模块（进销存 / 盖章 / 智管）都进本库，不另开散落目录当权威源
4. **数据不在 GitHub**：资料库 `/Users/admin/ai-hq/泽众人效管理系统` 须单独备份。详见 [`DATA_NOT_ON_GITHUB.md`](DATA_NOT_ON_GITHUB.md)（丢 Mac 复原清单）

## 日常命令

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan
git status
git add -A && git commit -m "说明"
git push origin main
```
