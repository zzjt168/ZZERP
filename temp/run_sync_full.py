import sys, os, json, time, logging
logging.basicConfig(filename='/tmp/gjp_sync_full.log', level=logging.INFO, format='%(asctime)s %(message)s')
logging.info("全量同步启动")

sys.path.insert(0, '/Users/admin/AI_Workspace/zezong-zhiguan')
os.chdir('/Users/admin/AI_Workspace/zezong-zhiguan')

from zezong.gjp_one_click import one_click_absorb

start = time.time()
try:
    result = one_click_absorb(
        do_export=False,
        do_pull=False,
        do_live=True,
        do_pending=True,
        do_refresh_states=True,
        full_cover=True,
        pagesize=100,
        detail_limit=80,
        pending_limit=800,
        date_from="2026-07-28",
        date_to="2026-08-02",
    )
    elapsed = time.time() - start
    logging.info(f"完成, 耗时{elapsed:.1f}s")
    with open('/tmp/gjp_sync_full_result.json','w') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"OK, 耗时{elapsed:.1f}s")
except Exception as e:
    logging.error(f"失败: {e}")
    print(f"ERROR: {e}")
