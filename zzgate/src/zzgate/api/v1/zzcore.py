"""ZZCore API proxy router."""
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
import httpx

router = APIRouter(tags=["zzcore"])

# ZZCore upstream URL
ZZCORE_UPSTREAM = "http://127.0.0.1:8766"


@router.get("/zzcore/v1/health")
async def proxy_health():
    """Proxy /api/v1/zzcore/v1/health to ZZCore."""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{ZZCORE_UPSTREAM}/api/zzcore/v1/health")
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers),
            )
        except httpx.RequestError as e:
            return JSONResponse(
                status_code=502,
                content={"ok": False, "error": f"Failed to connect to ZZCore: {str(e)}"},
            )


@router.get("/zzcore/v1/resource")
async def proxy_resource():
    """Proxy /api/v1/zzcore/v1/resource to ZZCore."""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{ZZCORE_UPSTREAM}/api/zzcore/v1/resource")
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers),
            )
        except httpx.RequestError as e:
            return JSONResponse(
                status_code=502,
                content={"ok": False, "error": f"Failed to connect to ZZCore: {str(e)}"},
            )


@router.get("/zzcore/v1/model")
async def proxy_model():
    """Proxy /api/v1/zzcore/v1/model to ZZCore."""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{ZZCORE_UPSTREAM}/api/zzcore/v1/model")
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers),
            )
        except httpx.RequestError as e:
            return JSONResponse(
                status_code=502,
                content={"ok": False, "error": f"Failed to connect to ZZCore: {str(e)}"},
            )


@router.get("/zzcore/v1/{path:path}")
async def proxy_any(path: str):
    """Proxy any other ZZCore endpoint."""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{ZZCORE_UPSTREAM}/api/zzcore/v1/{path}")
            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=dict(response.headers),
            )
        except httpx.RequestError as e:
            return JSONResponse(
                status_code=502,
                content={"ok": False, "error": f"Failed to connect to ZZCore: {str(e)}"},
            )
