"""Small OpenAlex client: disk cache, retry with backoff, polite rate limit, credit-budget tracking.

Every response is cached under data/raw/<sha1 of the request>.json.gz, so a request is never paid
for twice and the whole pipeline can be replayed offline.

Environment variables (both optional):
    OPENALEX_API_KEY   free key from https://openalex.org/settings/api (10x larger daily budget)
    OPENALEX_MAILTO    contact e-mail, sent as the `mailto` parameter
Neither is ever written to the cache or to logs.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

log = logging.getLogger("openalex")

BASE_URL = "https://api.openalex.org"


class CacheMiss(RuntimeError):
    """Raised in offline mode when a request is not in the cache."""


class BudgetExhausted(RuntimeError):
    """Raised when the daily credit budget is (nearly) used up. The caller should stop cleanly."""


class OpenAlexClient:
    def __init__(
        self,
        cache_dir: Path,
        offline: bool = False,
        reserve_credits: int = 10,
        min_interval: float = 0.15,  # ~6.6 requests/s at most, below the 10/s limit
        max_retries: int = 4,
        timeout: float = 60.0,
    ):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.reserve_credits = reserve_credits
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.timeout = timeout
        self.api_key = os.environ.get("OPENALEX_API_KEY") or None
        self.mailto = os.environ.get("OPENALEX_MAILTO") or None
        self._last_call = 0.0
        self._session = None
        self.remaining_credits: Optional[int] = None
        self.stats = {"cache_hits": 0, "network_calls": 0, "credits_used": 0, "retries": 0, "errors": 0}

    # ------------------------------------------------------------------ cache
    @staticmethod
    def canonical(path: str, params: Dict[str, Any]) -> str:
        items = sorted((k, str(v)) for k, v in params.items())
        return path + "?" + "&".join(f"{k}={v}" for k, v in items)

    def _cache_file(self, canonical: str) -> Path:
        return self.cache_dir / (hashlib.sha1(canonical.encode()).hexdigest() + ".json.gz")

    def is_cached(self, path: str, params: Dict[str, Any]) -> bool:
        return self._cache_file(self.canonical(path, params)).exists()

    # ------------------------------------------------------------------ http
    def get(self, path: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """GET a JSON document; served from the cache when possible."""
        canonical = self.canonical(path, params)
        f = self._cache_file(canonical)
        if f.exists():
            self.stats["cache_hits"] += 1
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                return json.load(fh)["response"]
        if self.offline:
            raise CacheMiss(canonical)
        if self.remaining_credits is not None and self.remaining_credits <= self.reserve_credits:
            raise BudgetExhausted(
                f"{self.remaining_credits} credits left (reserve {self.reserve_credits}); stopping cleanly"
            )
        data = self._fetch(path, params, canonical)
        tmp = f.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(
                {"request": canonical, "fetched_at": datetime.now(timezone.utc).isoformat(), "response": data},
                fh,
            )
        tmp.replace(f)
        return data

    def _fetch(self, path: str, params: Dict[str, Any], canonical: str) -> Dict[str, Any]:
        import requests

        if self._session is None:
            self._session = requests.Session()
            self._session.headers["User-Agent"] = "team-size-disruption-repro/1.0 (python-requests)"
        q = dict(params)
        if self.api_key:
            q["api_key"] = self.api_key
        if self.mailto:
            q["mailto"] = self.mailto
        last_err = None
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()
            try:
                r = self._session.get(BASE_URL + path, params=q, timeout=self.timeout)
            except requests.RequestException as e:  # network error / timeout
                last_err = f"{type(e).__name__}"
                self._backoff(attempt, canonical, last_err)
                continue
            self._read_budget(r)
            if r.status_code == 200:
                self.stats["network_calls"] += 1
                return r.json()
            if r.status_code == 429:
                if self.remaining_credits is not None and self.remaining_credits <= 0:
                    raise BudgetExhausted("HTTP 429 and 0 credits left; daily budget used up")
                retry_after = r.headers.get("Retry-After")
                if retry_after and retry_after.isdigit() and int(retry_after) > 120:
                    raise BudgetExhausted(f"HTTP 429 with Retry-After={retry_after}s; daily budget used up")
                last_err = "HTTP 429"
                self._backoff(attempt, canonical, last_err, float(retry_after) if retry_after and retry_after.isdigit() else None)
                continue
            if r.status_code >= 500:
                last_err = f"HTTP {r.status_code}"
                self._backoff(attempt, canonical, last_err)
                continue
            # other 4xx: a bug in the query, retrying will not help
            self.stats["errors"] += 1
            raise RuntimeError(f"OpenAlex HTTP {r.status_code} for {canonical[:300]}: {r.text[:300]}")
        self.stats["errors"] += 1
        raise RuntimeError(f"OpenAlex request failed after {self.max_retries + 1} attempts ({last_err}): {canonical[:300]}")

    def _backoff(self, attempt: int, canonical: str, err: str, retry_after: Optional[float] = None) -> None:
        if attempt >= self.max_retries:
            return
        delay = retry_after if retry_after is not None else min(2.0 * (2 ** attempt), 30.0)
        self.stats["retries"] += 1
        log.warning("retry %d/%d in %.1fs after %s: %s", attempt + 1, self.max_retries, delay, err, canonical[:120])
        time.sleep(delay)

    def _read_budget(self, r) -> None:
        rem = r.headers.get("x-ratelimit-remaining")
        used = r.headers.get("x-ratelimit-credits-used")
        if rem is not None:
            try:
                self.remaining_credits = int(float(rem))
            except ValueError:
                pass
        if used is not None and r.status_code == 200:
            try:
                self.stats["credits_used"] += int(float(used))
            except ValueError:
                pass

    # ------------------------------------------------------------------ helpers
    def count(self, filter_str: str) -> int:
        """Number of works matching a filter (1 credit, exact server-side count)."""
        data = self.get("/works", {"filter": filter_str, "select": "id", "per-page": 1})
        return int(data["meta"]["count"])

    def paged(self, filter_str: str, select: str, per_page: int = 200):
        """Return (works, meta_count) for a filter, using page-number paging (1 credit per page).

        Cursor paging needs an API key, page-number paging does not (limit: 10,000 results per query).
        The caller must compare the number of distinct ids with ``meta_count`` to detect an unstable
        sort order between pages.
        """
        works, page, total = [], 1, None
        while True:
            data = self.get("/works", {"filter": filter_str, "select": select, "per-page": per_page, "page": page})
            if total is None:
                total = int(data["meta"]["count"])
                if total > 10000:
                    raise RuntimeError(f"{total} results exceed the 10,000 limit of page-number paging")
            results = data.get("results", [])
            works.extend(results)
            if not results or page * per_page >= total:
                break
            page += 1
        return works, total


def short_id(openalex_id: str) -> str:
    """'https://openalex.org/W123' -> 'W123'."""
    return openalex_id.rsplit("/", 1)[-1]
