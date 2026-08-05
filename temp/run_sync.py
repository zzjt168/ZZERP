import sys, os, json, time, logging
logging.basicConfig(filename='/tmp/gjp_sync.log', level=logging.INFO, format='%(asctime)s %(message)s')
logging.info("同步启动")

sys.path.insert(0, '/Users/admin/AI_Workspace/zezong-zhiguan')
os.chdir('/Users/admin/AI_Workspace/zezong-zhiguan')

from zezong.gjp_auto_sync import incremental_sync

start = time.time()
try:
    result = incremental_sync()
    elapsed = time.time() - start
    logging.info(f"完成, 耗时{elapsed:.1f}s")
    with open('/tmp/gjp_sync_result.json','w') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
except Exception as e:
    logging.error(f"失败: {e}")
    print(f"ERROR: {e}", file=sys.stderr)
