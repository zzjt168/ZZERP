# 管家婆 crawl4ai → RAG 入库计划（Customer Zero）

> **爬取完成**：179 页 Markdown  
> **源目录**：`/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/`  
> **索引**：同目录 `INDEX.md` / `INDEX.json` · 仓库副本 `docs/gjp-learning/CRAWL4AI_INDEX.md`

## 口径（强制）

| 目标库 | 是否整包入库 | 原因 |
|--------|--------------|------|
| Mac 运维 **L2** | **否** | L2 只放路径/运维 SSOT，不堆 179 页业务 UI |
| 泽众业务学习库 / Customer Zero RAG | **是** | 替代管家婆、对拍、RAG Engineer 主料 |

L2 只允许一篇**指针**（路径 + 页数 + 索引链接），已计划：`53` 系手册指针旁挂 crawl 入口。

## 优先入库顺序（替代率相关）

1. `sell*` · `purchase*` · `inventory*` · `goods*`  
2. `customer*` · 应收应付/account* · `profit*`  
3. 报表 `report*` · `business*`  
4. 其余（onlineStore / SMS 等靠后）

## 开机入库（RAGFlow 当前若 down）

```bash
# 1) 按需启动 RAGFlow（OrbStack）后：
# 2) 建独立 dataset，例如：zzerp-gjp-learning（勿并进 Mac L2 KB）
# 3) 按优先前缀分批上传 crawl4ai/*.md
# 4) 验收：问「销售单列表有哪些列」能命中 sell_bill_* 页
```

索引刷新：

```bash
# 重新生成清单（若又爬了新页）
python3 - <<'PY'
# 或让 Cursor / RAG 工位重跑 INDEX 生成脚本
print("see docs/gjp-learning/CRAWL4AI_INDEX.md")
PY
```

## 与战时工位

- **RAG Engineer**：负责版本索引 + 冲突检测 + 手册变更联动  
- **Cursor**：用索引啃销售/应收替代缺口（CZ-B-001）  
- **Claude**：从 crawl 抽「可删人工步骤」
