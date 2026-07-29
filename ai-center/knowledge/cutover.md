# 停租进度速查

> 主责维护：AI·ChatGPT · 尺子 `docs/REPLACE_READY_GATE.md`

## 分数

- `replace_ready=50`：门槛 1–5 自动化绿 → **可试用一周**  
- `replace_ready=100`：真人 7 天无翻车 + 老板确认 → 才谈正式停租  

## 现状（2026-07-27）

- cutover_smoke **43/43**  
- 代理人张永昊 7/7 已绿  
- 真人试用周：`docs/CUTOVER_LIVE_WEEK.md`（07-28 起 李荣/林凤娟/裴衣非）  
- **未到 100，勿宣布停租**；管家婆双开保留  

## 日检

```bash
bash scripts/cutover_forward.sh
```
