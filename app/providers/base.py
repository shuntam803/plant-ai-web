from pathlib import Path
from typing import Any, Dict, List, Protocol

from ..models import IdentifyRequest


class PlantIdentifyProvider(Protocol):
    def identify(self, paths: List[Path], request: IdentifyRequest) -> Dict[str, Any]:
        ...
