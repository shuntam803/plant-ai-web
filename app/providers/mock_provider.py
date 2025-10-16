import random
from pathlib import Path
from typing import Any, Dict, List

from ..models import IdentifyRequest
from .base import PlantIdentifyProvider


class MockPlantIdentifyProvider(PlantIdentifyProvider):
    """API 呼び出しを行わず擬似結果を返すデモ用プロバイダ"""
    def identify(self, paths: List[Path], request: IdentifyRequest) -> Dict[str, Any]:
        sample_species = [
            {
                "scientificName": "Hydrangea macrophylla",
                "commonNames": ["アジサイ"],
                "family": "Hydrangeaceae",
                "genus": "Hydrangea",
            },
            {
                "scientificName": "Prunus serrulata",
                "commonNames": ["サクラ"],
                "family": "Rosaceae",
                "genus": "Prunus",
            },
            {
                "scientificName": "Camellia japonica",
                "commonNames": ["ツバキ"],
                "family": "Theaceae",
                "genus": "Camellia",
            },
            {
                "scientificName": "Acer palmatum",
                "commonNames": ["モミジ"],
                "family": "Sapindaceae",
                "genus": "Acer",
            },
            {
                "scientificName": "Pinus densiflora",
                "commonNames": ["アカマツ"],
                "family": "Pinaceae",
                "genus": "Pinus",
            },
        ]
        candidates: List[Dict[str, Any]] = []
        for path in paths:
            seed = int(path.stat().st_size) + len(path.name)
            random.seed(seed)
            ranked = random.sample(sample_species, k=min(3, len(sample_species)))
            for index, entry in enumerate(ranked):
                candidates.append(
                    {
                        **entry,
                        "score": round(0.9 - index * 0.1 + random.random() * 0.05, 2),
                        "referenceImages": [],
                    }
                )
        candidates.sort(key=lambda item: item["score"], reverse=True)
        return {
            "candidates": candidates[:5],
            "raw": {
                "provider": "mock",
                "count": len(candidates[:5]),
            },
        }
