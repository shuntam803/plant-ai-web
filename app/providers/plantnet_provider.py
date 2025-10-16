import os
import mimetypes
from pathlib import Path
from typing import Any, Dict, List

import requests
from fastapi import HTTPException

from .. import config
from ..models import IdentifyRequest
from ..utils.common_names import enrich_common_names, get_wikipedia_url
from ..utils.http_logging import log_curl
from .base import PlantIdentifyProvider


class PlantNetIdentifyProvider(PlantIdentifyProvider):
    """Pl@ntNet API を呼び出してトップ候補を抽出"""
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = os.getenv("PLANTNET_API_BASE", "https://my-api.plantnet.org/v2/identify")

    def identify(self, paths: List[Path], request: IdentifyRequest) -> Dict[str, Any]:
        requested_region = (request.region or config.DEFAULT_REGION or "all").lower()
        organs = [organ or "leaf" for organ in (request.organs or [])]
        if not organs:
            organs = ["auto"] * len(paths or [None])
        if len(organs) < len(paths):
            organs.extend([organs[-1]] * (len(paths) - len(organs)))
        elif len(organs) > len(paths):
            organs = organs[: len(paths)]

        def post_request(project: str) -> requests.Response:
            """プロジェクトを指定して API を呼び出す（フォールバック用途）"""
            url = f"{self.base_url.rstrip('/')}/{project}"
            params = {"api-key": self.api_key}
            if request.locale:
                params["lang"] = request.locale
            multipart_data = [("organs", organ) for organ in organs]
            log_curl(
                "plantnet",
                "POST",
                url,
                params=params,
                form_fields=list(multipart_data),
                files=[("images", str(path)) for path in paths],
            )
            files = []
            for path in paths:
                mime_type, _ = mimetypes.guess_type(path.name)
                mime_type = mime_type or "image/jpeg"
                with path.open("rb") as fp:
                    files.append(("images", (path.name, fp.read(), mime_type)))
            response = requests.post(
                url,
                params=params,
                data=multipart_data,
                files=files,
                timeout=30,
            )
            return response

        try:
            response = post_request(requested_region)
            if response.status_code in (400, 404) and requested_region != "all":
                body = response.text
                if "Unknown project" in body or response.status_code == 404:
                    response = post_request("all")
        except requests.RequestException as exc:
            raise HTTPException(status_code=502, detail=f"Failed to call Pl@ntNet API: {exc}") from exc

        if response.status_code >= 400:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Pl@ntNet API returned error: {response.text}",
            )

        payload = response.json()
        results = payload.get("results")
        if not isinstance(results, list):
            raise HTTPException(status_code=502, detail="Unexpected response from Pl@ntNet API")

        candidates: List[dict] = []
        for item in results:
            species = item.get("species") or {}
            genus = species.get("genus") or {}
            family = species.get("family") or {}
            scientific_name = (
                species.get("scientificNameWithoutAuthor")
                or species.get("scientificName")
                or ""
            )
            common = enrich_common_names(scientific_name, species.get("commonNames") or [])
            wiki_url = get_wikipedia_url(scientific_name, common)
            candidates.append(
                {
                    "scientificName": scientific_name,
                    "commonNames": common,
                    "score": round(float(item.get("score", 0)), 4),
                    "family": family.get("scientificName") if isinstance(family, dict) else family,
                    "genus": genus.get("scientificName") if isinstance(genus, dict) else genus,
                    "referenceImages": [
                        image.get("url")
                        for image in item.get("images", [])
                        if isinstance(image, dict) and image.get("url")
                    ],
                    "wikiUrl": wiki_url,
                }
            )

        return {"candidates": candidates[:5], "raw": payload}
