# Mac 桌面启动器（SSOT）

> **本机权威路径：** `/Users/admin/AI-HQ/scripts/desktop/`  
> **GitHub 镜像：** 本目录（随 `zzjt168/ZZERP` 推送）  
> 桌面快捷方式应为指向 AI-HQ 的符号链接，勿只改 Desktop 副本。

| 文件 | 用途 | 默认模型 |
|------|------|----------|
| `Claude本地.command` | 普通 Claude Code（`omlx launch claude`） | oMLX 当前选中 |
| `Claude本地-全权.command` | 全权模式（跳过权限确认） | **`Qwen3.5-VL-122B-A10B-4bit-MLX-CRACK-X`** |

## 恢复桌面链接

```bash
ln -sf /Users/admin/AI-HQ/scripts/desktop/Claude本地-全权.command ~/Desktop/Claude本地-全权.command
ln -sf /Users/admin/AI-HQ/scripts/desktop/Claude本地.command ~/Desktop/Claude本地.command
```

改模型：编辑 AI-HQ 里的脚本 → 同步复制到本目录 → `git push`。
