from typing import Dict, Optional

from fastapi import HTTPException

from .. import config
from .base import PlantIdentifyProvider
from .google_provider import GoogleVisionIdentifyProvider
from .mock_provider import MockPlantIdentifyProvider
from .plantid_provider import PlantIdIdentifyProvider
from .plantnet_provider import PlantNetIdentifyProvider

PROVIDER_CACHE: Dict[str, PlantIdentifyProvider] = {}


def get_provider(name: Optional[str]) -> PlantIdentifyProvider:
    if not name:
        name = config.DEFAULT_PROVIDER
    normalized = config.PROVIDER_ALIASES.get(name.lower())
    if not normalized or normalized not in config.VALID_PROVIDER_KEYS:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {name}")

    if normalized in PROVIDER_CACHE:
        return PROVIDER_CACHE[normalized]

    if normalized == "mock":
        instance = MockPlantIdentifyProvider()
    elif normalized == "plantnet":
        if not config.PLANTNET_API_KEY or config.PLANTNET_API_KEY.lower() == "changeme":
            raise HTTPException(status_code=500, detail="PLANTNET_API_KEY is not configured")
        instance = PlantNetIdentifyProvider(config.PLANTNET_API_KEY)
    elif normalized == "google":
        if not config.GOOGLE_VISION_API_KEY or config.GOOGLE_VISION_API_KEY.lower() == "changeme":
            raise HTTPException(status_code=500, detail="GOOGLE_VISION_API_KEY is not configured")
        instance = GoogleVisionIdentifyProvider(config.GOOGLE_VISION_API_KEY)
    elif normalized == "plantid":
        if not config.PLANT_ID_API_KEY or config.PLANT_ID_API_KEY.lower() == "changeme":
            raise HTTPException(status_code=500, detail="PLANT_ID_API_KEY is not configured")
        instance = PlantIdIdentifyProvider(config.PLANT_ID_API_KEY)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {name}")

    PROVIDER_CACHE[normalized] = instance
    return instance
