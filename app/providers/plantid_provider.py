import base64
import mimetypes
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from fastapi import HTTPException

from ..models import IdentifyRequest
from ..utils.common_names import enrich_common_names, get_wikipedia_url
from ..utils.http_logging import log_curl, summarize_data_uris
from .base import PlantIdentifyProvider


class PlantIdIdentifyProvider(PlantIdentifyProvider):
    """Plant.id v3 API を呼び出し、似た植物候補を返す"""
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.endpoint = os.getenv("PLANT_ID_API_BASE", "https://plant.id/api/v3/identification")

    def identify(self, paths: List[Path], request: IdentifyRequest) -> Dict[str, Any]:
        if not paths:
            return {"candidates": [], "raw": {}}

        encoded_images = []
        for path in paths:
            with path.open("rb") as fp:
                raw = base64.b64encode(fp.read()).decode("utf-8")
            mime_type, _ = mimetypes.guess_type(path.name)
            mime_type = mime_type or "image/jpeg"
            encoded_images.append(f"data:{mime_type};base64,{raw}")

        body = {
            "images": encoded_images,
            "similar_images": True,
        }

        if request.latitude is not None:
            body["latitude"] = request.latitude
        if request.longitude is not None:
            body["longitude"] = request.longitude

        params: Dict[str, str] = {}
        language = (request.locale or "").lower()
        if language:
            params["language"] = language
        async_flag = request.asyncMode if request.asyncMode is not None else False
        params["async"] = str(async_flag).lower()

        headers = {
            "Content-Type": "application/json",
            "Api-Key": self.api_key,
        }

        log_body = dict(body)
        log_body["images"] = summarize_data_uris(encoded_images)
        log_curl(
            "plantid",
            "POST",
            self.endpoint,
            params=params,
            headers=headers,
            json_body=log_body,
        )

        try:
            response = requests.post(
                self.endpoint,
                params=params,
                json=body,
                headers=headers,
                timeout=30,
            )
        except requests.RequestException as exc:
            raise HTTPException(status_code=502, detail=f"Failed to call Plant.id API: {exc}") from exc

        if response.status_code >= 400:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Plant.id API returned error: {response.text}",
            )

        payload = response.json()
        payload = self._maybe_poll(payload, headers)

        result = payload.get("result") or {}
        classification = result.get("classification") if isinstance(result, dict) else {}
        suggestions = classification.get("suggestions") if isinstance(classification, dict) else []

        candidates: List[dict] = []
        for suggestion in suggestions:
            details = suggestion.get("details") or {}
            taxonomy = details.get("taxonomy") or {}
            images = details.get("images") or []
            scientific_name = suggestion.get("name") or ""
            common = enrich_common_names(scientific_name, details.get("common_names") or [])
            wiki_url = get_wikipedia_url(scientific_name, common)
            candidates.append(
                {
                    "scientificName": scientific_name,
                    "commonNames": common,
                    "score": round(float(suggestion.get("probability", 0)), 4),
                    "family": taxonomy.get("family"),
                    "genus": taxonomy.get("genus"),
                    "referenceImages": [
                        image.get("url")
                        for image in images
                        if isinstance(image, dict) and image.get("url")
                    ],
                    "wikiUrl": wiki_url,
                }
            )

        return {"candidates": candidates[:5], "raw": payload}

    def _maybe_poll(self, payload: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        """Plant.id は非同期結果を返すことがあるため、必要に応じて取得し直す"""
        status = (payload.get("status") or "").upper()
        access_token = payload.get("access_token")
        if status == "COMPLETED" or not access_token:
            return payload

        for attempt in range(5):
            time.sleep(1.5 if attempt else 0.5)
            poll_url = f"{self.endpoint.rstrip('/')}/{access_token}"
            log_curl(
                "plantid",
                "GET",
                poll_url,
                headers=headers,
            )
            try:
                poll_response = requests.get(poll_url, headers=headers, timeout=20)
            except requests.RequestException:
                continue
            if poll_response.status_code >= 400:
                continue
            new_payload: Dict[str, Any] = poll_response.json()
            new_status = (new_payload.get("status") or "").upper()
            if new_status == "COMPLETED":
                return new_payload
            payload = new_payload
        return payload
