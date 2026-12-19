"""Diagnostics for TurnOut."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_LOCATION, CONF_NOTIFY_TARGETS
from .coordinator import TurnOutConfigEntry, get_feed_cache

TO_REDACT = {CONF_LOCATION, CONF_NOTIFY_TARGETS, "latitude", "longitude"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TurnOutConfigEntry) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "config": async_redact_data(coordinator.config, TO_REDACT),
        "feed_url": get_feed_cache(hass).source_url,
        "last_update_success": coordinator.last_update_success,
        "feed_updated": data.feed_updated.isoformat() if data and data.feed_updated else None,
        "fire_district": data.fire_district if data else None,
        "fire_danger_rating": data.fire_danger_rating if data else None,
        "total_fire_ban": data.total_fire_ban if data else None,
        "counts": data.counts if data else {},
        "incidents": [
            async_redact_data(i.as_dict(), {"latitude", "longitude"}) for i in (data.incidents if data else [])
        ],
        "notifications_enabled": coordinator.notifications_enabled,
    }
