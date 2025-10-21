import json
import logging
import shlex
from typing import Dict, List, Optional
from urllib.parse import urlencode


logger = logging.getLogger("plant-ai-web")

SENSITIVE_HEADER_KEYS = {"api-key", "authorization", "api_key", "apikey", "x-api-key"}
SENSITIVE_PARAM_KEYS = {"api-key", "key", "api_key", "apikey"}


def _sanitize_headers(headers: Optional[Dict[str, str]]) -> Dict[str, str]:
    sanitized: Dict[str, str] = {}
    if not headers:
        return sanitized
    for key, value in headers.items():
        if key.lower() in SENSITIVE_HEADER_KEYS:
            sanitized[key] = "***"
        else:
            sanitized[key] = value
    return sanitized


def _sanitize_params(params: Optional[Dict[str, str]]) -> Dict[str, str]:
    sanitized: Dict[str, str] = {}
    if not params:
        return sanitized
    for key, value in params.items():
        if key.lower() in SENSITIVE_PARAM_KEYS:
            sanitized[key] = "***"
        else:
            sanitized[key] = value
    return sanitized


def log_curl(
    provider: str,
    method: str,
    url: str,
    *,
    params: Optional[Dict[str, str]] = None,
    headers: Optional[Dict[str, str]] = None,
    json_body: Optional[dict] = None,
    form_fields: Optional[List[tuple]] = None,
    files: Optional[List[tuple]] = None,
) -> None:
    """外部 API 呼び出し内容を curl 形式でログ出力（機微情報はマスク）"""
    sanitized_headers = _sanitize_headers(headers)
    sanitized_params = _sanitize_params(params)

    full_url = url
    if sanitized_params:
        full_url = f"{url}?{urlencode(sanitized_params, doseq=True)}"

    curl_parts = ["curl", "-X", method.upper(), shlex.quote(full_url)]

    for key, value in sanitized_headers.items():
        curl_parts.extend(["-H", shlex.quote(f"{key}: {value}")])

    if form_fields:
        for name, value in form_fields:
            curl_parts.extend(["-F", shlex.quote(f"{name}={value}")])

    if files:
        for name, path in files:
            curl_parts.extend(["-F", shlex.quote(f"{name}=@{path}")])

    if json_body is not None:
        body_str = json.dumps(json_body, ensure_ascii=False)
        curl_parts.extend(["--data", shlex.quote(body_str)])

    logger.info("[%s] %s", provider, " ".join(curl_parts))


def summarize_data_uris(images: List[str]) -> List[str]:
    """Base64 データ URI の長さだけを残してマスクする"""
    summarized = []
    for image in images:
        summarized.append(f"<data-uri:{len(image)} chars>")
    return summarized
