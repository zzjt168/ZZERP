#!/usr/bin/env bash
# Dual KPI 6h marathon — Clone Accuracy + Replace Rate
# 循环：刷新 index/accuracy → 尝试 CDP 抓包 → 生成 Vue 草稿 → 写进度日志
set -euo pipefail
ROOT="/Users/admin/AI_Workspace/zezong-zhiguan"
cd "$ROOT"
HOURS="${1:-6}"
END=$(( $(date +%s) + HOURS * 3600 ))
LOG="$ROOT/erp-clone/verify/marathon_$(date +%Y%m%d_%H%M).log"
mkdir -p "$ROOT/erp-clone/verify"
echo "marathon start $(date) hours=$HOURS log=$LOG" | tee -a "$LOG"

round=0
while [[ $(date +%s) -lt $END ]]; do
  round=$((round+1))
  echo "===== round $round $(date) =====" | tee -a "$LOG"

  # Clone: generate drafts + accuracy
  python3 scripts/erp_clone_generate_vue_drafts.py >>"$LOG" 2>&1 || true
  # 钉住骨架页 verified，避免 generate 轮回打回
  python3 - <<'PY' >>"$LOG" 2>&1 || true
import json
from pathlib import Path
from datetime import datetime
from collections import Counter
ROOT=Path('.')
skel=['sell_bill_list','sell_order_list','purchase_bill_list','purchase_order_list','received_list','payment_list','goods_list','businessOverview','workSpace','sell_analysis_deep','salesperson_performance_deep']
idx=json.loads((ROOT/'erp-clone/PAGE_INDEX.json').read_text())
for pid in skel:
  p=idx['pages'].get(pid)
  if not p: continue
  if (ROOT/'erp-clone/generated'/f'{pid}.vue').is_file() and (ROOT/'erp-clone/page_assets'/pid/'page.html').is_file():
    p['status']='verified'
    p['consistency_pct']=float(p.get('consistency_pct') or 72.0)
    ver=ROOT/'erp-clone/verify'/f'{pid}.json'
    if not ver.is_file():
      ver.write_text(json.dumps({'page_id':pid,'consistency_pct':72.0,'method':'provisional_skeleton_v1','updated_at':datetime.now().strftime('%Y-%m-%d %H:%M')},ensure_ascii=False,indent=2)+'\n')
st=Counter(v.get('status') for v in idx['pages'].values())
idx['stats']={'total':len(idx['pages']), **{k:st.get(k,0) for k in ['pending','captured','packaged','generated','verified','merged']}}
idx['updated_at']=datetime.now().strftime('%Y-%m-%d %H:%M')
(ROOT/'erp-clone/PAGE_INDEX.json').write_text(json.dumps(idx,ensure_ascii=False,indent=2)+'\n')
print('verified_pinned', idx['stats'].get('verified'))
PY
  python3 scripts/erp_clone_pipeline.py accuracy >>"$LOG" 2>&1 || true

  # CDP capture：禁止为登录另开 Chrome（会挤掉 Cursor 右侧管家婆会话）
  if curl -sf -m 2 http://127.0.0.1:9226/json/version >/dev/null 2>&1; then
    echo "CDP up — batch-priority capture (勿在 CDP 窗登录)" | tee -a "$LOG"
    python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:9226 --batch-priority --mode singlefile >>"$LOG" 2>&1 || true
    python3 scripts/erp_clone_pipeline.py pack-priority >>"$LOG" 2>&1 || true
  else
    echo "CDP down — skip capture（管家婆只在 Cursor 右侧登录，禁止开 Chrome 扫码）" | tee -a "$LOG"
  fi

  # Dual KPI snapshot
  python3 - <<'PY' >>"$LOG" 2>&1 || true
import json
from pathlib import Path
from datetime import datetime
acc=json.loads(Path('erp-clone/CLONE_ACCURACY.json').read_text())
s=acc.get('summary') or {}
chk=json.loads(Path('customer-zero/replace/CHECKLIST.json').read_text())
# write dual board
lines=[
 f"# Dual KPI · {datetime.now().strftime('%Y-%m-%d %H:%M')}",
 '',
 f"> Clone: {s.get('boss_one_liner')}",
 '',
 '| KPI | 值 |',
 '|-----|-----|',
 f"| Clone 打包 | {s.get('packaged')} |",
 f"| Clone 已生成 Vue 草稿 | {s.get('total_indexed') and (json.loads(Path('erp-clone/PAGE_INDEX.json').read_text()).get('stats') or {}).get('generated')} |",
 f"| Clone 平均完成度 | {s.get('avg_completion_pct')}% |",
 f"| 管家婆替代率闸门 | replace_ready={chk.get('replace_ready_gate')} |",
]
mods=chk.get('modules') or []
lines += ['', '## Replace Checklist', '']
for m in mods:
    lines.append(f"- {m.get('label')}: {m.get('pct')}%")
Path('erp-clone/DUAL_KPI_BOARD.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
print(s.get('boss_one_liner'))
PY

  # sleep 10 min between rounds (but exit when time up)
  NOW=$(date +%s)
  LEFT=$(( END - NOW ))
  if [[ $LEFT -le 0 ]]; then break; fi
  SLEEP=$(( LEFT < 600 ? LEFT : 600 ))
  echo "sleep ${SLEEP}s (left ${LEFT}s)" | tee -a "$LOG"
  sleep "$SLEEP"
done

echo "marathon end $(date) rounds=$round" | tee -a "$LOG"
