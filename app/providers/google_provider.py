import os
import base64
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List

import requests
from fastapi import HTTPException

from ..models import IdentifyRequest
from ..utils.common_names import enrich_common_names, get_wikipedia_url
from ..utils.http_logging import log_curl
from .base import PlantIdentifyProvider


class GoogleVisionIdentifyProvider(PlantIdentifyProvider):
    """Google Cloud Vision の Web/Label 検出を利用"""
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.endpoint = os.getenv("GOOGLE_VISION_API_BASE", "https://vision.googleapis.com/v1/images:annotate")

    def identify(self, paths: List[Path], request: IdentifyRequest) -> Dict[str, Any]:
        if not paths:
            return {"candidates": [], "raw": {}}

        primary = paths[0]
        with primary.open("rb") as fp:
            content_b64 = base64.b64encode(fp.read()).decode("utf-8")

        body = {
            "requests": [
                {
                    "image": {"content": content_b64},
                    "features": [
                        {"type": "WEB_DETECTION", "maxResults": 5},
                        {"type": "LABEL_DETECTION", "maxResults": 5},
                    ],
                }
            ]
        }

        params = {"key": self.api_key}
        log_body = {"requests": []}
        for request_payload in body.get("requests", []):
            entry = deepcopy(request_payload)
            content = entry.get("image", {}).get("content") if isinstance(entry.get("image"), dict) else None
            if content:
                entry.setdefault("image", {})["content"] = f"<base64:{len(content)} chars>"
            log_body["requests"].append(entry)

        log_curl(
            "google",
            "POST",
            self.endpoint,
            params=params,
            headers={"Content-Type": "application/json"},
            json_body=log_body,
        )

        try:
            response = requests.post(
                self.endpoint,
                params=params,
                json=body,
                timeout=30,
            )
        except requests.RequestException as exc:
            raise HTTPException(status_code=502, detail=f"Failed to call Google Vision API: {exc}") from exc

        if response.status_code >= 400:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Google Vision API returned error: {response.text}",
            )

        payload = response.json()
        responses = payload.get("responses")
        if not responses:
            raise HTTPException(status_code=502, detail="Unexpected response from Google Vision API")

        vision_result = responses[0]
        candidates: List[dict] = []

        web_detection = vision_result.get("webDetection") or {}

        # bestGuessLabels はユーザー視点で最も関連性の高いワード
        best_guess_labels = web_detection.get("bestGuessLabels") or []
        for label in best_guess_labels[:1]:
            description = label.get("label")
            if not description:
                continue
            common = enrich_common_names(description, [description])
            candidates.append(
                {
                    "scientificName": description,
                    "commonNames": common,
                    "score": 1.0,
                    "family": None,
                    "genus": None,
                    "referenceImages": [],
                    "wikiUrl": get_wikipedia_url(description, common),
                }
            )

        web_entities = web_detection.get("webEntities") or []
        for entity in web_entities:
            description = entity.get("description")
            if not description:
                continue
            score = round(float(entity.get("score", 0)), 4)
            common = enrich_common_names(description, [description])
            candidates.append(
                {
                    "scientificName": description,
                    "commonNames": common,
                    "score": score,
                    "family": None,
                    "genus": None,
                    "referenceImages": [],
                    "wikiUrl": get_wikipedia_url(description, common),
                }
            )

        if not candidates:
            label_annotations = vision_result.get("labelAnnotations") or []
            for label in label_annotations:
                description = label.get("description")
                if not description:
                    continue
                common = enrich_common_names(description, [description])
                candidates.append(
                    {
                        "scientificName": description,
                        "commonNames": common,
                        "score": round(float(label.get("score", 0)), 4),
                        "family": None,
                        "genus": None,
                        "referenceImages": [],
                        "wikiUrl": get_wikipedia_url(description, common),
                    }
                )

        # 重複ラベルをスコアの高い順に集約
        unique: Dict[str, Dict[str, Any]] = {}
        for cand in candidates:
            key = cand["scientificName"].lower()
            if key not in unique or cand.get("score", 0) > unique[key].get("score", 0):
                unique[key] = cand

        # スコア順に整列
        ordered = sorted(unique.values(), key=lambda c: c.get("score", 0), reverse=True)

        return {"candidates": ordered[:5], "raw": payload}
