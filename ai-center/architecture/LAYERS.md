# Architecture Index · 六层

> 愿景：`docs/VISION.md` · **AI Native Business OS**

| Layer | Name | Aka | Owner |
|------:|------|-----|-------|
| 1 | Business | ERP | Cursor+Codex |
| 2 | Platform | API | Cursor |
| 3 | Presentation | UI | Cursor |
| 4 | Organization | AI Center | ChatGPT+Cursor |
| 5 | Intelligence | Project Brain | ChatGPT(define)+Cursor(impl)+Codex(verify) |
| 6 | AIEmployees | AI Employees | ChatGPT(define)+Cursor(impl)+Codex(verify) |

Layer 5 让 AI **懂工程**；Layer 6 让 AI **顶岗位**。

## File → Entity

| File | Layer | Domain | Entity | UUID |
|------|-------|--------|--------|------|
| `zezong/gjp_kpi.py` | Business | Inventory | overview | `c73074b7…` |
| `zezong/erp_store.py` | Business | Inventory | inventory | `a40bc7e6…` |
| `zezong/erp_api.py` | Platform | API | api | `688f43e8…` |
| `zezong/gjp_bill_sync.py` | Platform | GJPSync | gjp_sync | `9cf7d6b8…` |
| `zezong/static/gjp_web.html` | Presentation | UI | ui_parity | `03dd313a…` |
| `zezong/static/gjp_web.css` | Presentation | UI | ui_parity | `03dd313a…` |
| `zezong/ai_org_runtime.py` | Organization | AICenter | ai_org | `dac72720…` |
| `zezong/ai_native.py` | Intelligence | Brain | project_brain | `d17505ba…` |
| `zezong/ai_center_api.py` | Organization | AICenter | ai_org | `dac72720…` |
| `scripts/ai_center.py` | Organization | AICenter | ai_org | `dac72720…` |
| `zezong/erp_rbac.py` | Platform | RBAC | permission | `643da15d…` |
| `docs/REPLACE_READY_GATE.md` | Business | Cutover | cutover | `be194b08…` |
