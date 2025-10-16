from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field, validator

from . import config


class IdentifyRequest(BaseModel):
    """フロントから送信される識別要求のペイロード"""
    imagePaths: List[str] = Field(..., min_items=1)
    organs: List[str] = Field(default_factory=list)
    region: Optional[str] = None
    locale: Optional[str] = None
    provider: Optional[str] = Field(default=None)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    asyncMode: Optional[bool] = Field(default=None)

    @validator("imagePaths", each_item=True)
    def validate_relative_path(cls, value: str) -> str:
        candidate = Path(value)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError("imagePaths must be relative paths within the upload directory")
        return value

    @validator("provider")
    def validate_provider(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        normalized = config.PROVIDER_ALIASES.get(value.lower())
        if not normalized or normalized not in config.VALID_PROVIDER_KEYS:
            raise ValueError("Unsupported provider")
        return normalized


class IdentifyResult(BaseModel):
    """識別結果をフロントへ返す際および履歴保存に利用"""
    resultId: str
    candidates: List[dict]
    createdAt: str
    imagePaths: List[str] = Field(default_factory=list)
    provider: str = Field(default=config.DEFAULT_PROVIDER)
    rawResponse: Optional[dict] = None
