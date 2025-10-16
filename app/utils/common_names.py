from functools import lru_cache
from typing import List, Optional
from urllib.parse import quote

import requests

from .. import config


def enrich_common_names(scientific_name: str, common_names: List[str]) -> List[str]:
    """既存の common_names に不足分を辞書から補完"""
    enriched = list(common_names or [])
    override = config.SCIENTIFIC_NAME_JA_MAP.get(scientific_name)
    if override and override not in enriched:
        enriched.append(override)
    return enriched


def get_wikipedia_url(scientific_name: str, common_names: List[str]) -> Optional[str]:
    """学名または和名に対応する Wikipedia 日本語ページの URL を返す"""
    title = config.SCIENTIFIC_NAME_WIKI_MAP.get(scientific_name)
    if not title:
        # common_names に日本語が含まれていればその最初のものをタイトル候補とする
        for name in common_names:
            if any("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff" for ch in name):
                title = name
                break
    if not title:
        title = _lookup_wikipedia_title(scientific_name, tuple(common_names))
    if not title:
        return None
    slug = quote(title.replace(" ", "_"))
    return f"https://ja.wikipedia.org/wiki/{slug}"


def _contains_japanese(text: str) -> bool:
    return any(("ぁ" <= ch <= "ん") or ("ァ" <= ch <= "ヶ") or ("一" <= ch <= "龠") for ch in text)


@lru_cache(maxsize=512)
def _lookup_wikipedia_title(scientific_name: str, common_names_key: tuple) -> Optional[str]:
    common_names = list(common_names_key)
    # 辞書にあれば優先
    title = config.SCIENTIFIC_NAME_WIKI_MAP.get(scientific_name)
    if title:
        return title

    # 既存の common_names に日本語があれば使用
    for name in common_names:
        if _contains_japanese(name):
            return name

    session = requests.Session()

    # 日本語版 Wikipedia で学名検索
    params = {
        "action": "query",
        "list": "search",
        "srsearch": scientific_name,
        "format": "json",
        "utf8": 1,
    }
    try:
        res = session.get("https://ja.wikipedia.org/w/api.php", params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
    except requests.RequestException:
        data = {}

    for item in data.get("query", {}).get("search", []):
        title = item.get("title")
        snippet = item.get("snippet", "")
        if title and (_contains_japanese(title) or _contains_japanese(snippet)):
            return title

    # 英語版から日本語リンクを探す
    en_params = {
        "action": "query",
        "format": "json",
        "titles": scientific_name,
        "prop": "langlinks",
        "lllimit": 500,
    }
    try:
        res = session.get("https://en.wikipedia.org/w/api.php", params=en_params, timeout=10)
        res.raise_for_status()
        data = res.json()
    except requests.RequestException:
        data = {}

    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        for link in page.get("langlinks", []) or []:
            if link.get("lang") == "ja" and _contains_japanese(link.get("*", "")):
                return link.get("*")

    return None
