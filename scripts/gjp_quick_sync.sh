#!/usr/bin/env bash
# gjp_quick_sync.sh — 拿到新 token 后立即跑增量同步
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PYTHON="/Users/admin/.workbuddy/binaries/python/versions/3.13.12/bin/python3"

# 用法: ./scripts/gjp_quick_sync.sh <token> <esn>
TOKEN="${1:-}"
ESN="${2:-}"

if [[ -z "$TOKEN" || -z "$ESN" ]]; then
  echo "用法: $0 <token> <esn>"
  echo "token 和 esn 从浏览器 Console 获取："
  echo '  JSON.parse(sessionStorage.loginInfo || localStorage.loginInfo || "{}").JWTModelToken'
  echo '  sessionStorage.ESN || localStorage.ESN'
  exit 1
fi

# 写入 session
python3 -c "
import json, os
path = '/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp_web_session.local.json'
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path,'w') as f:
    json.dump({
        'updated_at': __import__('datetime').datetime.now().isoformat(timespec='seconds'),
        'api_base': 'https://v9754api.graspishop.com',
        'token': '$TOKEN',
        'esn': '$ESN',
        'source': 'manual_refresh'
    }, f, ensure_ascii=False, indent=2)
print('session updated')
"

# 跑增量同步
$PYTHON -m zezong.gjp_web_client --live --kinds outbound,so,inbound,po --pagesize 100 --detail-limit 10

# 补空明细
$PYTHON -m zezong.gjp_web_client --pending --kinds outbound,so,inbound,po --limit 200 --workers 4

# 刷新订单状态
$PYTHON -c "
import sys; sys.path.insert(0,'.')
from zezong.config import load_config
from zezong.erp_store import ErpStore
ErpStore(load_config()).refresh_all_order_exec_states(limit=50000)
print('states refreshed')
"

echo "同步完成。刷新 127.0.0.1:8765 看结果。"
