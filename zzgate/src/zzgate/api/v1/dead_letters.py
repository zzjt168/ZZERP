"""死信处理台 API：列表 / 重放 / 标记 resolved。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response

router = APIRouter(prefix="/ops/dead-letters", tags=["ops-dead-letters"])


@router.get("")
def list_dead_letters(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    status: str | None = Query(default="open"),
    entity: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict:
    rt = get_ops_runtime()
    rows = rt.dead_letters.list(
        tenant_id=tenant_id,
        status=status,
        entity=entity,
        limit=limit,
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": [r.as_dict() for r in rows],
            "count": len(rows),
            "filters": {
                "tenant_id": tenant_id,
                "status": status,
                "entity": entity,
            },
        },
    )


@router.post("/{dlq_id}/replay")
def replay_dead_letter(dlq_id: str, request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    try:
        rec = rt.dead_letters.replay(dlq_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="dead letter not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    rt.audit.append(
        event_type="admin.change",
        tenant_id=rec.tenant_id,
        actor="ops",
        request_id=get_request_id(request),
        resource=f"dead_letter:{dlq_id}",
        detail={"action": "dead_letter.replay", "retry_count": rec.retry_count},
    )
    return ok_response(
        request_id=get_request_id(request),
        data={"item": rec.as_dict(), "action": "replay"},
    )


@router.post("/{dlq_id}/resolve")
def resolve_dead_letter(dlq_id: str, request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    try:
        rec = rt.dead_letters.mark_resolved(dlq_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="dead letter not found") from None

    rt.audit.append(
        event_type="admin.change",
        tenant_id=rec.tenant_id,
        actor="ops",
        request_id=get_request_id(request),
        resource=f"dead_letter:{dlq_id}",
        detail={"action": "dead_letter.resolve"},
    )
    return ok_response(
        request_id=get_request_id(request),
        data={"item": rec.as_dict(), "action": "resolve"},
    )
