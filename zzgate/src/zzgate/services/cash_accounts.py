"""资金账户余额只读（必做包 Y）：现金 / 银行分账户。

口径：
- ``account_type``：``cash``（现金）/ ``bank``（银行及第三方资金户）
- ``balance_fen``：账户结存（分）；旁路只读，不写原 ERP
- 演示数据 ``examples/cash_accounts_fixture.json``；合计可对拍财务快照 ``cash_fen``
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Literal

AccountType = Literal["cash", "bank"]
VALID_ACCOUNT_TYPES = frozenset({"cash", "bank"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FIXTURE = _ROOT / "examples" / "cash_accounts_fixture.json"


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def load_cash_accounts_fixture(path: Path | str | None = None) -> dict[str, Any]:
    fixture = Path(path) if path else _DEFAULT_FIXTURE
    return json.loads(fixture.read_text(encoding="utf-8"))


def _row_from_account(raw: dict[str, Any], *, as_of: date) -> dict[str, Any]:
    atype = str(raw.get("account_type") or "").strip().lower()
    return {
        "account_code": str(raw.get("account_code") or ""),
        "account_id": raw.get("account_id"),
        "name": raw.get("name"),
        "account_type": atype,
        "balance_fen": int(raw.get("balance_fen") or 0),
        "currency": str(raw.get("currency") or "CNY"),
        "is_active": bool(raw.get("is_active", True)),
        "bank_name": raw.get("bank_name"),
        "account_no_masked": raw.get("account_no_masked"),
        "as_of_date": as_of.isoformat(),
    }


def filter_cash_accounts(
    rows: Iterable[dict[str, Any]],
    *,
    account_type: str | None = None,
    account_code: str | None = None,
    active_only: bool = True,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if account_type is not None and account_type not in VALID_ACCOUNT_TYPES:
        raise ValueError(
            f"invalid account_type={account_type!r}; "
            f"expected one of {sorted(VALID_ACCOUNT_TYPES)}"
        )
    out: list[dict[str, Any]] = []
    for row in rows:
        atype = str(row.get("account_type") or "")
        if account_type and atype != account_type:
            continue
        if account_code and str(row.get("account_code") or "") != account_code:
            continue
        if active_only and not bool(row.get("is_active", True)):
            continue
        out.append(dict(row))
    out.sort(
        key=lambda r: (
            0 if str(r.get("account_type")) == "cash" else 1,
            str(r.get("account_code") or ""),
        )
    )
    return out[: max(1, min(int(limit), 500))]


def summarize_cash_accounts(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    cash_fen = 0
    bank_fen = 0
    cash_count = 0
    bank_count = 0
    for row in rows:
        bal = int(row.get("balance_fen") or 0)
        atype = str(row.get("account_type") or "")
        if atype == "cash":
            cash_fen += bal
            cash_count += 1
        elif atype == "bank":
            bank_fen += bal
            bank_count += 1
    return {
        "account_count": cash_count + bank_count,
        "cash_count": cash_count,
        "bank_count": bank_count,
        "cash_fen": cash_fen,
        "bank_fen": bank_fen,
        "total_fen": cash_fen + bank_fen,
    }


def build_cash_accounts(
    accounts: Iterable[dict[str, Any]],
    *,
    as_of: date,
    account_type: str | None = None,
    account_code: str | None = None,
    active_only: bool = True,
    limit: int = 100,
) -> dict[str, Any]:
    rows = [_row_from_account(a, as_of=as_of) for a in accounts]
    # drop empty codes
    rows = [r for r in rows if r.get("account_code")]
    filtered = filter_cash_accounts(
        rows,
        account_type=account_type,
        account_code=account_code,
        active_only=active_only,
        limit=limit,
    )
    # summary over filtered set (same filters, no limit) for totals
    for_summary = filter_cash_accounts(
        rows,
        account_type=account_type,
        account_code=account_code,
        active_only=active_only,
        limit=500,
    )
    return {
        "as_of_date": as_of.isoformat(),
        "items": filtered,
        "count": len(filtered),
        "summary": summarize_cash_accounts(for_summary),
        "filters": {
            "account_type": account_type,
            "account_code": account_code,
            "active_only": active_only,
        },
    }


def build_cash_accounts_from_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    account_type: str | None = None,
    account_code: str | None = None,
    active_only: bool = True,
    limit: int = 100,
) -> dict[str, Any]:
    data = load_cash_accounts_fixture(path)
    effective = as_of or _as_date(data.get("as_of")) or date.today()
    return build_cash_accounts(
        data.get("accounts") or [],
        as_of=effective,
        account_type=account_type,
        account_code=account_code,
        active_only=active_only,
        limit=limit,
    )
