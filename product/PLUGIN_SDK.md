# Plugin SDK

## 原则

行业差异进 `plugins/`，**不进** `zezong/` 内核（宪法第 9 条）。

## 目录约定

```
plugins/
  <plugin_id>/
    plugin.json          # id, name, edition_min, entities, hooks
    README.md
    hooks/               # 可选：单据前后置、字段扩展
    ui/                  # 可选：飞出菜单扩展
    migrations/          # 可选：插件自有表（带 tenant_id）
```

## 首批占位

| ID | 目录 | 用途 |
|----|------|------|
| `cap` | `plugins/cap/` | 帽子行业 |
| `connector` | `plugins/connector/` | 连接器/电子 |
| `warehouse` | `plugins/warehouse/` | 仓配增强 |

## 生命周期

`discover → install → enable → configure → disable → uninstall`

实现状态：**骨架**（本任务只定契约，不接运行时加载器）。

加载器规划：`zezong/plugin_runtime.py`（未实现则不得宣称已可售插件市场）。
