"""Fetch the VicEmergency feed."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from .const import FEED_URLS

_LOGGER = logging.getLogger(__name__)

HEADERS = {
    "Accept": "application/geo+json, application/json",
    "Accept-Encoding": "gzip, deflate",
    "User-Agent": "TurnOut-HomeAssistant/1.0",
}


class FeedError(Exception):
    """Raised when the feed cannot be fetched or read."""


class VicEmergencyClient:
    """Tiny client for the public VicEmergency GeoJSON feed."""

    def __init__(self, session: aiohttp.ClientSession, urls: tuple[str, ...] = FEED_URLS) -> None:
        """Set up the client."""
        self._session = session
        self._urls = urls
        self.last_url: str | None = None

    async def async_fetch(self, timeout: float = 25) -> dict[str, Any]:
        """Return the feed as a dict, trying each URL in turn."""
        errors: list[str] = []
        for url in self._urls:
            try:
                async with asyncio.timeout(timeout):
                    resp = await self._session.get(url, headers=HEADERS)
                    if resp.status != 200:
                        errors.append(f"{url}: HTTP {resp.status}")
                        continue
                    data = await resp.json(content_type=None)
            except (TimeoutError, aiohttp.ClientError, ValueError) as err:
                errors.append(f"{url}: {err!r}")
                continue
            if isinstance(data, dict) and isinstance(data.get("features"), list):
                self.last_url = url
                return data
            errors.append(f"{url}: unexpected document")
        _LOGGER.debug("VicEmergency fetch failed: %s", errors)
        raise FeedError("; ".join(errors) or "No feed URLs configured")
