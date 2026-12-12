#!/usr/bin/env bash
# 本机演练 push_zzerp_db_vps.sh 的新顺序：不碰线上，不走 ssh（ZZERP_PUSH_LOCAL_TEST=1），
# 用 PATH 里的假 systemctl / curl 记录调用顺序。需要 sqlite3。
#   bash scripts/test_push_zzerp_db_vps.sh
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$ROOT/scripts/push_zzerp_db_vps.sh"
command -v sqlite3 >/dev/null || { echo "need sqlite3"; exit 2; }

T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin"
cat > "$T/bin/systemctl" <<EOF
#!/bin/bash
echo "\$*" >> "$T/systemctl.log"
[[ "\$1" == "is-active" ]] && echo active
exit 0
EOF
cat > "$T/bin/curl" <<EOF
#!/bin/bash
[[ -f "$T/health_fail" ]] && exit 22
exit 0
EOF
chmod +x "$T/bin/systemctl" "$T/bin/curl"

PASS=0; FAIL=0
check() { if [[ "$2" == "1" ]]; then echo "PASS $1"; PASS=$((PASS+1)); else echo "FAIL $1"; FAIL=$((FAIL+1)); fi; }
b() { if "$@"; then echo 1; else echo 0; fi; }

fresh() {
  rm -rf "$T/hub" "$T/remote" "$T/systemctl.log" "$T/health_fail" "$T/remote_incoming.tgz" "$T/push.log"
  mkdir -p "$T/hub/_系统" "$T/remote"
  sqlite3 "$T/hub/_系统/zezong_erp.db" "create table t(v); insert into t values('NEW');"
  echo '{"new":1}' > "$T/hub/_系统/last_auto_sync.json"
  echo '{"s":"new"}' > "$T/hub/_系统/gjp_web_session.local.json"
  sqlite3 "$T/remote/zezong_erp.db" "create table t(v); insert into t values('OLD');"
  echo '{"old":1}' > "$T/remote/last_auto_sync.json"
  echo '{"s":"old"}' > "$T/remote/gjp_web_session.local.json"
  : > "$T/systemctl.log"
}
run() {
  env PATH="$T/bin:$PATH" ZZERP_PUSH_LOCAL_TEST=1 ZZERP_DATA_HUB="$T/hub" ZZERP_REMOTE_SYS="$T/remote" \
    ZZERP_REMOTE_TGZ="$T/remote_incoming.tgz" ZZERP_PUSH_LOG="$T/push.log" ZZERP_HEALTH_TRIES=2 \
    ZZERP_PUSH_FALLBACK_ALIAS_OK=0 \
    "$@" bash "$SCRIPT" > "$T/out.log" 2>&1
}
remote_v() { sqlite3 "$T/remote/zezong_erp.db" "select v from t;" 2>/dev/null; }
stops() { grep -c '^stop' "$T/systemctl.log" || true; }

echo "== 1 dry-run：只传输+预校验，不 stop、不替换"
fresh; run ZZERP_PUSH_DRY_RUN=1; rc=$?
check "dry-run rc=0" "$(b test $rc = 0)"
check "dry-run 未调用 systemctl stop" "$(b test "$(stops)" = 0)"
check "dry-run 远端库仍是 OLD" "$(b test "$(remote_v)" = OLD)"
check "dry-run 临时文件已清理" "$(b test ! -e "$T/remote_incoming.tgz" -a -z "$(ls -A "$T/remote" | grep '^\.incoming' || true)")"

echo "== 2 上传失败：根本不 stop，exit 2"
fresh; run ZZERP_PUSH_FAIL_PUT=1 ZZERP_PUSH_UPLOAD_TRIES=2; rc=$?
check "上传失败 rc=2" "$(b test $rc = 2)"
check "上传失败 未 stop 也未 start" "$(b test ! -s "$T/systemctl.log")"
check "上传失败 远端库仍是 OLD" "$(b test "$(remote_v)" = OLD)"
check "日志含 TRANSFER_FAILED" "$(b grep -q TRANSFER_FAILED "$T/push.log")"

echo "== 3 新库损坏：预校验拦截，不 stop，exit 5"
fresh; head -c 4096 /dev/urandom > "$T/hub/_系统/zezong_erp.db"; run X=1; rc=$?
check "损坏库 rc=5" "$(b test $rc = 5)"
check "损坏库 未 stop" "$(b test "$(stops)" = 0)"
check "损坏库 远端库仍是 OLD" "$(b test "$(remote_v)" = OLD)"

echo "== 4 正常替换：stop→mv→start，旧库进 backups"
fresh; run X=1; rc=$?
check "替换 rc=0" "$(b test $rc = 0)"
check "替换 远端库是 NEW" "$(b test "$(remote_v)" = NEW)"
bk="$(ls "$T"/remote/backups/zezong_erp.db.pre-push-* 2>/dev/null | head -1)"
check "替换 旧库备份存在且是 OLD" "$(b test "$(sqlite3 "$bk" 'select v from t' 2>/dev/null)" = OLD)"
s1="$(grep -n '^stop' "$T/systemctl.log" | head -1 | cut -d: -f1)"; s2="$(grep -n '^start' "$T/systemctl.log" | head -1 | cut -d: -f1)"
check "替换 stop 在 start 之前" "$(b test -n "$s1" -a -n "$s2" -a "${s1:-9}" -lt "${s2:-0}")"
check "替换 输出含 downtime_sec" "$(b grep -q 'SWAP_OK downtime_sec=' "$T/out.log")"

echo "== 5 start 后 health 失败：回滚旧库并 start，exit 4"
fresh; : > "$T/health_fail"; run X=1; rc=$?
check "回滚 rc=4" "$(b test $rc = 4)"
check "回滚 远端库恢复为 OLD" "$(b test "$(remote_v)" = OLD)"
check "回滚 最后一次动作是 start（服务被拉起）" "$(b test "$(grep -v '^is-active' "$T/systemctl.log" | tail -1)" = 'start zzerp')"
check "回滚 last_auto_sync 也恢复" "$(b test "$(cat "$T/remote/last_auto_sync.json")" = '{"old":1}')"

echo "== 6 直连上传失败 → 自动改用跳板别名 vps-new-via-vps 重试并成功"
fresh; run ZZERP_PUSH_FAIL_PUT_PRIMARY=1 ZZERP_PUSH_FALLBACK_ALIAS_OK=1 ZZERP_PUSH_FALLBACK_AFTER=1 ZZERP_PUSH_UPLOAD_TRIES=3; rc=$?
check "回退 rc=0" "$(b test $rc = 0)"
check "回退 日志含 FALLBACK：改用 vps-new-via-vps" "$(b grep -q 'FALLBACK：.*vps-new-via-vps' "$T/push.log")"
check "回退 之后上传成功 UPLOAD_OK" "$(b grep -q UPLOAD_OK "$T/push.log")"
check "回退 远端库是 NEW" "$(b test "$(remote_v)" = NEW)"

echo "== 7 直连失败且别名不存在 → 跳过回退并写日志，不 stop，exit 2"
fresh; run ZZERP_PUSH_FAIL_PUT_PRIMARY=1 ZZERP_PUSH_FALLBACK_ALIAS_OK=0 ZZERP_PUSH_FALLBACK_AFTER=1 ZZERP_PUSH_UPLOAD_TRIES=2; rc=$?
check "无别名 rc=2" "$(b test $rc = 2)"
check "无别名 日志含 FALLBACK_SKIP" "$(b grep -q FALLBACK_SKIP "$T/push.log")"
check "无别名 未 stop" "$(b test "$(stops)" = 0)"
check "无别名 远端库仍是 OLD" "$(b test "$(remote_v)" = OLD)"

echo "== 8 ZZERP_VPS_FALLBACK=0 关闭回退：即使别名存在也不切换"
fresh; run ZZERP_PUSH_FAIL_PUT_PRIMARY=1 ZZERP_PUSH_FALLBACK_ALIAS_OK=1 ZZERP_VPS_FALLBACK=0 ZZERP_PUSH_FALLBACK_AFTER=1 ZZERP_PUSH_UPLOAD_TRIES=2; rc=$?
check "关闭回退 rc=2" "$(b test $rc = 2)"
check "关闭回退 日志无 FALLBACK" "$(b test "$(grep -c FALLBACK "$T/push.log" || true)" = 0)"

echo "== 9 直连和跳板都失败 → 放弃，不 stop，exit 2"
fresh; run ZZERP_PUSH_FAIL_PUT=1 ZZERP_PUSH_FALLBACK_ALIAS_OK=1 ZZERP_PUSH_FALLBACK_AFTER=1 ZZERP_PUSH_UPLOAD_TRIES=3; rc=$?
check "双失败 rc=2" "$(b test $rc = 2)"
check "双失败 已尝试回退" "$(b grep -q 'FALLBACK：' "$T/push.log")"
check "双失败 未 stop" "$(b test "$(stops)" = 0)"
check "双失败 远端库仍是 OLD" "$(b test "$(remote_v)" = OLD)"

echo; echo "passed=$PASS failed=$FAIL"
[[ $FAIL == 0 ]]
