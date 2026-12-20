"""SearXNG HTTP client and result normalization."""
from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlparse

import requests

SAFESEARCH_LEVELS = {"off": 0, "moderate": 1, "strict": 2}
CACHE_KEY_VERSION = "mysearch-cache-v2"
# SearXNG forwards these relative date ranges to engines that support them.
DATE_RANGE_LABELS = {
    "day": "Past 24 hours",
    "month": "Past month",
    "year": "Past year",
}
CATEGORY_MAP = {
    "web": "general",
    "images": "images",
    "videos": "videos",
    "audio": "music",
}


class SearchProviderError(RuntimeError):
    """Raised when SearXNG cannot return a usable response."""


def _http_url(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    value = value.strip()
    try:
        parsed = urlparse(value)
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return value


def normalize_result(item: dict[str, Any]) -> dict[str, str]:
    title = str(item.get("title") or "Untitled result")[:300]
    url = _http_url(item.get("url"))
    content = str(item.get("content") or item.get("description") or "")[:1200]
    image = _http_url(item.get("img_src") or item.get("thumbnail_src") or item.get("thumbnail"))
    engine = str(item.get("engine") or "")[:80]
    published = str(item.get("publishedDate") or "")[:80]
    return {
        "title": title,
        "url": url,
        "content": content,
        "image": image,
        "engine": engine,
        "published": published,
    }


class SearxngClient:
    def __init__(self, base_url: str, timeout: float = 18.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = max(2.0, min(float(timeout), 60.0))
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "KasaneSearch/1.0 (self-hosted metasearch frontend)"})

    @staticmethod
    def cache_key(
        query: str,
        category: str,
        safesearch: str,
        page: int,
        date_range: str = "",
    ) -> str:
        # Date range is part of the key so an unfiltered image search can never
        # accidentally reuse a filtered result set (or vice versa).
        # Bump this value when backend behavior or provider configuration changes.
        # This prevents old cached empty responses from hiding newly enabled engines.
        raw = "\0".join((CACHE_KEY_VERSION, query, category, safesearch, str(page), date_range))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def search(
        self,
        query: str,
        category: str,
        safesearch: str = "moderate",
        page: int = 1,
        limit: int = 20,
        date_range: str = "",
    ) -> dict[str, Any]:
        if category not in CATEGORY_MAP:
            raise SearchProviderError("Unknown search category.")
        safe_value = SAFESEARCH_LEVELS.get(safesearch, 1)
        params = {
            "q": query,
            "categories": CATEGORY_MAP[category],
            "safesearch": safe_value,
            "pageno": max(1, min(int(page), 100)),
            "format": "json",
        }
        # Only image searches accept this UI filter. SearXNG passes the
        # relative time range to engines that implement date filtering.
        if category == "images" and date_range in DATE_RANGE_LABELS:
            params["time_range"] = date_range
        try:
            response = self.session.get(
                f"{self.base_url}/search", params=params, timeout=self.timeout
            )
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout as exc:
            raise SearchProviderError("The search provider timed out. Try again in a moment.") from exc
        except requests.RequestException as exc:
            raise SearchProviderError(
                "Could not contact the local SearXNG service. Check that it is running."
            ) from exc
        except ValueError as exc:
            raise SearchProviderError(
                "SearXNG did not return JSON. Enable the JSON output format in its settings."
            ) from exc

        if not isinstance(payload, dict):
            raise SearchProviderError("SearXNG returned an unexpected response.")
        raw_results = payload.get("results", [])
        if not isinstance(raw_results, list):
            raw_results = []
        results = [normalize_result(item) for item in raw_results if isinstance(item, dict)]
        results = [item for item in results if item["url"]]
        # SearXNG can return HTTP 200 with no results when upstream engines
        # are blocked, rate-limited, or challenged with a CAPTCHA. Preserve
        # those diagnostics so the frontend can explain an otherwise silent
        # empty result page.
        engine_failures = []
        raw_failures = payload.get("unresponsive_engines", [])
        if isinstance(raw_failures, list):
            for failure in raw_failures[:12]:
                name = ""
                reason = ""
                if isinstance(failure, (list, tuple)):
                    if failure:
                        name = str(failure[0] or "")[:100]
                    if len(failure) > 1:
                        reason = str(failure[1] or "")[:240]
                elif isinstance(failure, dict):
                    name = str(failure.get("name") or failure.get("engine") or "")[:100]
                    reason = str(failure.get("error") or failure.get("reason") or "")[:240]
                elif isinstance(failure, str):
                    name = failure[:100]
                if name:
                    engine_failures.append({"name": name, "reason": reason})

        return {
            "results": results[: max(1, min(int(limit), 50))],
            "number_of_results": payload.get("number_of_results", 0),
            "query": str(payload.get("query") or query),
            "suggestions": payload.get("suggestions", [])[:8]
            if isinstance(payload.get("suggestions", []), list)
            else [],
            "engine_failures": engine_failures,
        }
