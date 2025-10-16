from datetime import datetime, timezone
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from . import config
from .models import IdentifyRequest, IdentifyResult
from .providers import get_provider
from .storage import load_results, resolve_paths, save_results, store_file

router = APIRouter()


def get_provider_name(provider: Optional[str]) -> str:
    """クエリやリクエストで指定されたプロバイダ名を正規化"""
    if provider:
        normalized = config.PROVIDER_ALIASES.get(provider.lower())
        if not normalized or normalized not in config.VALID_PROVIDER_KEYS:
            raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")
        return normalized
    return config.DEFAULT_PROVIDER


@router.get("/api/config")
async def get_config() -> dict:
    return {
        "defaultProvider": config.DEFAULT_PROVIDER,
        "providers": sorted(config.VALID_PROVIDER_KEYS),
    }


@router.post("/api/upload")
async def upload_image(file: UploadFile = File(...)) -> dict:
    image_path = store_file(file)
    return {"imagePath": image_path}


@router.post("/api/identify")
async def identify(req: IdentifyRequest) -> IdentifyResult:
    provider_name = get_provider_name(req.provider)
    provider_instance = get_provider(provider_name)
    req.provider = provider_name

    if not req.organs:
        req.organs = ["auto"]

    resolved_paths = resolve_paths(req.imagePaths)
    provider_result = await run_in_threadpool(provider_instance.identify, resolved_paths, req)
    candidates = provider_result.get("candidates", []) if isinstance(provider_result, dict) else []
    raw_response = provider_result.get("raw") if isinstance(provider_result, dict) else None

    result = IdentifyResult(
        resultId=f"res_{uuid4().hex}",
        candidates=candidates,
        createdAt=datetime.now(timezone.utc).isoformat(),
        imagePaths=req.imagePaths,
        provider=provider_name,
        rawResponse=raw_response,
    )
    history = load_results()
    history.insert(0, result)
    history = history[:20]
    save_results(history)
    return result


@router.post("/api/identify-all")
async def identify_all(req: IdentifyRequest) -> dict:
    resolved_paths = resolve_paths(req.imagePaths)
    history = load_results()
    aggregated: List[IdentifyResult] = []

    for provider in sorted(k for k in config.VALID_PROVIDER_KEYS if k != "mock"):
        provider_req = IdentifyRequest(**req.dict())
        provider_req.provider = provider
        if not provider_req.organs:
            provider_req.organs = ["auto"]
        provider_instance = get_provider(provider)
        provider_result = await run_in_threadpool(
            provider_instance.identify, resolved_paths, provider_req
        )
        candidates = provider_result.get("candidates", []) if isinstance(provider_result, dict) else []
        raw_response = provider_result.get("raw") if isinstance(provider_result, dict) else None
        result = IdentifyResult(
            resultId=f"res_{uuid4().hex}",
            candidates=candidates,
            createdAt=datetime.now(timezone.utc).isoformat(),
            imagePaths=req.imagePaths,
            provider=provider,
            rawResponse=raw_response,
        )
        history.insert(0, result)
        aggregated.append(result)

    history = history[:20]
    save_results(history)
    return {"results": aggregated}


@router.get("/api/history")
async def list_history(provider: Optional[str] = Query(None)) -> List[IdentifyResult]:
    provider_filter = get_provider_name(provider) if provider else None
    history = load_results()
    if provider_filter:
        history = [record for record in history if record.provider == provider_filter]
    return history


@router.get("/api/result/{result_id}")
async def get_result(result_id: str) -> IdentifyResult:
    for result in load_results():
        if result.resultId == result_id:
            return result
    raise HTTPException(status_code=404, detail="Result not found")


@router.get("/files/{image_path:path}")
async def get_file(image_path: str) -> FileResponse:
    safe_path = resolve_paths([image_path])[0]
    return FileResponse(safe_path)
