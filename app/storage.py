import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import HTTPException, UploadFile
from uuid import uuid4

from . import config
from .models import IdentifyResult


def store_file(upload: UploadFile) -> str:
    """アップロードされたファイルを日付別ディレクトリに保存し、相対パスを返す"""
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in config.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    today = datetime.now(timezone.utc)
    target_dir = config.UPLOAD_ROOT / today.strftime("%Y/%m/%d")
    target_dir.mkdir(parents=True, exist_ok=True)

    file_id = f"{uuid4().hex}{suffix}"
    disk_path = target_dir / file_id

    with disk_path.open("wb") as dst:
        content = upload.file.read()
        if len(content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        dst.write(content)

    return str(disk_path.relative_to(config.UPLOAD_ROOT))


def load_results() -> List[IdentifyResult]:
    """JSON から履歴を読み込み、Pydantic モデルへ変換"""
    if not config.RESULTS_FILE.exists():
        config.RESULTS_FILE.write_text("[]", encoding="utf-8")
    raw = json.loads(config.RESULTS_FILE.read_text(encoding="utf-8"))
    results: List[IdentifyResult] = []
    for record in raw:
        provider_value = record.get("provider")
        if provider_value:
            provider_value = config.PROVIDER_ALIASES.get(str(provider_value).lower(), provider_value).lower()
            if provider_value not in config.VALID_PROVIDER_KEYS:
                provider_value = config.DEFAULT_PROVIDER
        else:
            provider_value = config.DEFAULT_PROVIDER
        record["provider"] = provider_value
        try:
            results.append(IdentifyResult(**record))
        except Exception:
            continue
    return results


def save_results(results: List[IdentifyResult]) -> None:
    """識別結果の履歴を JSON として保存"""
    payload = [result.dict() for result in results]
    config.RESULTS_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_paths(paths: List[str]) -> List[Path]:
    """相対パスの配列をローカルファイルパスへ展開し存在確認"""
    resolved = []
    for rel_path in paths:
        disk_path = (config.UPLOAD_ROOT / rel_path).resolve()
        if not disk_path.exists() or not disk_path.is_file():
            raise HTTPException(status_code=404, detail=f"Image not found: {rel_path}")
        if config.UPLOAD_ROOT not in disk_path.parents and disk_path != config.UPLOAD_ROOT:
            raise HTTPException(status_code=400, detail="Invalid image path")
        resolved.append(disk_path)
    return resolved
