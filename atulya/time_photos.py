"""Optional Unsplash / Pexels resolver for real Morning, Afternoon, Evening & Night photos.

When ``UNSPLASH_ACCESS_KEY`` or ``PEXELS_API_KEY`` is configured in ``.env``,
this module fetches genuine landscape photographs tagged for sunrise/morning,
sunset/golden hour, and night for a destination or state. Results are cached
in-memory per process so repeat page views cost zero API calls.

If neither key is configured — or if a small location has no genuine evening or
night photographs — ``for_location()`` returns ``None`` and the hero stays in
its honest, untinted ``01 / 06`` gallery scrubber mode.
"""
from __future__ import annotations

import threading
from typing import Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter


class TimeOfDayPhotoResolver:
    UNSPLASH_URL = "https://api.unsplash.com/search/photos"
    PEXELS_URL = "https://api.pexels.com/v1/search"

    SLOTS = (
        ("morning", "Morning", "7:30 AM", "{name} India sunrise morning"),
        ("evening", "Golden hour", "6:15 PM", "{name} India sunset evening"),
        ("night", "Night", "8:45 PM", "{name} India night"),
    )

    def __init__(
        self,
        *,
        unsplash_key: str = "",
        pexels_key: str = "",
        session: Optional[requests.Session] = None,
    ):
        self.unsplash_key = (unsplash_key or "").strip()
        self.pexels_key = (pexels_key or "").strip()
        self._custom_session = session
        self._local = threading.local()
        self._lock = threading.Lock()
        self._cache: Dict[str, Optional[List[dict]]] = {}
        self._gallery_cache: Dict[str, List[str]] = {}

    @property
    def enabled(self) -> bool:
        return bool(self.unsplash_key or self.pexels_key)

    @property
    def provider(self) -> str:
        if self.unsplash_key:
            return "unsplash"
        if self.pexels_key:
            return "pexels"
        return ""

    @property
    def session(self) -> requests.Session:
        if self._custom_session is not None:
            return self._custom_session
        sess = getattr(self._local, "session", None)
        if sess is None:
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
            sess.mount("https://", adapter)
            self._local.session = sess
        return sess

    def for_location(
        self,
        name: str,
        *,
        day_image: str = "",
        state: str = "",
    ) -> Optional[List[dict]]:
        """Return ordered real time-of-day slides, or ``None`` if unavailable."""
        clean_name = " ".join(str(name or "").split())
        if not self.enabled or not clean_name:
            return None

        cache_key = f"{self.provider}:{clean_name.lower()}:{day_image}"
        with self._lock:
            if cache_key in self._cache:
                cached = self._cache[cache_key]
                return [dict(item) for item in cached] if cached else None

        used_ids: set[str] = set()
        found: Dict[str, dict] = {}
        for key, phase, clock, template in self.SLOTS:
            query = template.format(name=clean_name)
            hit = self._search_one(query, used_ids)
            if not hit and state and state.lower() != clean_name.lower():
                hit = self._search_one(template.format(name=f"{clean_name} {state}"), used_ids)
            if hit:
                used_ids.add(hit["id"])
                found[key] = {
                    "phase": phase,
                    "time": clock,
                    "url": hit["url"],
                    "credit": hit.get("credit") or "",
                }

        # Require at least one genuine evening or night photo so we never fake a timeline.
        if "evening" not in found and "night" not in found:
            with self._lock:
                self._cache[cache_key] = None
            return None

        slides: List[dict] = []
        if "morning" in found:
            slides.append(found["morning"])
        if day_image:
            slides.append(
                {
                    "phase": "Afternoon",
                    "time": "2:00 PM",
                    "url": day_image,
                    "credit": "",
                }
            )
        if "evening" in found:
            slides.append(found["evening"])
        if "night" in found:
            slides.append(found["night"])

        result = slides if len(slides) >= 2 else None
        with self._lock:
            self._cache[cache_key] = result
        return [dict(item) for item in result] if result else None

    def gallery_for(
        self,
        name: str,
        *,
        state: str = "",
        limit: int = 8,
    ) -> List[str]:
        """Return up to ``limit`` crisp, high-res landscape photos for a gallery."""
        clean_name = " ".join(str(name or "").split())
        if not self.enabled or not clean_name:
            return []

        cache_key = f"{self.provider}:gallery:{clean_name.lower()}:{limit}"
        with self._lock:
            if cache_key in self._gallery_cache:
                return list(self._gallery_cache[cache_key])

        query = f"{clean_name} {state} India travel".strip() if state and state.lower() != clean_name.lower() else f"{clean_name} India travel"
        urls: List[str] = []
        if self.unsplash_key:
            try:
                resp = self.session.get(
                    self.UNSPLASH_URL,
                    params={
                        "query": query,
                        "orientation": "landscape",
                        "per_page": min(max(limit + 4, 10), 20),
                        "content_filter": "high",
                    },
                    headers={
                        "Authorization": f"Client-ID {self.unsplash_key}",
                        "Accept-Version": "v1",
                    },
                    timeout=6,
                )
                resp.raise_for_status()
                for item in resp.json().get("results") or []:
                    width = int(item.get("width") or 0)
                    height = int(item.get("height") or 0)
                    if width < 1400 or width <= height:
                        continue
                    raw = (item.get("urls") or {}).get("raw")
                    if raw:
                        sep = "&" if "?" in raw else "?"
                        url = f"{raw}{sep}w=2200&q=90&auto=format&fit=max"
                    else:
                        url = (item.get("urls") or {}).get("full") or (item.get("urls") or {}).get("regular")
                    if url and url not in urls:
                        urls.append(url)
                    if len(urls) >= limit:
                        break
            except (requests.RequestException, ValueError, TypeError):
                pass

        with self._lock:
            self._gallery_cache[cache_key] = urls
        return list(urls)

    def _search_one(self, query: str, exclude_ids: set[str]) -> Optional[dict]:
        if self.unsplash_key:
            hit = self._search_unsplash(query, exclude_ids)
            if hit:
                return hit
        if self.pexels_key:
            return self._search_pexels(query, exclude_ids)
        return None

    def _search_unsplash(self, query: str, exclude_ids: set[str]) -> Optional[dict]:
        try:
            resp = self.session.get(
                self.UNSPLASH_URL,
                params={
                    "query": query,
                    "orientation": "landscape",
                    "per_page": 6,
                    "content_filter": "high",
                },
                headers={
                    "Authorization": f"Client-ID {self.unsplash_key}",
                    "Accept-Version": "v1",
                },
                timeout=6,
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
        except (requests.RequestException, ValueError, TypeError):
            return None

        for item in results:
            pid = f"unsplash:{item.get('id')}"
            if pid in exclude_ids:
                continue
            width = int(item.get("width") or 0)
            height = int(item.get("height") or 0)
            if width < 1400 or width <= height:
                continue
            urls = item.get("urls") or {}
            raw = urls.get("raw")
            if raw:
                sep = "&" if "?" in raw else "?"
                url = f"{raw}{sep}w=2400&q=92&auto=format&fit=max"
            else:
                url = urls.get("full") or urls.get("regular")
            if not url:
                continue
            author = ((item.get("user") or {}).get("name") or "").strip()
            return {
                "id": pid,
                "url": url,
                "credit": f"Photo by {author} on Unsplash" if author else "Photo via Unsplash",
            }
        return None

    def _search_pexels(self, query: str, exclude_ids: set[str]) -> Optional[dict]:
        try:
            resp = self.session.get(
                self.PEXELS_URL,
                params={
                    "query": query,
                    "orientation": "landscape",
                    "per_page": 6,
                },
                headers={"Authorization": self.pexels_key},
                timeout=6,
            )
            resp.raise_for_status()
            photos = resp.json().get("photos") or []
        except (requests.RequestException, ValueError, TypeError):
            return None

        for item in photos:
            pid = f"pexels:{item.get('id')}"
            if pid in exclude_ids:
                continue
            width = int(item.get("width") or 0)
            height = int(item.get("height") or 0)
            if width < 1400 or width <= height:
                continue
            src = item.get("src") or {}
            url = src.get("original") or src.get("large2x") or src.get("landscape")
            if not url:
                continue
            author = str(item.get("photographer") or "").strip()
            return {
                "id": pid,
                "url": url,
                "credit": f"Photo by {author} on Pexels" if author else "Photo via Pexels",
            }
        return None
