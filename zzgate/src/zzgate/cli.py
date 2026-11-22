"""ZZGate CLI — 数据健康 / 演示包 / 每日同步 / 包 F/G/H/I/J/L/M/N/O/P/R/U。

用法：
  python -m zzgate.cli data-health --format json
  python -m zzgate.cli seed-demo --out examples/demo_tenant_pack.json
  python -m zzgate.cli sync-once --config config/settings.example.yaml
  python -m zzgate.cli sync-status --config config/settings.example.yaml
  python -m zzgate.cli mapping-wizard --probe examples/gjp_mock_schema.json \\
      --mapping config/mapping.gjp.aligned.example.yaml
  python -m zzgate.cli backup-drill --dry-run
  python -m zzgate.cli m0-checklist --format markdown
  python -m zzgate.cli provision-tenant --code acme-demo --name "演示商户"
  python -m zzgate.cli sync-reconcile --format markdown
  python -m zzgate.cli sync-dry-run --entity doc_header
  python -m zzgate.cli retention-cleanup --format text
  python -m zzgate.cli export-openapi --out publish/openapi.json
  python -m zzgate.cli yesterday-check --biz-date 2026-11-01
  python -m zzgate.cli ar-daycut freeze --as-of 2026-11-19
  python -m zzgate.cli sync-health --lag-seconds 120 --gap-count 0
  python -m zzgate.cli export-request-logs --request-id demo-1
  python -m zzgate.cli sync-failure-ticket --format markdown
  python -m zzgate.cli schema-diff --left examples/metric_schema_prev.json
  python -m zzgate.cli demo-playbook --out-pack examples/demo_tenant_pack.json
  python -m zzgate.cli sync-calendar --from 2026-11-17 --to 2026-11-19
  python -m zzgate.cli field-diagnose --format text
  python -m zzgate.cli readonly-cache put --resource products
  python -m zzgate.cli amount-consistency --format markdown
  python -m zzgate.cli udm-integrity --format json
  python -m zzgate.cli master-data-audit --entity md_product
  python -m zzgate.cli env-profile list
  python -m zzgate.cli env-profile show --env demo
  python -m zzgate.cli release-check --format markdown
  python -m zzgate.cli boss-health-daily --lag-seconds 120 --gap-count 0
  python -m zzgate.cli sync-lock acquire --tenant demo
  python -m zzgate.cli sync-resume --format json
  python -m zzgate.cli sync-sample-compare --sample-size 3
  python -m zzgate.cli login-probe --format text
  python -m zzgate.cli config-drift --format markdown
  python -m zzgate.cli silence-window set --starts 2026-11-19T10:00:00Z --ends 2026-11-19T12:00:00Z
  python -m zzgate.cli rollback-handbook --format markdown
  python -m zzgate.cli export-audit-by-actor --actor ops --format csv
  python -m zzgate.cli tenant-export --out /tmp/tenant-export.zip
  python -m zzgate.cli sla-board --format markdown
  python -m zzgate.cli retention-report --format markdown
  python -m zzgate.cli sync-daily-board --tenant t1
  python -m zzgate.cli biz-daily-pack --tenant t1 --seed-demo
  python -m zzgate.cli refresh-demo-seed --out examples/demo_tenant_pack.json
  python -m zzgate.cli staff-sales-rank --period month --as-of 2026-11-19
  python -m zzgate.cli onboarding-health --tenant t1
  python -m zzgate.cli usage-daily --tenant all
  python -m zzgate.cli mobile-home-card --as-of 2026-11-10
  python -m zzgate.cli seat-savings --original-seats 50 --frontline-seats 2
  python -m zzgate.cli copy-coverage --from 2026-11-01 --to 2026-11-07
  python -m zzgate.cli sync-watermark --tenant t1
  python -m zzgate.cli sample-reconcile --sample-size 4
  python -m zzgate.cli factory-work-orders --status in_progress
  python -m zzgate.cli factory-kitting-gaps --short-only
  python -m zzgate.cli boss-daily --as-of 2026-11-10
  python -m zzgate.cli supervise-templates
  python -m zzgate.cli native-attendance --list
  python -m zzgate.cli native-payroll --list
  python -m zzgate.cli unified-view --source erp_copy
  python -m zzgate.cli issues --tenant t1
  python -m zzgate.cli top-issue --tenant t1
  python -m zzgate.cli issue-choice --mode auto
  python -m zzgate.cli issue-choice --mode priority_n --priority 2
  python -m zzgate.cli remediation-plan --priority 1
  python -m zzgate.cli remediation-guard --tenant t1
  python -m zzgate.cli remediation-status --plan-id rp_xxx
  python -m zzgate.cli remediation-status --plan-id rp_xxx --set-status pending_confirm
  python -m zzgate.cli auto-gate --priority 1
  python -m zzgate.cli sync-health-daily --tenant t1
  python -m zzgate.cli issue-evidence --issue-id iss_demo_ar_worst
  python -m zzgate.cli l1l2-delivery --demo
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from zzgate.services.backup_drill import run_backup_restore_drill
from zzgate.services.data_health import (
    assert_report_desensitized,
    build_data_health_report,
    report_to_json,
    report_to_markdown,
)
from zzgate.services.demo_tenant import build_demo_pack, write_demo_pack
from zzgate.services.m0_checklist import (
    build_m0_checklist_report,
    report_to_json as m0_to_json,
    report_to_markdown as m0_to_markdown,
)
from zzgate.services.mapping_wizard import run_mapping_wizard
from zzgate.services.demo_playbook import run_demo_playbook
from zzgate.services.openapi_export import export_openapi_json
from zzgate.services.request_log import export_request_logs, get_request_log_store
from zzgate.services.schema_diff import (
    diff_against_current,
    report_to_json as schema_diff_json,
    report_to_markdown as schema_diff_md,
)
from zzgate.services.sync_failure_ticket import (
    build_sync_failure_ticket,
    ticket_to_json,
    ticket_to_markdown,
)
from zzgate.services.tenant_provision import provision_tenant


def _cmd_data_health(args: argparse.Namespace) -> int:
    pack = build_demo_pack(include_quality_issues=not args.clean)
    report = build_data_health_report(
        tenant_code=pack.tenant_code,
        products=pack.products,
        partners=pack.partners,
        docs=pack.docs,
        lines=pack.lines,
        stock=pack.stock,
        dead_letters=pack.dead_letters,
        quality=pack.quality,
    )
    assert_report_desensitized(report)
    if args.format == "markdown":
        text = report_to_markdown(report)
    else:
        text = report_to_json(report)
    if args.out:
        Path(args.out).write_text(text + ("" if text.endswith("\n") else "\n"), encoding="utf-8")
    else:
        sys.stdout.write(text + ("" if text.endswith("\n") else "\n"))
    return 0


def _cmd_seed_demo(args: argparse.Namespace) -> int:
    pack = build_demo_pack(include_quality_issues=not args.clean)
    out = write_demo_pack(args.out, pack)
    summary = {
        "path": str(out),
        "tenant_code": pack.tenant_code,
        "tenant_id": pack.tenant_id,
        "counts": {
            "products": len(pack.products),
            "partners": len(pack.partners),
            "docs": len(pack.docs),
            "stock": len(pack.stock),
            "dead_letters": len(pack.dead_letters),
        },
        "fictional": True,
    }
    sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return 0


def _cmd_sync_once(args: argparse.Namespace) -> int:
    from zzgate.core.config import load_settings
    from zzgate.services.daily_sync import DailyDocSyncRunner

    settings = load_settings(yaml_path=args.config or None)
    runner = DailyDocSyncRunner.from_settings(settings, use_mock=not args.live)
    # 进程内 runner 的 sync_log 仅本次有效；状态查询同进程需复用
    result = runner.run(args.tenant or None, force=args.force)
    sys.stdout.write(json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n")
    # 附带今天状态（同 runner）
    status = runner.status_today(args.tenant or None)
    sys.stdout.write(json.dumps({"today": status}, ensure_ascii=False, indent=2) + "\n")
    if result.skipped:
        return 0
    return 0 if result.status in {"success", "partial"} else 1


def _cmd_sync_status(args: argparse.Namespace) -> int:
    from zzgate.core.config import load_settings
    from zzgate.services.daily_sync import DailyDocSyncRunner

    settings = load_settings(yaml_path=args.config or None)
    runner = DailyDocSyncRunner.from_settings(settings, use_mock=True)
    # 无持久化时仅能反映本进程；运维看 launchd 日志 + 将来 PG sync_log
    status = runner.status_today(args.tenant or None)
    status["note"] = (
        "memory sync_log is process-local; after launchd run check "
        "/tmp/zzgate_daily_sync.out and zz.sync_log when PG is wired"
    )
    status["schedule_cron"] = settings.sync.schedule_cron
    status["enabled"] = settings.sync.enabled
    sys.stdout.write(json.dumps(status, ensure_ascii=False, indent=2) + "\n")
    return 0


def _cmd_mapping_wizard(args: argparse.Namespace) -> int:
    report = run_mapping_wizard(
        mapping_path=args.mapping,
        probe_path=args.probe,
    )
    if args.format == "text":
        text = report.to_text()
    else:
        text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_backup_drill(args: argparse.Namespace) -> int:
    dry_run = not args.live
    report = run_backup_restore_drill(dry_run=dry_run, backup_dir=args.dir)
    text = report.to_json() if args.format == "json" else report.to_text()
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_retention_cleanup(args: argparse.Namespace) -> int:
    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.audit import get_audit_sink
    from zzgate.services.retention_cleanup import (
        RetentionSettings,
        run_retention_cleanup,
    )

    settings = RetentionSettings(
        audit_days=args.audit_days,
        dead_letter_days=args.dead_letter_days,
        dry_run=not args.apply,
    )
    report = run_retention_cleanup(
        audit_store=get_audit_sink(),
        dead_letter_store=get_ops_runtime().dead_letters,
        settings=settings,
    )
    text = report.to_json() if args.format == "json" else report.to_text()
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_export_openapi(args: argparse.Namespace) -> int:
    path = export_openapi_json(args.out)
    sys.stdout.write(json.dumps({"path": str(path), "bytes": path.stat().st_size}, indent=2) + "\n")
    return 0


def _cmd_export_request_logs(args: argparse.Namespace) -> int:
    store = get_request_log_store()
    if args.seed_demo:
        store.record(
            request_id=args.request_id or "demo-req-1",
            method="GET",
            path="/api/v1/products",
            status_code=200,
            business_code=0,
            tenant_id="00000000-0000-4000-8000-000000000001",
            actor="demo_api_key_not_real",
            duration_ms=1.5,
        )
    try:
        body, rows = export_request_logs(
            store,
            fmt=args.format,
            request_id=args.request_id or None,
            tenant_id=args.tenant or None,
            path_prefix=args.path_prefix or None,
            limit=args.limit,
        )
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    if args.out:
        Path(args.out).write_text(body if body.endswith("\n") else body + "\n", encoding="utf-8")
    else:
        sys.stdout.write(body if body.endswith("\n") else body + "\n")
    sys.stderr.write(json.dumps({"row_count": len(rows), "format": args.format}) + "\n")
    return 0


def _cmd_sync_failure_ticket(args: argparse.Namespace) -> int:
    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.demo_tenant import build_demo_pack

    rt = get_ops_runtime()
    if args.seed_demo and not rt.dead_letters.items:
        pack = build_demo_pack(include_quality_issues=True)
        for row in pack.dead_letters:
            rt.dead_letters.write(
                tenant_id=str(row.get("tenant_id") or pack.tenant_id),
                entity=str(row.get("entity") or "doc_header"),
                payload=dict(row.get("payload") or {}),
                error_message=str(row.get("error_message") or "demo failure"),
                error_code=str(row.get("error_code") or "DEMO_PARSE"),
                source_ref=row.get("source_ref"),
            )
    ticket = build_sync_failure_ticket(
        rt.dead_letters,
        tenant_id=args.tenant or None,
        status=args.status,
    )
    text = ticket_to_markdown(ticket) if args.format == "markdown" else ticket_to_json(ticket)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


def _cmd_schema_diff(args: argparse.Namespace) -> int:
    root = Path(__file__).resolve().parents[2]
    left = args.left or str(root / "examples" / "metric_schema_prev.json")
    report = diff_against_current(left_path=left)
    text = schema_diff_md(report) if args.format == "markdown" else schema_diff_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.identical or not args.strict else 1


def _cmd_demo_playbook(args: argparse.Namespace) -> int:
    result = run_demo_playbook(
        out_pack=args.out_pack or None,
        include_quality_issues=not args.clean,
    )
    if args.format == "text":
        text = result.to_text()
    else:
        text = json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if result.ok else 1


def _cmd_env_profile(args: argparse.Namespace) -> int:
    from zzgate.core.env_profile import (
        list_profiles,
        load_env_profile,
        load_settings_for_profile,
    )

    action = getattr(args, "env_action", "list")
    if action == "list":
        rows = list_profiles()
        text = json.dumps({"profiles": rows}, ensure_ascii=False, indent=2) + "\n"
        sys.stdout.write(text)
        return 0 if all(r.get("exists") for r in rows) else 1

    profile, settings = load_settings_for_profile(args.env)
    payload = {
        "profile": profile.as_dict(),
        "settings": {
            "env": settings.env,
            "has_master_key": settings.has_master_key,
            "crypto_backend": settings.crypto_backend.value,
            "sync_cron": settings.sync.schedule_cron,
            "tenant_code": settings.tenant.tenant_code,
            "retention_dry_run": settings.retention.dry_run,
            "db_url_is_placeholder": "CHANGE_ME" in (settings.db_url or ""),
        },
        "notes": list(profile.notes),
    }
    # 再确认档案文件无密钥键
    load_env_profile(args.env)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def _cmd_release_check(args: argparse.Namespace) -> int:
    from zzgate.services.release_checklist import (
        report_to_json,
        report_to_markdown,
        run_release_checklist,
    )

    report = run_release_checklist(
        run_pytest=not args.skip_pytest,
        pytest_timeout_seconds=args.pytest_timeout,
    )
    text = (
        report_to_markdown(report)
        if args.format == "markdown"
        else report_to_json(report)
    )
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_boss_health_daily(args: argparse.Namespace) -> int:
    from zzgate.core.config import DEMO_TENANT_ID
    from zzgate.services.boss_health_daily import (
        build_boss_health_daily,
        report_to_json,
        report_to_text,
    )

    missing = [x.strip() for x in (args.missing or "").split(",") if x.strip()]
    report = build_boss_health_daily(
        tenant_id=args.tenant or DEMO_TENANT_ID,
        lag_seconds=args.lag_seconds,
        gap_count=args.gap_count if args.gap_count is not None else len(missing),
        dead_letter_open=args.dead_letters,
        missing_doc_nos=missing,
    )
    text = report_to_text(report) if args.format == "text" else report_to_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


def _cmd_login_probe(args: argparse.Namespace) -> int:
    from zzgate.services.login_probe import (
        report_to_json,
        report_to_markdown,
        report_to_text,
        run_login_probe,
    )

    report = run_login_probe(protected_path=args.path)
    if args.format == "markdown":
        text = report_to_markdown(report)
    elif args.format == "text":
        text = report_to_text(report)
    else:
        text = report_to_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.overall == "ok" else 1


def _cmd_config_drift(args: argparse.Namespace) -> int:
    from zzgate.services.config_drift import (
        detect_config_drift,
        report_to_json,
        report_to_markdown,
    )

    report = detect_config_drift(archive_path=args.archive or None)
    text = (
        report_to_markdown(report)
        if args.format == "markdown"
        else report_to_json(report)
    )
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.identical else 1


def _cmd_silence_window(args: argparse.Namespace) -> int:
    from zzgate.services.alert_silence import (
        get_silence_store,
        parse_iso_utc,
        reset_silence_store,
        utc_now,
    )

    action = getattr(args, "silence_action", "list")
    store = get_silence_store()
    if action == "reset-demo":
        store = reset_silence_store()
        sys.stdout.write(json.dumps({"ok": True, "windows": []}, ensure_ascii=False) + "\n")
        return 0
    if action == "set":
        win = store.add(
            starts_at=args.starts,
            ends_at=args.ends,
            reason=args.reason,
            tenant_id=args.tenant or None,
            window_id=args.window_id or None,
        )
        sys.stdout.write(json.dumps(win.as_dict(), ensure_ascii=False, indent=2) + "\n")
        return 0
    if action == "clear":
        if args.clear_all:
            n = store.clear_all()
            sys.stdout.write(json.dumps({"cleared": n}, ensure_ascii=False) + "\n")
            return 0
        win = store.clear(args.window_id)
        if win is None:
            sys.stderr.write("window not found\n")
            return 1
        sys.stdout.write(json.dumps(win.as_dict(), ensure_ascii=False, indent=2) + "\n")
        return 0
    if action == "check":
        when = parse_iso_utc(args.at) if args.at else utc_now()
        hit = store.is_silenced(tenant_id=args.tenant or None, when=when)
        payload = {
            "silenced": hit is not None,
            "window": hit.as_dict() if hit else None,
            "at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        return 0 if hit is None else 2
    # list
    items = store.list_windows(
        tenant_id=args.tenant or None,
        include_inactive=args.include_inactive,
    )
    payload = {"items": [w.as_dict() for w in items], "count": len(items)}
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return 0


def _cmd_rollback_handbook(args: argparse.Namespace) -> int:
    from zzgate.services.rollback_handbook import (
        build_rollback_handbook,
        handbook_to_json,
        handbook_to_markdown,
    )

    book = build_rollback_handbook(
        migration_limit=args.limit,
        archive_path=args.archive or None,
    )
    text = (
        handbook_to_markdown(book)
        if args.format == "markdown"
        else handbook_to_json(book)
    )
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


def _cmd_export_audit_by_actor(args: argparse.Namespace) -> int:
    """包 U：操作审计按人过滤导出。"""
    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.audit import export_audit

    rt = get_ops_runtime()
    if args.seed_demo:
        rt.audit.append(
            event_type="api.call",
            tenant_id="00000000-0000-4000-8000-000000000001",
            actor=args.actor,
            request_id="demo-actor-1",
            resource="GET /api/v1/products",
        )
        rt.audit.append(
            event_type="api.call",
            tenant_id="00000000-0000-4000-8000-000000000001",
            actor="other_user",
            request_id="demo-actor-2",
            resource="GET /api/v1/orders",
        )
    try:
        body, trail, rows = export_audit(
            rt.audit,
            fmt=args.format,
            tenant_id=args.tenant or None,
            filter_actor=args.actor,
            limit=args.limit,
            actor="cli",
            export_request_id="cli-audit-by-actor",
        )
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    if args.out:
        Path(args.out).write_text(body if body.endswith("\n") else body + "\n", encoding="utf-8")
    else:
        sys.stdout.write(body if body.endswith("\n") else body + "\n")
    sys.stderr.write(
        json.dumps(
            {
                "row_count": len(rows),
                "filter_actor": args.actor,
                "export_audit_id": trail.audit_id,
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    return 0


def _cmd_tenant_export(args: argparse.Namespace) -> int:
    from zzgate.services.tenant_export import write_tenant_export_zip

    out = Path(args.out or "examples/tenant_export_desensitized.zip")
    path, manifest = write_tenant_export_zip(
        out, include_quality_issues=bool(args.include_quality)
    )
    sys.stdout.write(
        json.dumps(
            {"path": str(path), "bytes": path.stat().st_size, "manifest": manifest.as_dict()},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return 0


def _cmd_sla_board(args: argparse.Namespace) -> int:
    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.request_log import get_request_log_store
    from zzgate.services.sla_board import (
        MemoryRequestSampleStore,
        SlaThresholds,
        build_sla_board,
    )

    samples = MemoryRequestSampleStore()
    for rec in get_request_log_store().query(tenant_id=args.tenant or None, limit=5000):
        samples.add(
            status_code=rec.status_code,
            tenant_id=rec.tenant_id,
            business_code=rec.business_code,
            path=rec.path,
        )
    if args.seed_demo and not samples.samples:
        tid = args.tenant or "demo"
        for _ in range(200):
            samples.add(status_code=200, tenant_id=tid, business_code=0)
        # 1 次 5xx → 可用性 99.5%，刚好踩目标线
        samples.add(status_code=500, tenant_id=tid, business_code=50000)

    rt = get_ops_runtime()
    board = build_sla_board(
        sync_stats=rt.sync_stats if rt.sync_stats.samples else None,
        request_samples=samples,
        tenant_id=args.tenant or None,
        report_date=args.date or None,
        thresholds=SlaThresholds(
            sync_lag_seconds=args.sync_lag_target,
            api_availability_target=args.api_availability_target,
        ),
        sync_lag_seconds=args.sync_lag_seconds,
    )
    text = board.to_markdown() if args.format == "markdown" else board.to_json()
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if board.overall_met else 1


def _cmd_retention_report(args: argparse.Namespace) -> int:
    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.retention_cleanup import RetentionSettings
    from zzgate.services.retention_report import build_retention_policy_report

    rt = get_ops_runtime()
    settings = RetentionSettings(
        audit_days=args.audit_days,
        dead_letter_days=args.dead_letter_days,
        dry_run=not args.apply,
    )
    report = build_retention_policy_report(
        audit_store=rt.audit,
        dead_letter_store=rt.dead_letters,
        settings=settings,
        dry_run=not args.apply,
    )
    text = report.to_markdown() if args.format == "markdown" else report.to_json()
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.compliant else 1


def _cmd_sync_daily_board(args: argparse.Namespace) -> int:
    """包 X：17:30 日同步水位看板。"""
    from datetime import datetime, timezone

    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.sync_daily_board import build_sync_daily_board

    rt = get_ops_runtime()
    board = build_sync_daily_board(
        tenant_id=args.tenant or "t1",
        sync_log=rt.sync_log,
        now=datetime.now(timezone.utc),
        lag_threshold_seconds=args.lag_threshold,
    )
    text = json.dumps(board.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if board.overall_healthy else 1


def _cmd_biz_daily_pack(args: argparse.Namespace) -> int:
    """包 X：经营日报数据包。"""
    from zzgate.services.biz_daily_pack import build_biz_daily_pack, demo_pack_source

    src = demo_pack_source(tenant_id=args.tenant) if args.seed_demo else demo_pack_source(
        tenant_id=args.tenant
    )
    pack = build_biz_daily_pack(
        tenant_id=args.tenant,
        source=src,
        report_date=args.date or None,
    )
    text = json.dumps(pack.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_refresh_demo_seed(args: argparse.Namespace) -> int:
    """包 X：演示租户一键刷新种子（只写演示库）。"""
    import os

    from zzgate.services.demo_seed_refresh import DemoSeedGuardError, refresh_demo_seed

    environ = dict(os.environ)
    if args.env:
        environ["ZZ_ENV"] = args.env
    try:
        result = refresh_demo_seed(
            out_path=args.out or None,
            include_quality_issues=not args.clean,
            refresh_readonly=not args.skip_readonly,
            write_postgres=False,
            environ=environ,
        )
    except DemoSeedGuardError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    sys.stdout.write(json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n")
    return 0


def _cmd_staff_sales_rank(args: argparse.Namespace) -> int:
    """包 AA：业务员销售排行（日/月）。"""
    from datetime import date

    from zzgate.services.readonly_data import ReadonlyStore
    from zzgate.services.staff_sales_rank import build_staff_sales_rank

    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    store = ReadonlyStore()
    if as_of is None:
        raw = (store.finance() or {}).get("as_of_date")
        as_of = date.fromisoformat(str(raw)[:10]) if raw else date.today()
    payload = build_staff_sales_rank(
        orders=store.orders(limit=500),
        period=args.period,
        as_of=as_of,
        limit=args.limit,
        staff_code=args.staff or None,
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_l1l2_delivery(args: argparse.Namespace) -> int:
    """包 AJ：L1+L2 开工交付面（七项确认 · 旁路只读）。"""
    from zzgate.core.config import RetentionConfig
    from zzgate.services.l1l2_delivery import (
        build_l1l2_delivery,
        report_to_markdown,
    )

    report = build_l1l2_delivery(
        retention=RetentionConfig(),
        run_demo=bool(args.demo),
    )
    if args.format == "markdown":
        text = report_to_markdown(report)
    else:
        text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if report.ok else 1


def _cmd_onboarding_health(args: argparse.Namespace) -> int:
    """包 AA：租户接入健康检查（密钥/同步/webhook）。"""
    from zzgate.api.deps import get_ops_runtime
    from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET
    from zzgate.services.onboarding_health import (
        build_onboarding_health,
        sync_signals_from_log,
    )
    from zzgate.services.tenant_provision import get_provision_store

    tid = args.tenant or "t1"
    rt = get_ops_runtime()
    success, last_ok, last_fail = sync_signals_from_log(rt.sync_log.records, tenant_id=tid)
    provisioned = False
    has_hmac = False
    for tenant in get_provision_store().list_tenants():
        if str(tenant.tenant_id) == str(tid):
            provisioned = True
            has_hmac = bool(tenant.hmac_ciphertext)
            break
    report = build_onboarding_health(
        tenant_id=tid,
        has_demo_pair=bool(DEMO_API_KEY) and bool(DEMO_API_SECRET),
        provisioned=provisioned,
        has_encrypted_hmac_slot=has_hmac,
        sync_success_count=success,
        last_ok_at=last_ok,
        last_fail_reason=last_fail,
        webhook_endpoints=rt.webhooks.list_endpoints(tenant_id=tid),
    )
    text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if report.overall_ready else 1


def _cmd_usage_daily(args: argparse.Namespace) -> int:
    """包 AA：API 用量日报 + 配额预警。"""
    from zzgate.services.usage_daily import build_usage_daily

    tid = None if (args.tenant or "").strip().lower() == "all" else (args.tenant or None)
    report = build_usage_daily(
        tenant_id=tid,
        warn_bps=args.warn_bps,
        critical_bps=args.critical_bps,
    )
    text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 1 if report.critical_count else 0


def _cmd_mobile_home_card(args: argparse.Namespace) -> int:
    """包 AA：移动端经营首页一张卡。"""
    from datetime import date

    from zzgate.services.mobile_home_card import build_mobile_home_card_from_store
    from zzgate.services.readonly_data import ReadonlyStore

    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    card = build_mobile_home_card_from_store(
        ReadonlyStore(),
        as_of=as_of,
        alert_limit=args.alert_limit,
    )
    text = json.dumps(card, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0



def _cmd_seat_savings(args: argparse.Namespace) -> int:
    """包 AB：ERP 席位降本估算。"""
    from zzgate.services.seat_savings import build_seat_savings

    report = build_seat_savings(
        original_seats=args.original_seats,
        frontline_seats=args.frontline_seats,
        seat_annual_price_fen=args.seat_annual_price_fen,
        zz_annual_fee_fen=args.zz_annual_fee_fen,
    )
    text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_copy_coverage(args: argparse.Namespace) -> int:
    """包 AB/AE：全量复制同步覆盖率（可选挂水位）。"""
    from datetime import date

    from zzgate.services.copy_coverage import build_copy_coverage

    start = date.fromisoformat(args.window_from) if args.window_from else date(2026, 11, 1)
    end = date.fromisoformat(args.window_to) if args.window_to else date(2026, 11, 7)
    report = build_copy_coverage(
        tenant_id=args.tenant,
        window_start=start,
        window_end=end,
        include_watermark=bool(getattr(args, "include_watermark", False)),
    )
    text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if report.gap_count == 0 else 1


def _cmd_sync_watermark(args: argparse.Namespace) -> int:
    """包 AE：实体水位 + 失败可补跑。"""
    from zzgate.services.sync_watermark import build_sync_watermark

    report = build_sync_watermark(
        tenant_id=args.tenant,
        lag_threshold_seconds=int(args.lag_threshold),
    )
    text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if report.overall_status == "ok" else 1


def _cmd_native_attendance(args: argparse.Namespace) -> int:
    """包 AE：泽众自有考勤录入 / 列表。"""
    from zzgate.services.native_entries import create_attendance, list_attendance

    if args.list or not args.staff_code:
        payload = list_attendance(
            tenant_id=args.tenant,
            biz_date=args.biz_date or None,
            staff_code=args.staff_code or None,
        )
    else:
        payload = create_attendance(
            tenant_id=args.tenant,
            staff_code=args.staff_code,
            staff_name=args.staff_name or args.staff_code,
            biz_date=args.biz_date or "2026-11-20",
            status=args.status,
            hours=float(args.hours),
            note=args.note or None,
        )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_native_payroll(args: argparse.Namespace) -> int:
    """包 AE：泽众自有薪资录入 / 列表。"""
    from zzgate.services.native_entries import create_payroll, list_payroll

    if args.list or args.amount_fen is None:
        payload = list_payroll(
            tenant_id=args.tenant,
            period=args.period or None,
            staff_code=args.staff_code or None,
        )
    else:
        payload = create_payroll(
            tenant_id=args.tenant,
            staff_code=args.staff_code,
            staff_name=args.staff_name or args.staff_code,
            period=args.period or "2026-11",
            amount_fen=int(args.amount_fen),
            note=args.note or None,
        )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_unified_view(args: argparse.Namespace) -> int:
    """包 AE：双源汇合统一口径。"""
    from zzgate.services.readonly_data import ReadonlyStore
    from zzgate.services.unified_ops_view import build_unified_ops_view_from_store

    payload = build_unified_ops_view_from_store(
        ReadonlyStore(),
        tenant_id=args.tenant,
        source=args.source or None,
        kind=args.kind or None,
        biz_date=args.biz_date or None,
        limit=int(args.limit),
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_issues(args: argparse.Namespace) -> int:
    """包 AF：问题点挖掘清单（紧急度降序）。"""
    from zzgate.services.issue_miner import build_issue_list_from_store
    from zzgate.services.readonly_data import ReadonlyStore

    payload = build_issue_list_from_store(
        ReadonlyStore(),
        tenant_id=args.tenant,
        limit=int(args.limit),
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_top_issue(args: argparse.Namespace) -> int:
    """包 AF：最严重项老板提醒。"""
    from zzgate.services.issue_miner import get_top_issue
    from zzgate.services.readonly_data import ReadonlyStore

    payload = get_top_issue(ReadonlyStore(), tenant_id=args.tenant)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_issue_choice(args: argparse.Namespace) -> int:
    """包 AF：自动处理 / 优先第几项。"""
    from zzgate.services.issue_miner import record_issue_choice
    from zzgate.services.readonly_data import ReadonlyStore

    payload = record_issue_choice(
        tenant_id=args.tenant,
        mode=args.mode,
        priority=int(args.priority) if args.priority is not None else None,
        store=ReadonlyStore(),
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_remediation_plan(args: argparse.Namespace) -> int:
    """包 AG：泽众侧改造计划生成（可选立即落任务）。"""
    from zzgate.services.readonly_data import ReadonlyStore
    from zzgate.services.remediation_plan import build_remediation_plan

    payload = build_remediation_plan(
        tenant_id=args.tenant,
        issue_id=args.issue_id or None,
        choice_id=args.choice_id or None,
        priority=int(args.priority) if args.priority is not None else None,
        execute=not bool(args.no_execute),
        store=ReadonlyStore(),
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_remediation_guard(args: argparse.Namespace) -> int:
    """包 AG：改造只写泽众、禁写原 ERP 自检。"""
    from zzgate.services.remediation_plan import run_remediation_guard

    payload = run_remediation_guard(tenant_id=args.tenant)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_remediation_status(args: argparse.Namespace) -> int:
    """包 AI：执行进度查询 / 闭环状态回写。"""
    from zzgate.services.remediation_plan import (
        get_remediation_progress,
        patch_remediation_status,
    )

    try:
        if args.set_status:
            payload = patch_remediation_status(
                plan_id=args.plan_id,
                tenant_id=args.tenant,
                status=args.set_status,
                note=args.note or None,
            )
        else:
            payload = get_remediation_progress(
                plan_id=args.plan_id,
                tenant_id=args.tenant,
            )
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_auto_gate(args: argparse.Namespace) -> int:
    """包 AI：自动处理人审闸门。"""
    from zzgate.services.auto_gate import get_auto_gate_report
    from zzgate.services.readonly_data import ReadonlyStore

    try:
        payload = get_auto_gate_report(
            tenant_id=args.tenant,
            issue_id=args.issue_id or None,
            choice_id=args.choice_id or None,
            priority=int(args.priority) if args.priority is not None else None,
            urgency=float(args.urgency) if args.urgency is not None else None,
            category=args.category or None,
            mode=args.mode,
            store=ReadonlyStore(),
        )
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_sync_health_daily(args: argparse.Namespace) -> int:
    """包 AH：同步健康日报（白话 + 一键补跑入口）。"""
    from zzgate.services.sync_health_daily import build_sync_health_daily

    lag = None if args.lag_seconds < 0 else float(args.lag_seconds)
    report = build_sync_health_daily(
        tenant_id=args.tenant,
        lag_seconds=lag,
        gap_count=int(args.gap_count) if args.gap_count >= 0 else None,
        dead_letter_open=int(args.dead_letters),
    )
    text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if report.light == "green" and report.resumable_count == 0 else 1


def _cmd_issue_evidence(args: argparse.Namespace) -> int:
    """包 AH：问题证据链可对拍。"""
    from zzgate.services.issue_miner import build_issue_evidence
    from zzgate.services.readonly_data import ReadonlyStore

    try:
        payload = build_issue_evidence(
            tenant_id=args.tenant,
            issue_id=args.issue_id,
            store=ReadonlyStore(),
        )
    except ValueError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_sample_reconcile(args: argparse.Namespace) -> int:
    """包 AB：复制库抽样对拍（金额/单号）。"""
    from zzgate.services.copy_sample_reconcile import (
        build_copy_sample_reconcile,
        report_to_markdown,
    )

    report = build_copy_sample_reconcile(
        tenant_id=args.tenant,
        sample_size=args.sample_size,
        seed=args.seed,
    )
    if args.format == "markdown":
        text = report_to_markdown(report)
    else:
        text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if report.all_matched else 1


def _cmd_factory_work_orders(args: argparse.Namespace) -> int:
    """包 AD：工厂工序卡只读清单。"""
    from zzgate.services.readonly_data import ReadonlyStore
    from zzgate.services.work_orders import build_work_orders_from_store

    payload = build_work_orders_from_store(
        ReadonlyStore(),
        status=args.status or None,
        workshop=args.workshop or None,
        product_sku=args.sku or None,
        limit=args.limit,
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_factory_kitting_gaps(args: argparse.Namespace) -> int:
    """包 AD：齐套缺口只读视图。"""
    from zzgate.services.kitting_gaps import build_kitting_gaps_from_store
    from zzgate.services.readonly_data import ReadonlyStore

    payload = build_kitting_gaps_from_store(
        ReadonlyStore(),
        wo_no=args.wo or None,
        product_sku=args.sku or None,
        short_only=bool(args.short_only),
        limit=args.limit,
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_boss_daily(args: argparse.Namespace) -> int:
    """包 AD：老板一页经营日报（含席位降本摘要）。"""
    from datetime import date

    from zzgate.services.boss_daily import build_boss_daily_from_store
    from zzgate.services.readonly_data import ReadonlyStore

    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    payload = build_boss_daily_from_store(
        ReadonlyStore(),
        as_of=as_of,
        alert_limit=args.alert_limit,
        erp_seats_before=args.erp_seats_before,
        erp_entry_seats_after=args.erp_entry_seats,
        seat_price_fen_per_year=args.seat_price_fen,
        zz_annual_fee_fen=args.zz_annual_fee_fen,
    )
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_supervise_templates(args: argparse.Namespace) -> int:
    """包 AD：监管端权限模板（老板/运营/仓管）。"""
    from zzgate.services.supervise_templates import list_supervise_templates

    payload = list_supervise_templates(template_id=args.template or None)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_m0_checklist(args: argparse.Namespace) -> int:
    checked_ids: list[str] = []
    notes: dict[str, str] = {}
    checked_map: dict[str, bool] | None = None
    if args.input:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        checked_ids = list(payload.get("checked_ids") or [])
        notes = dict(payload.get("notes") or {})
        if payload.get("checked_map") is not None:
            checked_map = {str(k): bool(v) for k, v in payload["checked_map"].items()}
    if args.checked.strip():
        checked_ids.extend(x.strip() for x in args.checked.split(",") if x.strip())
    report = build_m0_checklist_report(
        tenant_code=args.tenant,
        checked_ids=checked_ids,
        notes=notes,
        checked_map=checked_map,
    )
    text = m0_to_markdown(report) if args.format == "markdown" else m0_to_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


def _cmd_provision_tenant(args: argparse.Namespace) -> int:
    import os

    master = os.environ.get("ZZ_MASTER_KEY", "").strip() or "zzgate-dev-master-key-not-real"
    result = provision_tenant(
        tenant_code=args.code,
        name=args.name or args.code,
        adapter_type=args.adapter,
        tz_name=args.timezone,
        master_key=master,
        db_dsn_placeholder="" if args.dsn_slot else None,
        m0_checked_ids=[x.strip() for x in args.m0_checked.split(",") if x.strip()],
    )
    text = json.dumps(result.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_sync_reconcile(args: argparse.Namespace) -> int:
    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
    from zzgate.repo.udm_store import MemoryUdmStore
    from zzgate.services.sync_pipeline import SyncPipeline
    from zzgate.services.sync_reconcile import (
        build_sync_reconcile_report,
        report_to_json as recon_json,
        report_to_markdown as recon_md,
    )

    root = Path(__file__).resolve().parents[2]
    mapping = Path(args.mapping) if args.mapping else root / "config" / "mapping.gjp.example.yaml"
    fixture = Path(args.fixture) if args.fixture else root / "examples" / "gjp_mock_rows.json"
    tenant = args.tenant or "00000000-0000-4000-8000-000000000001"
    adapter = GjpSqlServerAdapter(mapping, mock_fixture=fixture)
    store = MemoryUdmStore()
    if not args.no_seed:
        SyncPipeline(adapter=adapter, store=store).run_entity(tenant, "doc_header")
    report = build_sync_reconcile_report(tenant_id=tenant, adapter=adapter, store=store)
    text = recon_md(report) if args.format == "markdown" else recon_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.matched else 1


def _cmd_sync_dry_run(args: argparse.Namespace) -> int:
    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
    from zzgate.repo.udm_store import MemoryUdmStore
    from zzgate.services.sync_dry_run import result_to_json, run_sync_dry_run
    from zzgate.services.sync_pipeline import SyncPipeline

    root = Path(__file__).resolve().parents[2]
    mapping = Path(args.mapping) if args.mapping else root / "config" / "mapping.gjp.example.yaml"
    fixture = Path(args.fixture) if args.fixture else root / "examples" / "gjp_mock_rows.json"
    tenant = args.tenant or "00000000-0000-4000-8000-000000000001"
    adapter = GjpSqlServerAdapter(mapping, mock_fixture=fixture)
    store = MemoryUdmStore()
    if args.seed_first:
        SyncPipeline(adapter=adapter, store=store).run_entity(tenant, args.entity)
    result = run_sync_dry_run(
        adapter=adapter,
        tenant_id=tenant,
        entity=args.entity,
        store=store,
        sample_limit=args.samples,
    )
    text = result_to_json(result)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_yesterday_check(args: argparse.Namespace) -> int:
    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
    from zzgate.repo.udm_store import MemoryUdmStore
    from zzgate.services.sync_pipeline import SyncPipeline
    from zzgate.services.yesterday_doc_check import (
        build_yesterday_doc_check,
        report_to_json as y_json,
        report_to_markdown as y_md,
    )

    root = Path(__file__).resolve().parents[2]
    mapping = Path(args.mapping) if args.mapping else root / "config" / "mapping.gjp.example.yaml"
    fixture = Path(args.fixture) if args.fixture else root / "examples" / "gjp_mock_rows.json"
    tenant = args.tenant or "00000000-0000-4000-8000-000000000001"
    adapter = GjpSqlServerAdapter(mapping, mock_fixture=fixture)
    store = MemoryUdmStore()
    if not args.no_seed:
        SyncPipeline(adapter=adapter, store=store).run_entity(tenant, "doc_header")
    report = build_yesterday_doc_check(
        tenant_id=tenant,
        adapter=adapter,
        store=store,
        biz_date=args.biz_date or None,
    )
    text = y_md(report) if args.format == "markdown" else y_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.matched else 1


def _cmd_ar_daycut(args: argparse.Namespace) -> int:
    from zzgate.services.ar_daycut import (
        freeze_ar_daycut_from_fixture,
        get_ar_daycut_store,
        recall_ar_daycut,
        snapshot_to_json,
        snapshot_to_markdown,
    )

    root = Path(__file__).resolve().parents[2]
    fixture = Path(args.fixture) if args.fixture else root / "examples" / "ar_aging_fixture.json"
    tenant = args.tenant or "00000000-0000-4000-8000-000000000001"
    store = get_ar_daycut_store()

    if args.action == "freeze":
        result = freeze_ar_daycut_from_fixture(
            tenant_id=tenant,
            fixture_path=fixture,
            store=store,
            force=args.force,
            as_of=args.as_of or None,
        )
        snap = result.snapshot
        payload = result.as_dict()
        text = (
            snapshot_to_markdown(snap)
            if args.format == "markdown"
            else json.dumps(payload, ensure_ascii=False, indent=2)
        )
        if args.out:
            Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        else:
            sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return 0

    if args.action == "recall":
        if not args.as_of:
            sys.stderr.write("--as-of required for recall\n")
            return 2
        snap = recall_ar_daycut(tenant_id=tenant, as_of=args.as_of, store=store)
        if snap is None:
            sys.stderr.write(f"no daycut snapshot for {args.as_of}\n")
            return 1
        text = (
            snapshot_to_markdown(snap)
            if args.format == "markdown"
            else snapshot_to_json(snap)
        )
        if args.out:
            Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        else:
            sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return 0

    if args.action == "dates":
        dates = store.list_dates(tenant)
        text = json.dumps({"tenant_id": tenant, "dates": dates}, ensure_ascii=False, indent=2)
        sys.stdout.write(text + "\n")
        return 0

    sys.stderr.write(f"unknown action: {args.action}\n")
    return 2


def _cmd_sync_health(args: argparse.Namespace) -> int:
    from zzgate.services.sync_watermark_health import (
        report_to_json as h_json,
        report_to_markdown as h_md,
        score_from_signals,
    )

    report = score_from_signals(
        tenant_id=args.tenant or "00000000-0000-4000-8000-000000000001",
        lag_seconds=None if args.lag_seconds < 0 else float(args.lag_seconds),
        gap_count=args.gap_count,
        dead_letter_open=args.dead_letters,
    )
    text = h_md(report) if args.format == "markdown" else h_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.light == "green" else 1


def _cmd_sync_calendar(args: argparse.Namespace) -> int:
    from zzgate.api.deps import get_ops_runtime
    from zzgate.core.config import load_settings
    from zzgate.core.demo_credentials import DEMO_TENANT_ID
    from zzgate.services.sync_window_calendar import (
        build_sync_window_calendar,
        calendar_to_json,
        calendar_to_markdown,
        record_skip,
    )

    settings = load_settings(yaml_path=args.config or None)
    tid = args.tenant or settings.tenant.tenant_id or str(DEMO_TENANT_ID)
    rt = get_ops_runtime()
    if args.seed_skip:
        record_skip(
            rt.sync_log,
            tenant_id=tid,
            reason=args.seed_skip,
        )
    cal = build_sync_window_calendar(
        tenant_id=tid,
        from_date=args.from_date,
        to_date=args.to_date or args.from_date,
        sync_log=rt.sync_log,
        settings=settings,
    )
    text = (
        calendar_to_markdown(cal)
        if args.format == "markdown"
        else calendar_to_json(cal)
    )
    if args.out:
        Path(args.out).write_text(
            text if text.endswith("\n") else text + "\n", encoding="utf-8"
        )
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


def _cmd_field_diagnose(args: argparse.Namespace) -> int:
    from zzgate.api.deps import get_ops_runtime
    from zzgate.core.config import load_settings
    from zzgate.services.connectivity_diag import (
        report_to_json,
        report_to_markdown,
        report_to_text,
        run_connectivity_diag,
    )

    settings = load_settings(yaml_path=args.config or None)
    rt = get_ops_runtime()
    report = run_connectivity_diag(
        tenant_id=args.tenant or settings.tenant.tenant_id,
        settings=settings,
        mapping_path=args.mapping or None,
        probe_path=args.probe or None,
        sync_log=rt.sync_log,
        dead_letters=rt.dead_letters,
        lag_seconds=args.lag_seconds,
        gap_count=args.gap_count,
    )
    if args.format == "markdown":
        text = report_to_markdown(report)
    elif args.format == "text":
        text = report_to_text(report)
    else:
        text = report_to_json(report)
    if args.out:
        Path(args.out).write_text(
            text if text.endswith("\n") else text + "\n", encoding="utf-8"
        )
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.overall != "fail" else 1


def _cmd_readonly_cache(args: argparse.Namespace) -> int:
    from zzgate.core.demo_credentials import DEMO_TENANT_ID
    from zzgate.services.readonly_cache import (
        SourceOfflineError,
        SourceTimeoutError,
        get_readonly_cache,
        reset_readonly_cache,
    )
    from zzgate.services.readonly_data import get_store

    tid = args.tenant or str(DEMO_TENANT_ID)
    cache = get_readonly_cache()
    action = args.cache_action
    if action == "reset":
        reset_readonly_cache()
        sys.stdout.write(json.dumps({"reset": True}, ensure_ascii=False) + "\n")
        return 0
    if action == "list":
        entries = cache.list_entries()
        sys.stdout.write(
            json.dumps({"entries": entries, "count": len(entries)}, ensure_ascii=False, indent=2)
            + "\n"
        )
        return 0
    if action == "put":
        items = get_store().products()
        payload = {"items": items, "count": len(items)}
        snap = cache.put(tenant_id=tid, resource=args.resource, payload=payload)
        sys.stdout.write(json.dumps(snap.as_dict(), ensure_ascii=False, indent=2) + "\n")
        return 0
    if action == "get":
        result = cache.read_cached(tid, args.resource, allow_expired=not args.no_expired)
        sys.stdout.write(json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n")
        return 0 if result.status != "miss" else 1
    if action == "fetch":
        def _fetcher():
            if args.simulate == "timeout":
                raise SourceTimeoutError("simulated timeout")
            if args.simulate == "offline":
                raise SourceOfflineError("simulated offline")
            items = get_store().products()
            return {"items": items, "count": len(items)}

        result = cache.get_or_fetch(
            tenant_id=tid,
            resource=args.resource,
            fetcher=_fetcher,
            allow_expired=not args.no_expired,
        )
        sys.stdout.write(json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n")
        return 0 if result.payload is not None else 1
    sys.stderr.write(f"unknown cache action: {action}\n")
    return 2



def _cmd_amount_consistency(args: argparse.Namespace) -> int:
    from zzgate.services.amount_consistency import (
        build_amount_consistency_report,
        demo_amount_fixture,
        report_to_json as ac_json,
        report_to_markdown as ac_md,
    )

    tenant = args.tenant or "demo-tenant"
    headers, lines = demo_amount_fixture(tenant_id=tenant)
    report = build_amount_consistency_report(
        tenant_id=tenant, headers=headers, lines=lines
    )
    text = ac_md(report) if args.format == "markdown" else ac_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_udm_integrity(args: argparse.Namespace) -> int:
    from zzgate.services.udm_integrity import (
        build_udm_integrity_report,
        demo_integrity_fixture,
        report_to_json as ui_json,
        report_to_markdown as ui_md,
    )

    tenant = args.tenant or "demo-tenant"
    headers, lines = demo_integrity_fixture(tenant_id=tenant)
    report = build_udm_integrity_report(
        tenant_id=tenant,
        headers=headers,
        lines=lines,
        flag_cross_date_dup=not args.no_cross_date,
    )
    text = ui_md(report) if args.format == "markdown" else ui_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_master_data_audit(args: argparse.Namespace) -> int:
    from zzgate.services.audit import reset_audit_sink
    from zzgate.services.master_data_audit import (
        demo_master_snapshots,
        emit_master_data_changes,
        report_to_json as md_json,
        report_to_markdown as md_md,
    )

    tenant = args.tenant or "demo-tenant"
    pb, pa, kb, ka = demo_master_snapshots(tenant_id=tenant)
    if args.entity == "md_partner":
        before, after = kb, ka
    else:
        before, after = pb, pa
    sink = reset_audit_sink()
    report = emit_master_data_changes(
        tenant_id=tenant,
        entity=args.entity,
        before_rows=before,
        after_rows=after,
        sink=sink,
        actor="cli",
    )
    text = md_md(report) if args.format == "markdown" else md_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.emitted >= 0 else 1


def _cmd_sync_lock(args: argparse.Namespace) -> int:
    from zzgate.core.demo_credentials import DEMO_TENANT_ID
    from zzgate.services.sync_idempotent_lock import (
        SyncLockAlreadyDoneError,
        SyncLockBusyError,
        get_sync_idempotent_lock,
        reset_sync_idempotent_lock,
        window_id_for,
    )

    tid = args.tenant or str(DEMO_TENANT_ID)
    if args.lock_action == "reset":
        reset_sync_idempotent_lock()
        payload = {"action": "reset", "tenant_id": tid}
    else:
        lock = get_sync_idempotent_lock()
        wid = args.window_id or window_id_for()
        if args.lock_action == "status":
            rec = lock.get(tid, wid)
            payload = {
                "action": "status",
                "window_id": wid,
                "lock": None if rec is None else rec.as_dict(),
            }
        elif args.lock_action == "release":
            rec = lock.store.release(tid, wid)
            payload = {
                "action": "release",
                "window_id": wid,
                "lock": None if rec is None else rec.as_dict(),
            }
        elif args.lock_action == "done":
            rec = lock.mark_done(tid, wid)
            if rec is None:
                sys.stderr.write(f"no lock for tenant={tid} window={wid}\n")
                return 1
            payload = {"action": "done", "lock": rec.as_dict()}
        else:
            try:
                rec = lock.try_acquire(
                    tid, window_id=wid, force=args.force, holder="zzgate.cli"
                )
            except (SyncLockBusyError, SyncLockAlreadyDoneError) as exc:
                sys.stderr.write(str(exc) + "\n")
                return 1
            payload = {"action": args.lock_action, "lock": rec.as_dict()}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0


def _cmd_sync_resume(args: argparse.Namespace) -> int:
    from pathlib import Path as P

    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
    from zzgate.core.demo_credentials import DEMO_TENANT_ID
    from zzgate.repo.udm_store import MemorySyncStateStore, MemoryUdmStore
    from zzgate.services.sync_pipeline import SyncPipeline
    from zzgate.services.sync_resume import (
        DEFAULT_SYNC_ENTITIES,
        reset_resume_store,
        run_sync_with_resume,
    )

    root = P(__file__).resolve().parents[2]
    mapping = P(args.mapping) if args.mapping else root / "config" / "mapping.gjp.example.yaml"
    fixture = P(args.fixture) if args.fixture else root / "examples" / "gjp_mock_rows.json"
    tid = args.tenant or str(DEMO_TENANT_ID)
    if args.fresh:
        reset_resume_store()
    adapter = GjpSqlServerAdapter(mapping, mock_fixture=fixture)
    pipe = SyncPipeline(
        adapter=adapter,
        store=MemoryUdmStore(),
        sync_state=MemorySyncStateStore(),
    )
    ents = [e.strip() for e in args.entities.split(",") if e.strip()] or list(
        DEFAULT_SYNC_ENTITIES
    )
    result = run_sync_with_resume(
        pipeline=pipe,
        tenant_id=tid,
        entities=ents,
        resume=not args.fresh,
        fail_on_entity=args.fail_on or None,
    )
    text = json.dumps(result.as_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if result.status != "failed" else 1


def _cmd_sync_sample_compare(args: argparse.Namespace) -> int:
    from pathlib import Path as P

    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
    from zzgate.core.demo_credentials import DEMO_TENANT_ID
    from zzgate.repo.udm_store import MemoryUdmStore
    from zzgate.services.sync_pipeline import SyncPipeline
    from zzgate.services.sync_sample_compare import (
        build_sync_sample_compare,
        report_to_json,
        report_to_markdown,
    )

    root = P(__file__).resolve().parents[2]
    mapping = P(args.mapping) if args.mapping else root / "config" / "mapping.gjp.example.yaml"
    fixture = P(args.fixture) if args.fixture else root / "examples" / "gjp_mock_rows.json"
    tid = args.tenant or str(DEMO_TENANT_ID)
    adapter = GjpSqlServerAdapter(mapping, mock_fixture=fixture)
    store = MemoryUdmStore()
    if not args.no_seed:
        SyncPipeline(adapter=adapter, store=store).run_entity(tid, "doc_header")
    report = build_sync_sample_compare(
        tenant_id=tid,
        adapter=adapter,
        store=store,
        sample_size=args.sample_size,
        seed=args.seed,
    )
    text = (
        report_to_markdown(report)
        if args.format == "markdown"
        else report_to_json(report)
    )
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.all_matched else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zzgate", description="ZZGate CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_health = sub.add_parser("data-health", help="输出租户数据健康报告（脱敏）")
    p_health.add_argument("--format", choices=("json", "markdown"), default="json")
    p_health.add_argument("--out", help="写入文件；默认 stdout")
    p_health.add_argument(
        "--clean",
        action="store_true",
        help="使用无故意质量问题的干净演示包",
    )
    p_health.set_defaults(func=_cmd_data_health)

    p_seed = sub.add_parser("seed-demo", help="生成演示租户样例包 JSON")
    p_seed.add_argument(
        "--out",
        default="examples/demo_tenant_pack.json",
        help="输出路径（默认 examples/demo_tenant_pack.json）",
    )
    p_seed.add_argument(
        "--clean",
        action="store_true",
        help="不植入空值/负库存/死信等演示问题",
    )
    p_seed.set_defaults(func=_cmd_seed_demo)

    p_sync = sub.add_parser(
        "sync-once",
        help="手动补跑每日单据同步（默认 mock 管家婆；旁路只读）",
    )
    p_sync.add_argument("--config", default="", help="settings YAML（无密钥）")
    p_sync.add_argument("--tenant", default="", help="tenant UUID；默认演示租户")
    p_sync.add_argument(
        "--force",
        action="store_true",
        help="忽略 sync.enabled=false",
    )
    p_sync.add_argument(
        "--live",
        action="store_true",
        help="使用环境变量 ZZ_GJP_DSN（禁止把 DSN 写入 YAML）",
    )
    p_sync.set_defaults(func=_cmd_sync_once)

    p_status = sub.add_parser(
        "sync-status",
        help="查看今天是否已同步成功（Asia/Shanghai 自然日）",
    )
    p_status.add_argument("--config", default="", help="settings YAML（无密钥）")
    p_status.add_argument("--tenant", default="", help="tenant UUID；默认演示租户")
    p_status.set_defaults(func=_cmd_sync_status)

    p_map = sub.add_parser(
        "mapping-wizard",
        help="管家婆字段映射向导：探测报告 → 映射校验",
    )
    p_map.add_argument("--probe", required=True, help="GjpProbe mock schema JSON")
    p_map.add_argument("--mapping", required=True, help="mapping YAML")
    p_map.add_argument("--format", choices=("json", "text"), default="text")
    p_map.add_argument("--out", default="", help="写入文件；默认 stdout")
    p_map.set_defaults(func=_cmd_mapping_wizard)

    p_drill = sub.add_parser("backup-drill", help="备份恢复一键演练（默认 dry-run）")
    p_drill.add_argument("--dir", default="var/backup_drill")
    p_drill.add_argument("--live", action="store_true", help="尝试 live dump（需 ZZ_DB_URL）")
    p_drill.add_argument("--format", choices=("json", "text"), default="text")
    p_drill.add_argument("--out", default="")
    p_drill.set_defaults(func=_cmd_backup_drill)

    p_m0 = sub.add_parser("m0-checklist", help="客户接入 M0 勘查 10 项勾选报告")
    p_m0.add_argument("--tenant", default="demo-tenant")
    p_m0.add_argument("--checked", default="", help="逗号分隔已勾选 id")
    p_m0.add_argument("--input", default="", help="JSON 勾选输入")
    p_m0.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_m0.add_argument("--out", default="")
    p_m0.set_defaults(func=_cmd_m0_checklist)

    p_prov = sub.add_parser("provision-tenant", help="租户一键开通（建租户/加密槽/发 Key/M0）")
    p_prov.add_argument("--code", required=True, help="tenant_code")
    p_prov.add_argument("--name", default="", help="显示名")
    p_prov.add_argument("--adapter", default="gjp", choices=("gjp", "zz_native", "csv"))
    p_prov.add_argument("--timezone", default="Asia/Shanghai")
    p_prov.add_argument(
        "--dsn-slot",
        action="store_true",
        default=True,
        help="创建加密 db_dsn 槽（空占位，无真实 DSN）",
    )
    p_prov.add_argument("--no-dsn-slot", action="store_false", dest="dsn_slot")
    p_prov.add_argument("--m0-checked", default="", help="开通时预勾选的 M0 id")
    p_prov.add_argument("--out", default="")
    p_prov.set_defaults(func=_cmd_provision_tenant)

    p_recon = sub.add_parser("sync-reconcile", help="按日对账：源端单据数 vs UDM")
    p_recon.add_argument("--tenant", default="")
    p_recon.add_argument("--mapping", default="")
    p_recon.add_argument("--fixture", default="")
    p_recon.add_argument("--no-seed", action="store_true", help="不对齐前先灌 mock UDM")
    p_recon.add_argument("--format", choices=("json", "markdown"), default="json")
    p_recon.add_argument("--out", default="")
    p_recon.set_defaults(func=_cmd_sync_reconcile)

    p_dry = sub.add_parser("sync-dry-run", help="同步预演：不落库，出插入/更新/跳过计数")
    p_dry.add_argument("--tenant", default="")
    p_dry.add_argument(
        "--entity",
        default="doc_header",
        choices=("doc_header", "md_product", "md_partner"),
    )
    p_dry.add_argument("--mapping", default="")
    p_dry.add_argument("--fixture", default="")
    p_dry.add_argument(
        "--seed-first",
        action="store_true",
        help="先真实灌库再预演（用于观察 skip/update）",
    )
    p_dry.add_argument("--samples", type=int, default=5)
    p_dry.add_argument("--out", default="")
    p_dry.set_defaults(func=_cmd_sync_dry_run)

    p_ret = sub.add_parser(
        "retention-cleanup",
        help="审计/死信按保留期清理（默认 dry-run；包 H）",
    )
    p_ret.add_argument("--audit-days", type=int, default=180)
    p_ret.add_argument("--dead-letter-days", type=int, default=90)
    p_ret.add_argument(
        "--apply",
        action="store_true",
        help="真正删除；默认只预演",
    )
    p_ret.add_argument("--format", choices=("json", "text"), default="text")
    p_ret.add_argument("--out", default="")
    p_ret.set_defaults(func=_cmd_retention_cleanup)

    p_oa = sub.add_parser("export-openapi", help="导出 OpenAPI JSON（对外发布包）")
    p_oa.add_argument(
        "--out",
        default="publish/openapi.json",
        help="输出路径（默认 publish/openapi.json）",
    )
    p_oa.set_defaults(func=_cmd_export_openapi)

    p_y = sub.add_parser(
        "yesterday-check",
        help="昨日单据一键核对：源端 vs UDM，缺号清单（包 J）",
    )
    p_y.add_argument("--tenant", default="")
    p_y.add_argument("--biz-date", default="", help="YYYY-MM-DD；默认 Asia/Shanghai 昨天")
    p_y.add_argument("--mapping", default="")
    p_y.add_argument("--fixture", default="")
    p_y.add_argument("--no-seed", action="store_true")
    p_y.add_argument("--format", choices=("json", "markdown"), default="json")
    p_y.add_argument("--out", default="")
    p_y.set_defaults(func=_cmd_yesterday_check)

    p_ar = sub.add_parser("ar-daycut", help="应收日切快照 freeze/recall/dates（包 J）")
    p_ar.add_argument("action", choices=("freeze", "recall", "dates"))
    p_ar.add_argument("--tenant", default="")
    p_ar.add_argument("--as-of", default="", help="YYYY-MM-DD")
    p_ar.add_argument("--fixture", default="", help="账龄 fixture（默认 examples/ar_aging_fixture.json）")
    p_ar.add_argument("--force", action="store_true", help="覆盖同日已有快照")
    p_ar.add_argument("--format", choices=("json", "markdown"), default="json")
    p_ar.add_argument("--out", default="")
    p_ar.set_defaults(func=_cmd_ar_daycut)

    p_sh = sub.add_parser(
        "sync-health",
        help="同步水位健康分 0–100 + 红黄绿（包 J）",
    )
    p_sh.add_argument("--tenant", default="")
    p_sh.add_argument(
        "--lag-seconds",
        type=float,
        default=0.0,
        help="延迟秒数；传 -1 表示从未成功同步",
    )
    p_sh.add_argument("--gap-count", type=int, default=0)
    p_sh.add_argument("--dead-letters", type=int, default=0)
    p_sh.add_argument("--format", choices=("json", "markdown"), default="json")
    p_sh.add_argument("--out", default="")
    p_sh.set_defaults(func=_cmd_sync_health)

    p_rl = sub.add_parser(
        "export-request-logs",
        help="按 request_id 导出结构化请求日志（包 L）",
    )
    p_rl.add_argument("--request-id", default="", help="按 request_id 过滤")
    p_rl.add_argument("--tenant", default="", help="按 tenant_id 过滤")
    p_rl.add_argument("--path-prefix", default="", help="路径前缀过滤")
    p_rl.add_argument("--format", choices=("json", "csv", "ndjson"), default="json")
    p_rl.add_argument("--limit", type=int, default=1000)
    p_rl.add_argument("--out", default="")
    p_rl.add_argument(
        "--seed-demo",
        action="store_true",
        help="写入一条虚构日志再导出（离线演示）",
    )
    p_rl.set_defaults(func=_cmd_export_request_logs)

    p_ticket = sub.add_parser(
        "sync-failure-ticket",
        help="死信聚合 → 同步失败 Markdown 工单（包 L）",
    )
    p_ticket.add_argument("--tenant", default="")
    p_ticket.add_argument("--status", default="open")
    p_ticket.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_ticket.add_argument("--out", default="")
    p_ticket.add_argument(
        "--seed-demo",
        action="store_true",
        help="若死信为空则灌入演示包死信",
    )
    p_ticket.set_defaults(func=_cmd_sync_failure_ticket)

    p_diff = sub.add_parser(
        "schema-diff",
        help="字段口径 meta/schema 版本对比（包 L）",
    )
    p_diff.add_argument(
        "--left",
        default="",
        help="旧版 schema JSON（默认 examples/metric_schema_prev.json）",
    )
    p_diff.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_diff.add_argument("--out", default="")
    p_diff.add_argument(
        "--strict",
        action="store_true",
        help="有 diff 时退出码 1",
    )
    p_diff.set_defaults(func=_cmd_schema_diff)

    p_pb = sub.add_parser(
        "demo-playbook",
        help="一键客户演示剧本：演示租户 + 固定 5 步（包 L）",
    )
    p_pb.add_argument(
        "--out-pack",
        default="examples/demo_tenant_pack.json",
        help="演示包输出路径",
    )
    p_pb.add_argument("--clean", action="store_true", help="干净演示包（无故意质量问题）")
    p_pb.add_argument("--format", choices=("json", "text"), default="text")
    p_pb.add_argument("--out", default="", help="剧本结果输出；默认 stdout")
    p_pb.set_defaults(func=_cmd_demo_playbook)

    p_cal = sub.add_parser(
        "sync-calendar",
        help="同步窗口日历：17:30 计划/实际/跳过原因（包 M）",
    )
    p_cal.add_argument("--from", dest="from_date", required=True, help="YYYY-MM-DD")
    p_cal.add_argument("--to", dest="to_date", default="", help="YYYY-MM-DD；默认=from")
    p_cal.add_argument("--tenant", default="")
    p_cal.add_argument("--config", default="")
    p_cal.add_argument(
        "--seed-skip",
        default="",
        help="演示：写入一条跳过原因到进程内 sync_log",
    )
    p_cal.add_argument("--format", choices=("json", "markdown"), default="json")
    p_cal.add_argument("--out", default="")
    p_cal.set_defaults(func=_cmd_sync_calendar)

    p_fd = sub.add_parser(
        "field-diagnose",
        help="客户侧连通性诊断：DSN/HMAC/映射/水位一键体检（包 M）",
    )
    p_fd.add_argument("--tenant", default="")
    p_fd.add_argument("--config", default="")
    p_fd.add_argument("--mapping", default="")
    p_fd.add_argument("--probe", default="")
    p_fd.add_argument("--lag-seconds", type=float, default=None)
    p_fd.add_argument("--gap-count", type=int, default=None)
    p_fd.add_argument("--format", choices=("json", "markdown", "text"), default="text")
    p_fd.add_argument("--out", default="")
    p_fd.set_defaults(func=_cmd_field_diagnose)

    p_rc = sub.add_parser(
        "readonly-cache",
        help="断网/超时降级只读缓存 put/get/fetch/list/reset（包 M）",
    )
    p_rc.add_argument(
        "cache_action",
        choices=("put", "get", "fetch", "list", "reset"),
    )
    p_rc.add_argument("--tenant", default="")
    p_rc.add_argument("--resource", default="products")
    p_rc.add_argument(
        "--simulate",
        choices=("ok", "timeout", "offline"),
        default="ok",
        help="fetch 时模拟源端失败",
    )
    p_rc.add_argument(
        "--no-expired",
        action="store_true",
        help="拒绝返回已过期快照",
    )
    p_rc.set_defaults(func=_cmd_readonly_cache)

    p_ac = sub.add_parser(
        "amount-consistency",
        help="金额分位一致性校验（fen vs 展示元，包 N）",
    )
    p_ac.add_argument("--tenant", default="", help="租户标识（演示）")
    p_ac.add_argument("--format", choices=("json", "markdown"), default="json")
    p_ac.add_argument("--out", default="", help="输出路径；默认 stdout")
    p_ac.set_defaults(func=_cmd_amount_consistency)

    p_ui = sub.add_parser(
        "udm-integrity",
        help="重复单号/幽灵行扫描（UDM 内自洽，包 N）",
    )
    p_ui.add_argument("--tenant", default="", help="租户标识（演示）")
    p_ui.add_argument(
        "--no-cross-date",
        action="store_true",
        help="不把跨日同号标为 duplicate_doc_no",
    )
    p_ui.add_argument("--format", choices=("json", "markdown"), default="json")
    p_ui.add_argument("--out", default="", help="输出路径；默认 stdout")
    p_ui.set_defaults(func=_cmd_udm_integrity)

    p_md = sub.add_parser(
        "master-data-audit",
        help="主数据字段级变更审计（商品/往来，包 N）",
    )
    p_md.add_argument("--tenant", default="", help="租户标识（演示）")
    p_md.add_argument(
        "--entity",
        choices=("md_product", "md_partner"),
        default="md_product",
    )
    p_md.add_argument("--format", choices=("json", "markdown"), default="json")
    p_md.add_argument("--out", default="", help="输出路径；默认 stdout")
    p_md.set_defaults(func=_cmd_master_data_audit)

    p_env = sub.add_parser(
        "env-profile",
        help="多环境配置档案 dev/demo/prod（包 O；无密钥明文）",
    )
    env_sub = p_env.add_subparsers(dest="env_action", required=True)
    p_env_list = env_sub.add_parser("list", help="列出档案")
    p_env_list.set_defaults(func=_cmd_env_profile, env_action="list")
    p_env_show = env_sub.add_parser("show", help="查看档案（脱敏）")
    p_env_show.add_argument(
        "--env",
        "--profile",
        dest="env",
        default="dev",
        choices=("dev", "demo", "prod"),
        help="档案名；也可用 ZZ_ENV",
    )
    p_env_show.add_argument("--out", default="")
    p_env_show.set_defaults(func=_cmd_env_profile, env_action="show")

    p_rel = sub.add_parser(
        "release-check",
        help="发布检查清单：pytest + 迁移 + OpenAPI 漂移（包 O）",
    )
    p_rel.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_rel.add_argument("--out", default="")
    p_rel.add_argument(
        "--skip-pytest",
        action="store_true",
        help="只跑迁移/OpenAPI 门禁（单测或快速预检）",
    )
    p_rel.add_argument("--pytest-timeout", type=int, default=300)
    p_rel.set_defaults(func=_cmd_release_check)

    p_boss = sub.add_parser(
        "boss-health-daily",
        help="老板白话健康日报：水位/缺号/死信 → 一段中文（包 O）",
    )
    p_boss.add_argument("--tenant", default="")
    p_boss.add_argument("--lag-seconds", type=float, default=120.0)
    p_boss.add_argument("--gap-count", type=int, default=None)
    p_boss.add_argument("--dead-letters", type=int, default=0)
    p_boss.add_argument(
        "--missing",
        default="",
        help="缺号单据号，逗号分隔（可选）",
    )
    p_boss.add_argument("--format", choices=("text", "json"), default="text")
    p_boss.add_argument("--out", default="")
    p_boss.set_defaults(func=_cmd_boss_health_daily)

    p_lock = sub.add_parser(
        "sync-lock",
        help="同步窗口幂等锁 acquire/status/done/release/reset（包 P）",
    )
    p_lock.add_argument(
        "lock_action",
        choices=("acquire", "status", "done", "release", "reset"),
    )
    p_lock.add_argument("--tenant", default="")
    p_lock.add_argument("--window-id", default="", help="空则按当日 cron 槽生成")
    p_lock.add_argument("--force", action="store_true")
    p_lock.add_argument("--out", default="")
    p_lock.set_defaults(func=_cmd_sync_lock)

    p_resume = sub.add_parser(
        "sync-resume",
        help="多实体同步续跑：按 checkpoint 跳过已完成实体（包 P）",
    )
    p_resume.add_argument("--tenant", default="")
    p_resume.add_argument("--mapping", default="")
    p_resume.add_argument("--fixture", default="")
    p_resume.add_argument(
        "--entities",
        default="md_product,md_partner,doc_header",
        help="逗号分隔实体顺序",
    )
    p_resume.add_argument(
        "--fresh",
        action="store_true",
        help="忽略旧 checkpoint，新开 run",
    )
    p_resume.add_argument(
        "--fail-on",
        default="",
        help="演示：在指定实体注入失败",
    )
    p_resume.add_argument("--format", choices=("json",), default="json")
    p_resume.add_argument("--out", default="")
    p_resume.set_defaults(func=_cmd_sync_resume)

    p_sc = sub.add_parser(
        "sync-sample-compare",
        help="源端随机 N 单字段级对拍（包 P）",
    )
    p_sc.add_argument("--tenant", default="")
    p_sc.add_argument("--mapping", default="")
    p_sc.add_argument("--fixture", default="")
    p_sc.add_argument("--sample-size", type=int, default=5)
    p_sc.add_argument("--seed", type=int, default=42)
    p_sc.add_argument("--no-seed", action="store_true", help="不先灌 mock UDM")
    p_sc.add_argument("--format", choices=("json", "markdown"), default="json")
    p_sc.add_argument("--out", default="")
    p_sc.set_defaults(func=_cmd_sync_sample_compare)

    p_lp = sub.add_parser(
        "login-probe",
        help="租户只读模拟登录探针：鉴权链路冒烟（包 R）",
    )
    p_lp.add_argument("--path", default="/api/v1/meta", help="受保护只读路径")
    p_lp.add_argument("--format", choices=("json", "markdown", "text"), default="text")
    p_lp.add_argument("--out", default="")
    p_lp.set_defaults(func=_cmd_login_probe)

    p_cd = sub.add_parser(
        "config-drift",
        help="配置漂移检测：本地档案 vs 运行时（包 R）",
    )
    p_cd.add_argument(
        "--archive",
        default="",
        help="档案 YAML；默认 config/settings.example.yaml",
    )
    p_cd.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_cd.add_argument("--out", default="")
    p_cd.set_defaults(func=_cmd_config_drift)

    p_sil = sub.add_parser(
        "silence-window",
        help="告警静默窗口：维护期抑制 webhook（包 R）",
    )
    sil_sub = p_sil.add_subparsers(dest="silence_action", required=True)
    p_sil_list = sil_sub.add_parser("list", help="列出窗口")
    p_sil_list.add_argument("--tenant", default="")
    p_sil_list.add_argument("--include-inactive", action="store_true")
    p_sil_list.set_defaults(func=_cmd_silence_window, silence_action="list")
    p_sil_set = sil_sub.add_parser("set", help="设置静默窗口")
    p_sil_set.add_argument("--starts", required=True, help="UTC ISO8601")
    p_sil_set.add_argument("--ends", required=True, help="UTC ISO8601")
    p_sil_set.add_argument("--reason", default="maintenance")
    p_sil_set.add_argument("--tenant", default="")
    p_sil_set.add_argument("--window-id", default="")
    p_sil_set.set_defaults(func=_cmd_silence_window, silence_action="set")
    p_sil_clear = sil_sub.add_parser("clear", help="关闭窗口")
    p_sil_clear.add_argument("--window-id", default="")
    p_sil_clear.add_argument("--clear-all", action="store_true")
    p_sil_clear.set_defaults(func=_cmd_silence_window, silence_action="clear")
    p_sil_check = sil_sub.add_parser("check", help="当前是否静默")
    p_sil_check.add_argument("--tenant", default="")
    p_sil_check.add_argument("--at", default="", help="探测时刻 UTC ISO8601")
    p_sil_check.set_defaults(func=_cmd_silence_window, silence_action="check")
    p_sil_reset = sil_sub.add_parser("reset-demo", help="清空进程内窗口（演示）")
    p_sil_reset.set_defaults(func=_cmd_silence_window, silence_action="reset-demo")

    p_rb = sub.add_parser(
        "rollback-handbook",
        help="变更回滚手册：最近迁移/配置 diff → Markdown（包 R）",
    )
    p_rb.add_argument("--limit", type=int, default=5, help="最近迁移条数")
    p_rb.add_argument("--archive", default="", help="配置档案路径")
    p_rb.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_rb.add_argument("--out", default="")
    p_rb.set_defaults(func=_cmd_rollback_handbook)

    p_eba = sub.add_parser(
        "export-audit-by-actor",
        help="操作审计按人过滤导出（包 U）",
    )
    p_eba.add_argument("--actor", required=True, help="操作人（actor）")
    p_eba.add_argument("--tenant", default="")
    p_eba.add_argument("--format", choices=("json", "csv"), default="csv")
    p_eba.add_argument("--limit", type=int, default=1000)
    p_eba.add_argument("--seed-demo", action="store_true")
    p_eba.add_argument("--out", default="")
    p_eba.set_defaults(func=_cmd_export_audit_by_actor)

    p_te = sub.add_parser(
        "tenant-export",
        help="租户数据脱敏 CSV zip 导出包（包 U）",
    )
    p_te.add_argument("--out", default="examples/tenant_export_desensitized.zip")
    p_te.add_argument("--include-quality", action="store_true")
    p_te.set_defaults(func=_cmd_tenant_export)

    p_sla = sub.add_parser(
        "sla-board",
        help="SLA 达标看板：同步延迟 / API 可用性（包 U）",
    )
    p_sla.add_argument("--tenant", default="")
    p_sla.add_argument("--date", default="", help="报告日 YYYY-MM-DD")
    p_sla.add_argument("--sync-lag-seconds", type=float, default=0.0)
    p_sla.add_argument("--sync-lag-target", type=int, default=3600)
    p_sla.add_argument("--api-availability-target", type=float, default=0.995)
    p_sla.add_argument("--seed-demo", action="store_true")
    p_sla.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_sla.add_argument("--out", default="")
    p_sla.set_defaults(func=_cmd_sla_board)

    p_rr = sub.add_parser(
        "retention-report",
        help="合规保留策略执行报告（清理预览，包 U）",
    )
    p_rr.add_argument("--audit-days", type=int, default=180)
    p_rr.add_argument("--dead-letter-days", type=int, default=90)
    p_rr.add_argument(
        "--apply",
        action="store_true",
        help="真正删除（默认 dry-run 预览）",
    )
    p_rr.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_rr.add_argument("--out", default="")
    p_rr.set_defaults(func=_cmd_retention_report)

    p_sdb = sub.add_parser(
        "sync-daily-board",
        help="17:30 日同步水位看板：各实体 last_ok/lag/失败原因（包 X）",
    )
    p_sdb.add_argument("--tenant", default="t1")
    p_sdb.add_argument("--lag-threshold", type=int, default=3600)
    p_sdb.add_argument("--out", default="")
    p_sdb.set_defaults(func=_cmd_sync_daily_board)

    p_bdp = sub.add_parser(
        "biz-daily-pack",
        help="经营日报数据包：销售额/收款/库存告警（包 X）",
    )
    p_bdp.add_argument("--tenant", default="t1")
    p_bdp.add_argument("--date", default="", help="报告日 YYYY-MM-DD")
    p_bdp.add_argument("--seed-demo", action="store_true")
    p_bdp.add_argument("--out", default="")
    p_bdp.set_defaults(func=_cmd_biz_daily_pack)

    p_rds = sub.add_parser(
        "refresh-demo-seed",
        help="演示租户一键刷新种子（只写演示库，包 X）",
    )
    p_rds.add_argument("--out", default="examples/demo_tenant_pack.json")
    p_rds.add_argument("--env", default="demo", help="ZZ_ENV；prod 一律拒绝")
    p_rds.add_argument("--clean", action="store_true", help="不植入质量问题样例")
    p_rds.add_argument(
        "--skip-readonly",
        action="store_true",
        help="只写 JSON，不刷新进程内只读仓",
    )
    p_rds.set_defaults(func=_cmd_refresh_demo_seed)

    p_ssr = sub.add_parser(
        "staff-sales-rank",
        help="业务员销售排行：日/月 · 金额与单量（包 AA）",
    )
    p_ssr.add_argument("--period", choices=("day", "month"), default="day")
    p_ssr.add_argument("--as-of", default="", help="截止日 YYYY-MM-DD")
    p_ssr.add_argument("--limit", type=int, default=50)
    p_ssr.add_argument("--staff", default="", help="按 staff_code 过滤")
    p_ssr.add_argument("--out", default="")
    p_ssr.set_defaults(func=_cmd_staff_sales_rank)

    p_oh = sub.add_parser(
        "onboarding-health",
        help="租户接入健康检查：密钥/同步/webhook（包 AA）",
    )
    p_oh.add_argument("--tenant", default="t1")
    p_oh.add_argument("--out", default="")
    p_oh.set_defaults(func=_cmd_onboarding_health)

    p_ud = sub.add_parser(
        "usage-daily",
        help="API 用量日报：按租户调用量 + 配额预警（包 AA）",
    )
    p_ud.add_argument("--tenant", default="all", help="租户 id；all=进程内全部")
    p_ud.add_argument("--warn-bps", type=int, default=7000)
    p_ud.add_argument("--critical-bps", type=int, default=9000)
    p_ud.add_argument("--out", default="")
    p_ud.set_defaults(func=_cmd_usage_daily)

    p_mhc = sub.add_parser(
        "mobile-home-card",
        help="移动端经营首页一张卡：销/收/欠/库存告警（包 AA）",
    )
    p_mhc.add_argument("--as-of", default="", help="经营日 YYYY-MM-DD")
    p_mhc.add_argument("--alert-limit", type=int, default=5)
    p_mhc.add_argument("--out", default="")
    p_mhc.set_defaults(func=_cmd_mobile_home_card)

    from zzgate.services.seat_savings import (
        DEFAULT_FRONTLINE_SEATS,
        DEFAULT_ORIGINAL_SEATS,
        DEFAULT_SEAT_ANNUAL_FEN,
        DEFAULT_ZZ_ANNUAL_FEE_FEN,
    )

    p_ss = sub.add_parser(
        "seat-savings",
        help="ERP 席位降本估算：原 N 席 vs 一线录入 + 泽众（包 AB）",
    )
    p_ss.add_argument("--original-seats", type=int, default=DEFAULT_ORIGINAL_SEATS)
    p_ss.add_argument("--frontline-seats", type=int, default=DEFAULT_FRONTLINE_SEATS)
    p_ss.add_argument(
        "--seat-annual-price-fen",
        type=int,
        default=DEFAULT_SEAT_ANNUAL_FEN,
    )
    p_ss.add_argument(
        "--zz-annual-fee-fen",
        type=int,
        default=DEFAULT_ZZ_ANNUAL_FEE_FEN,
    )
    p_ss.add_argument("--out", default="")
    p_ss.set_defaults(func=_cmd_seat_savings)

    p_cc = sub.add_parser(
        "copy-coverage",
        help="全量复制同步覆盖率：单据类型 × 日期缺口（包 AB；--include-watermark 包 AE）",
    )
    p_cc.add_argument("--tenant", default="t1")
    p_cc.add_argument("--from", dest="window_from", default="2026-11-01")
    p_cc.add_argument("--to", dest="window_to", default="2026-11-07")
    p_cc.add_argument(
        "--include-watermark",
        action="store_true",
        help="挂载实体水位与失败可补跑（包 AE）",
    )
    p_cc.add_argument("--out", default="")
    p_cc.set_defaults(func=_cmd_copy_coverage)

    p_sw = sub.add_parser(
        "sync-watermark",
        help="实体复制水位 + 失败可补跑状态（包 AE · 找数据 #1）",
    )
    p_sw.add_argument("--tenant", default="t1")
    p_sw.add_argument("--lag-threshold", type=int, default=3600)
    p_sw.add_argument("--out", default="")
    p_sw.set_defaults(func=_cmd_sync_watermark)

    p_na = sub.add_parser(
        "native-attendance",
        help="泽众自有考勤录入/列表（包 AE · 找数据 #2；不写原 ERP）",
    )
    p_na.add_argument("--tenant", default="t1")
    p_na.add_argument("--list", action="store_true")
    p_na.add_argument("--staff-code", default="")
    p_na.add_argument("--staff-name", default="")
    p_na.add_argument("--biz-date", default="")
    p_na.add_argument("--status", default="present")
    p_na.add_argument("--hours", type=float, default=8.0)
    p_na.add_argument("--note", default="")
    p_na.add_argument("--out", default="")
    p_na.set_defaults(func=_cmd_native_attendance)

    p_np = sub.add_parser(
        "native-payroll",
        help="泽众自有薪资录入/列表（包 AE · 找数据 #2；不写原 ERP）",
    )
    p_np.add_argument("--tenant", default="t1")
    p_np.add_argument("--list", action="store_true")
    p_np.add_argument("--staff-code", default="")
    p_np.add_argument("--staff-name", default="")
    p_np.add_argument("--period", default="")
    p_np.add_argument("--amount-fen", type=int, default=None)
    p_np.add_argument("--note", default="")
    p_np.add_argument("--out", default="")
    p_np.set_defaults(func=_cmd_native_payroll)

    p_uv = sub.add_parser(
        "unified-view",
        help="双源汇合统一口径：ERP 副本 + 自有录入（包 AE · 找数据 #3）",
    )
    p_uv.add_argument("--tenant", default="t1")
    p_uv.add_argument("--source", default="", help="erp_copy | zezong_native")
    p_uv.add_argument("--kind", default="")
    p_uv.add_argument("--biz-date", default="")
    p_uv.add_argument("--limit", type=int, default=200)
    p_uv.add_argument("--out", default="")
    p_uv.set_defaults(func=_cmd_unified_view)

    p_iss = sub.add_parser(
        "issues",
        help="问题点挖掘清单：紧急度降序（包 AF · 找方向 #5）",
    )
    p_iss.add_argument("--tenant", default="t1")
    p_iss.add_argument("--limit", type=int, default=50)
    p_iss.add_argument("--out", default="")
    p_iss.set_defaults(func=_cmd_issues)

    p_top = sub.add_parser(
        "top-issue",
        help="最严重项老板提醒（包 AF · 找方向 #6）",
    )
    p_top.add_argument("--tenant", default="t1")
    p_top.add_argument("--out", default="")
    p_top.set_defaults(func=_cmd_top_issue)

    p_ich = sub.add_parser(
        "issue-choice",
        help="自动处理 / 优先第几项（包 AF · 找方向 #7；不写原 ERP）",
    )
    p_ich.add_argument("--tenant", default="t1")
    p_ich.add_argument(
        "--mode",
        required=True,
        choices=("auto", "priority_n"),
        help="auto | priority_n",
    )
    p_ich.add_argument(
        "--priority",
        type=int,
        default=None,
        help="priority_n 时必填：优先第几项（1-based）",
    )
    p_ich.add_argument("--out", default="")
    p_ich.set_defaults(func=_cmd_issue_choice)

    p_rp = sub.add_parser(
        "remediation-plan",
        help="泽众侧改造计划生成（包 AG · 消灭问题 #9；不写原 ERP）",
    )
    p_rp.add_argument("--tenant", default="t1")
    p_rp.add_argument("--issue-id", default="", help="选定问题点 ID")
    p_rp.add_argument("--choice-id", default="", help="issue-choice 的 choice_id")
    p_rp.add_argument(
        "--priority",
        type=int,
        default=None,
        help="按紧急度第 n 项（1-based）",
    )
    p_rp.add_argument(
        "--no-execute",
        action="store_true",
        help="只生成计划，不落泽众任务",
    )
    p_rp.add_argument("--out", default="")
    p_rp.set_defaults(func=_cmd_remediation_plan)

    p_rg = sub.add_parser(
        "remediation-guard",
        help="改造只写泽众、禁写原 ERP 自检（包 AG · 消灭问题 #10）",
    )
    p_rg.add_argument("--tenant", default="t1")
    p_rg.add_argument("--out", default="")
    p_rg.set_defaults(func=_cmd_remediation_guard)

    p_rs = sub.add_parser(
        "remediation-status",
        help="执行进度与闭环回写（包 AI · 精髓 #11）",
    )
    p_rs.add_argument("--tenant", default="t1")
    p_rs.add_argument("--plan-id", required=True, help="改造计划 ID")
    p_rs.add_argument(
        "--set-status",
        default="",
        help="可选：迁移到 in_progress|pending_confirm|resolved|cancelled",
    )
    p_rs.add_argument("--note", default="", help="状态变更备注")
    p_rs.add_argument("--out", default="")
    p_rs.set_defaults(func=_cmd_remediation_status)

    p_ag = sub.add_parser(
        "auto-gate",
        help="自动处理人审闸门（包 AI · 精髓 #12）",
    )
    p_ag.add_argument("--tenant", default="t1")
    p_ag.add_argument("--issue-id", default="")
    p_ag.add_argument("--choice-id", default="")
    p_ag.add_argument("--priority", type=int, default=None)
    p_ag.add_argument("--urgency", type=float, default=None)
    p_ag.add_argument("--category", default="")
    p_ag.add_argument(
        "--mode",
        default="auto",
        choices=("auto", "priority_n", "manual"),
    )
    p_ag.add_argument("--out", default="")
    p_ag.set_defaults(func=_cmd_auto_gate)

    p_l1l2 = sub.add_parser(
        "l1l2-delivery",
        help="L1+L2 开工交付面：七项对齐 + 鉴权/限流/旁路只读（包 AJ）",
    )
    p_l1l2.add_argument(
        "--demo",
        action="store_true",
        help="附带进程内演示自检步骤",
    )
    p_l1l2.add_argument("--format", choices=("json", "markdown"), default="json")
    p_l1l2.add_argument("--out", default="")
    p_l1l2.set_defaults(func=_cmd_l1l2_delivery)

    p_shd = sub.add_parser(
        "sync-health-daily",
        help="同步健康日报 + 一键补跑入口（包 AH · 精髓 #4）",
    )
    p_shd.add_argument("--tenant", default="t1")
    p_shd.add_argument(
        "--lag-seconds",
        type=float,
        default=-1.0,
        help="显式延迟秒数；-1 表示从水位推导",
    )
    p_shd.add_argument(
        "--gap-count",
        type=int,
        default=-1,
        help="缺号/失败类数；-1 表示从水位推导",
    )
    p_shd.add_argument("--dead-letters", type=int, default=0)
    p_shd.add_argument("--out", default="")
    p_shd.set_defaults(func=_cmd_sync_health_daily)

    p_iev = sub.add_parser(
        "issue-evidence",
        help="问题证据链可对拍（包 AH · 精髓 #8）",
    )
    p_iev.add_argument("--tenant", default="t1")
    p_iev.add_argument("--issue-id", required=True, help="问题点 ID")
    p_iev.add_argument("--out", default="")
    p_iev.set_defaults(func=_cmd_issue_evidence)

    p_sr = sub.add_parser(
        "sample-reconcile",
        help="复制库与源端抽样对拍：金额/单号（包 AB）",
    )
    p_sr.add_argument("--tenant", default="t1")
    p_sr.add_argument("--sample-size", type=int, default=5)
    p_sr.add_argument("--seed", type=int, default=42)
    p_sr.add_argument("--format", choices=("json", "markdown"), default="json")
    p_sr.add_argument("--out", default="")
    p_sr.set_defaults(func=_cmd_sample_reconcile)

    p_fwo = sub.add_parser(
        "factory-work-orders",
        help="工厂工序卡只读清单：现场工序状态（包 AD）",
    )
    p_fwo.add_argument(
        "--status",
        default="",
        choices=("", "planned", "in_progress", "done", "hold"),
    )
    p_fwo.add_argument("--workshop", default="")
    p_fwo.add_argument("--sku", default="", help="product_sku")
    p_fwo.add_argument("--limit", type=int, default=100)
    p_fwo.add_argument("--out", default="")
    p_fwo.set_defaults(func=_cmd_factory_work_orders)

    p_fkg = sub.add_parser(
        "factory-kitting-gaps",
        help="齐套缺口只读视图：物料齐套（包 AD）",
    )
    p_fkg.add_argument("--wo", default="", help="工单号")
    p_fkg.add_argument("--sku", default="", help="成品 SKU")
    p_fkg.add_argument("--short-only", action="store_true")
    p_fkg.add_argument("--limit", type=int, default=100)
    p_fkg.add_argument("--out", default="")
    p_fkg.set_defaults(func=_cmd_factory_kitting_gaps)

    from zzgate.services.boss_daily import (
        DEFAULT_ERP_ENTRY_SEATS_AFTER as _AD_FRONTLINE,
        DEFAULT_ERP_SEATS_BEFORE as _AD_ORIGINAL,
        DEFAULT_SEAT_PRICE_FEN_PER_YEAR as _AD_SEAT_PRICE,
    )
    from zzgate.services.seat_savings import DEFAULT_ZZ_ANNUAL_FEE_FEN as _AD_ZZ_FEE

    p_bd = sub.add_parser(
        "boss-daily",
        help="老板一页经营日报：销/收/欠/库存告警 + 席位降本摘要（包 AD）",
    )
    p_bd.add_argument("--as-of", default="", help="经营日 YYYY-MM-DD")
    p_bd.add_argument("--alert-limit", type=int, default=5)
    p_bd.add_argument("--erp-seats-before", type=int, default=_AD_ORIGINAL)
    p_bd.add_argument("--erp-entry-seats", type=int, default=_AD_FRONTLINE)
    p_bd.add_argument("--seat-price-fen", type=int, default=_AD_SEAT_PRICE)
    p_bd.add_argument("--zz-annual-fee-fen", type=int, default=_AD_ZZ_FEE)
    p_bd.add_argument("--out", default="")
    p_bd.set_defaults(func=_cmd_boss_daily)

    p_st = sub.add_parser(
        "supervise-templates",
        help="监管端权限模板：老板/运营/仓管只读套装（包 AD）",
    )
    p_st.add_argument(
        "--template",
        default="",
        choices=("", "boss", "ops", "warehouse"),
    )
    p_st.add_argument("--out", default="")
    p_st.set_defaults(func=_cmd_supervise_templates)


    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
