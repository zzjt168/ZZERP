"""解析微信群「文字工作汇报」粘贴文本。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


# 沈晨工作汇报2026.7.23 / 沈晨 工作汇报 2026-07-23
HEADER_RE = re.compile(
    r"^\s*(?P<name>[\u4e00-\u9fff·A-Za-z]{2,8}?)"
    r"\s*"
    r"(?P<title>工作汇报|日报|今日汇报|今日工作)"
    r"[\s:：\-—]*"
    r"(?P<date>\d{4}[./年\-]\d{1,2}[./月\-]\d{1,2}日?)?"
    r"\s*$"
)

# looser: 工作汇报2026.7.23 on its own line after a name line
DATE_ONLY_RE = re.compile(r"^\s*(?:工作汇报|日报)?[\s:：]*?(?P<date>\d{4}[./年\-]\d{1,2}[./月\-]\d{1,2}日?)\s*$")
NAME_ONLY_RE = re.compile(r"^\s*(?P<name>[\u4e00-\u9fff·]{2,8})\s*$")

ITEM_RE = re.compile(
    r"^\s*(?P<num>\d{1,2})\s*[、.．。:：\)）]\s*(?P<body>.+?)\s*$"
)

SKIP_LINE_RE = re.compile(
    r"^(撤回了一条消息|.*?拍了拍|.*?邀请.*?加入|.*?退出了群聊|"
    r"\d{1,2}:\d{2}|昨天|星期[一二三四五六日天]|"
    r"\[.*?\]$)"
)


@dataclass
class PersonReport:
    person_name: str
    report_date: str  # YYYY-MM-DD
    items: list[str] = field(default_factory=list)
    raw: str = ""

    def work_content(self) -> str:
        return "；".join(self.items) if self.items else self.raw.strip()


def _parse_date(s: str | None, fallback: date | None = None) -> str:
    if not s:
        d = fallback or date.today()
        return d.isoformat()
    s = s.replace("年", ".").replace("月", ".").replace("日", "")
    s = s.replace("-", ".").replace("/", ".")
    parts = [p for p in s.split(".") if p]
    if len(parts) >= 3:
        y, m, day = int(parts[0]), int(parts[1]), int(parts[2])
        return date(y, m, day).isoformat()
    return (fallback or date.today()).isoformat()


def parse_group_reports(text: str, *, default_date: date | None = None) -> list[PersonReport]:
    """把群聊粘贴文本拆成多人汇报。"""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    reports: list[PersonReport] = []
    current: PersonReport | None = None
    pending_name: str | None = None
    raw_buf: list[str] = []

    def close() -> None:
        nonlocal current, raw_buf
        if current is None:
            return
        current.raw = "\n".join(raw_buf).strip()
        if current.items or current.raw:
            # dedupe by name+date keep last
            reports[:] = [r for r in reports if not (r.person_name == current.person_name and r.report_date == current.report_date)]
            reports.append(current)
        current = None
        raw_buf = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if SKIP_LINE_RE.match(stripped):
            continue

        m = HEADER_RE.match(stripped)
        if m:
            close()
            current = PersonReport(
                person_name=m.group("name"),
                report_date=_parse_date(m.group("date"), default_date),
            )
            raw_buf = [stripped]
            pending_name = None
            continue

        dm = DATE_ONLY_RE.match(stripped)
        if dm and pending_name:
            close()
            current = PersonReport(
                person_name=pending_name,
                report_date=_parse_date(dm.group("date"), default_date),
            )
            raw_buf = [pending_name, stripped]
            pending_name = None
            continue

        nm = NAME_ONLY_RE.match(stripped)
        if nm and current is None:
            pending_name = nm.group("name")
            continue

        # also: Name：body as single line start of report without 工作汇报
        if "：" in stripped or ":" in stripped:
            sep = "：" if "：" in stripped else ":"
            left, right = stripped.split(sep, 1)
            if re.fullmatch(r"[\u4e00-\u9fff·]{2,8}", left.strip()) and (
                "工作汇报" in right or "今日" in right or ITEM_RE.match(right.strip())
            ):
                close()
                # maybe date in right
                dm2 = re.search(r"(\d{4}[./年\-]\d{1,2}[./月\-]\d{1,2}日?)", right)
                current = PersonReport(
                    person_name=left.strip(),
                    report_date=_parse_date(dm2.group(1) if dm2 else None, default_date),
                )
                raw_buf = [stripped]
                im = ITEM_RE.match(right.strip())
                if im:
                    current.items.append(im.group("body").strip())
                elif right.strip() and "工作汇报" not in right:
                    current.items.append(right.strip())
                pending_name = None
                continue

        im = ITEM_RE.match(stripped)
        if im and current is not None:
            current.items.append(im.group("body").strip())
            raw_buf.append(stripped)
            continue

        if current is not None:
            # continuation of previous item or free text
            if current.items and not ITEM_RE.match(stripped):
                current.items[-1] = f"{current.items[-1]} {stripped}".strip()
            else:
                current.items.append(stripped)
            raw_buf.append(stripped)
            continue

        # orphan numbered item without header — ignore or buffer
        pending_name = None

    close()
    return reports


def reports_to_analyzer_rows(reports: list[PersonReport]) -> list[dict[str, Any]]:
    rows = []
    for r in reports:
        rows.append(
            {
                "person_name": r.person_name,
                "work_content": r.work_content(),
                "hours": min(8.0, max(1.0, len(r.items) * 0.8)) if r.items else 4.0,
                "output_count": float(len(r.items)),
                "quality_hint": 0.75,
                "raw_excerpt": r.raw[:500],
                "report_date": r.report_date,
            }
        )
    return rows
