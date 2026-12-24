"""Live Trending Destinations engine for India.

Keeps Atulya Yatra's Trending board genuinely alive by combining:
  1. Live Google Trends India RSS (geo=IN) + Google News India Travel RSS
     headlines (auto-refreshed every 6 hours, fail-soft if offline).
  2. Active-month festivals and current/upcoming seasonal fit.
  3. Recent visitor activity in the local database (last 30 days).
  4. Rating, log(review momentum), popularity, and a gentle daily freshness
     rotation among close contenders so the board evolves naturally.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import hashlib
import math
import re
import threading
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import xml.etree.ElementTree as ET

import requests

TRENDS_RSS_URL = "https://trends.google.com/trending/rss?geo=IN"
TRAVEL_NEWS_RSS_URL = (
    "https://news.google.com/rss/search"
    "?q=India+travel+tourism+destination+hill+station+beach&hl=en-IN&gl=IN&ceid=IN:en"
)
CACHE_TTL_SECONDS = 6 * 60 * 60  # Refresh live trend signals every 6 hours.


class LiveTrendingService:
    """Computes live, time-varying trending scores for Indian places."""

    def __init__(self, *, session: Optional[requests.Session] = None):
        self._session = session or requests.Session()
        self._lock = threading.Lock()
        self._fetched_at: Optional[datetime] = None
        self._live_corpus: str = ""
        self._live_sources: int = 0

    def _refresh_live_signals(self, now: datetime) -> Tuple[str, int]:
        with self._lock:
            if (
                self._fetched_at is not None
                and (now - self._fetched_at).total_seconds() < CACHE_TTL_SECONDS
            ):
                return self._live_corpus, self._live_sources

        chunks: List[str] = []
        sources_ok = 0
        headers = {"User-Agent": "AtulyaYatra/2.0 (India travel discovery)"}

        for url in (TRENDS_RSS_URL, TRAVEL_NEWS_RSS_URL):
            try:
                resp = self._session.get(url, headers=headers, timeout=6)
                if resp.status_code != 200 or not resp.content:
                    continue
                root = ET.fromstring(resp.content)
                titles = [
                    (el.text or "").strip().lower()
                    for el in root.findall(".//item/title")
                    if el.text
                ]
                if titles:
                    chunks.extend(titles)
                    sources_ok += 1
            except Exception:
                continue

        corpus = " \n ".join(chunks)
        with self._lock:
            self._fetched_at = now
            self._live_corpus = corpus
            self._live_sources = sources_ok
        return corpus, sources_ok

    @staticmethod
    def _mention_count(corpus: str, place: dict) -> int:
        if not corpus:
            return 0
        names = [str(place.get("name") or "").strip()]
        names.extend(str(a).strip() for a in (place.get("aliases") or []))
        total = 0
        for raw in names:
            # Strip parentheticals like "Ooty (Ootacamund)" -> "Ooty"
            base = re.sub(r"\s*\([^)]*\)", "", raw).strip().lower()
            if len(base) < 3:
                continue
            total += len(re.findall(rf"\b{re.escape(base)}\b", corpus))
        return total

    @staticmethod
    def _has_festival_this_month(place: dict, month_l: str, month_abbr: str) -> bool:
        for fest in place.get("festivals") or []:
            when = str((fest.get("time") if isinstance(fest, dict) else fest) or "").lower()
            if month_l in when or month_abbr in when:
                return True
        return False

    @staticmethod
    def _daily_jitter(slug: str, day_key: str) -> float:
        """Small deterministic daily shift (0..6 pts) so close contenders rotate daily."""
        digest = hashlib.sha256(f"{slug}:{day_key}".encode("utf-8")).digest()
        return (digest[0] / 255.0) * 6.0

    def rank(
        self,
        places: Iterable[dict],
        *,
        limit: int = 24,
        recent_feedback_counts: Optional[Dict[str, int]] = None,
        has_photo_fn=None,
        now: Optional[datetime] = None,
    ) -> Tuple[List[dict], dict]:
        now_dt = now or datetime.now(UTC)
        month = now_dt.strftime("%B")
        month_l = month.lower()
        month_abbr = now_dt.strftime("%b").lower()
        next_month_l = (now_dt + timedelta(days=31)).strftime("%B").lower()
        day_key = now_dt.strftime("%Y-%m-%d")

        corpus, sources_ok = self._refresh_live_signals(now_dt)
        fb_counts = recent_feedback_counts or {}

        scored: List[Tuple[float, dict]] = []
        for place in places:
            slug = str(place.get("slug") or "")
            mentions = self._mention_count(corpus, place)
            seasons = [str(m).lower() for m in (place.get("best_season") or [])]
            in_season = bool(seasons and month_l in seasons)
            upcoming_season = bool(seasons and not in_season and next_month_l in seasons)
            festival_now = self._has_festival_this_month(place, month_l, month_abbr)
            recent_fb = int(fb_counts.get(slug, 0))

            score = 0.0
            score += min(mentions, 5) * 14.0              # Live search & news surge
            score += 24.0 if in_season else (10.0 if upcoming_season else 0.0)
            score += 14.0 if festival_now else 0.0        # Active festival boost
            score += min(recent_fb, 10) * 4.0             # Live visitor engagement
            score += float(place.get("rating") or 4.0) * 12.0
            score += math.log1p(max(0, int(place.get("reviews") or 0))) * 3.8
            score += float(place.get("popularity") or 50) * 0.25
            if has_photo_fn and has_photo_fn(place):
                score += 10.0
            score += self._daily_jitter(slug, day_key)

            # Pick the most honest, human-readable trend reason.
            if mentions >= 1:
                reason = "Trending in India news & search"
            elif festival_now:
                reason = f"Festival season in {month}"
            elif in_season:
                reason = f"Peak {month} season"
            elif recent_fb >= 1:
                reason = "Active traveller buzz"
            elif upcoming_season:
                reason = "Rising for next month"
            elif place.get("is_hidden_gem"):
                reason = "Rising offbeat gem"
            else:
                reason = "Traveller favourite"

            item = dict(place)
            item["trend_reason"] = reason
            item["trend_score"] = round(score, 2)
            scored.append((score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        meta = {
            "month": month,
            "updated_date": now_dt.strftime("%d %b %Y"),
            "live_feeds_active": sources_ok > 0,
        }
        return [item for _, item in scored[:limit]], meta
