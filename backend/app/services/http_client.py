from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore


class ResilientHttpClient:
    """HTTP GET/POST client with in-memory TTL cache and safe failure handling."""

    def __init__(self, timeout_seconds: float = 8.0, cache_ttl_seconds: int = 600) -> None:
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[str, tuple[float, Any]] = {}

    def get_json(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> Optional[dict[str, Any]]:
        query_str = urllib.parse.urlencode(params or {}, doseq=True)
        full_url = f"{url}?{query_str}" if query_str else url

        now = time.time()
        cached = self._cache.get(full_url)
        if cached and (now - cached[0]) < self.cache_ttl_seconds:
            return cached[1]

        req_headers = {
            "User-Agent": "FarmerIntelAI/1.0 (https://github.com/farmer-intel-ai; agricultural-assistant)",
            "Accept": "application/json",
        }
        if headers:
            req_headers.update(headers)

        eff_timeout = timeout or self.timeout_seconds
        try:
            if requests is not None:
                resp = requests.get(full_url, headers=req_headers, timeout=eff_timeout)
                if resp.status_code >= 400:
                    return None
                data = resp.json()
            else:
                req = urllib.request.Request(full_url, headers=req_headers)
                with urllib.request.urlopen(req, timeout=eff_timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))

            if isinstance(data, list):
                wrapped: dict[str, Any] = {"items": data}
            elif isinstance(data, dict):
                wrapped = data
            else:
                return None

            self._cache[full_url] = (now, wrapped)
            return wrapped
        except Exception:
            return None
