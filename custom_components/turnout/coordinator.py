"""Data update coordinator for TurnOut."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import FeedError, VicEmergencyClient
from .const import (
    CONF_AGENCIES,
    CONF_CATEGORIES,
    CONF_FIRE_DISTRICT,
    CONF_INCLUDE_CONTROLLED,
    CONF_INCLUDE_FINISHED,
    CONF_INCLUDE_PLANNED_BURNS,
    CONF_INCLUDE_WARNINGS,
    CONF_LOCATION,
    CONF_LOCATION_ENTITY,
    CONF_LOCATION_MODE,
    CONF_MIN_WARNING_LEVEL,
    CONF_RADIUS_KM,
    CONF_SCAN_INTERVAL,
    DEFAULT_AGENCIES,
    DEFAULT_MIN_WARNING_LEVEL,
    DEFAULT_NAME,
    DEFAULT_RADIUS_KM,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_ALERT,
    EVENT_TYPE_CLOSED,
    EVENT_TYPE_ESCALATED,
    EVENT_TYPE_NEW,
    EVENT_TYPE_WARNING,
    FIRE_DISTRICT_NONE,
    FIRE_DISTRICTS,
    LOCATION_CUSTOM,
    LOCATION_ENTITY,
    LOCATION_HOME,
    MIN_SCAN_INTERVAL,
    STORAGE_VERSION,
    WARNING_LEVEL_FROM_OPTION,
)
from .demo import build_demo_incidents
from .feed import (
    KIND_WARNING,
    STATUS_FINISHED,
    AlertFilter,
    FeedSnapshot,
    Incident,
    forecast_for_day,
    melbourne_today,
    parse_feed,
    tfb_area_covers,
)

_LOGGER = logging.getLogger(__name__)

FEED_CACHE_SECONDS = 30
MISSING_BEFORE_CLOSED = 2

type TurnOutConfigEntry = ConfigEntry[TurnOutCoordinator]


@dataclass(slots=True)
class Alert:
    """Something worth telling the user about."""

    event_type: str
    incident: dict[str, Any]
    previous_status: str | None = None

    def as_event_data(self) -> dict[str, Any]:
        """Return data for HA events."""
        data = dict(self.incident)
        if self.previous_status is not None:
            data["previous_status"] = self.previous_status
        return data


@dataclass(slots=True)
class TurnOutData:
    """What the coordinator hands to entities."""

    incidents: list[Incident]
    latitude: float
    longitude: float
    fire_district: str | None = None
    fire_danger_rating: str | None = None
    total_fire_ban: bool | None = None
    feed_updated: datetime | None = None
    fetched_at: datetime | None = None
    counts: dict[str, int] = field(default_factory=dict)


class FeedCache:
    """Share one feed download between all TurnOut entries."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Set up the cache."""
        self._client = VicEmergencyClient(async_get_clientsession(hass))
        self._lock = asyncio.Lock()
        self._snapshot: FeedSnapshot | None = None
        self._fetched: datetime | None = None

    @property
    def source_url(self) -> str | None:
        """Return the URL that last worked."""
        return self._client.last_url

    async def async_get(self) -> FeedSnapshot:
        """Return a fresh-enough parsed feed."""
        async with self._lock:
            now = dt_util.utcnow()
            if (
                self._snapshot is not None
                and self._fetched is not None
                and now - self._fetched < timedelta(seconds=FEED_CACHE_SECONDS)
            ):
                return self._snapshot
            raw = await self._client.async_fetch()
            self._snapshot = await asyncio.get_running_loop().run_in_executor(None, parse_feed, raw)
            self._fetched = now
            return self._snapshot


def get_feed_cache(hass: HomeAssistant) -> FeedCache:
    """Return the shared feed cache."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if "feed" not in domain_data:
        domain_data["feed"] = FeedCache(hass)
    return domain_data["feed"]


def _key(item: Incident) -> str:
    return f"{item.kind}:{item.id}"


class TurnOutCoordinator(DataUpdateCoordinator[TurnOutData]):
    """Poll VicEmergency and work out what is new."""

    config_entry: TurnOutConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TurnOutConfigEntry) -> None:
        """Set up the coordinator."""
        self.config = {**entry.data, **entry.options}
        interval = max(MIN_SCAN_INTERVAL, int(self.config.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=interval),
        )
        self.place_name: str = self.config.get(CONF_NAME, entry.title or DEFAULT_NAME)
        self.notifications_enabled = True
        self.demo_mode = False
        self.notifier: Any = None
        self._feed = get_feed_cache(hass)
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._state: dict[str, dict[str, Any]] | None = None
        self._loaded = False
        self._alert_listeners: list[Callable[[list[Alert]], Any]] = []
        self.last_alerts: list[Alert] = []
        self._warned_location = False

    # ------------------------------------------------------------------
    # Configuration helpers
    # ------------------------------------------------------------------

    @property
    def config_hash(self) -> str:
        """Hash of the settings that decide what matches."""
        keys = (
            CONF_LOCATION_MODE,
            CONF_LOCATION,
            CONF_LOCATION_ENTITY,
            CONF_RADIUS_KM,
            CONF_AGENCIES,
            CONF_CATEGORIES,
            CONF_INCLUDE_WARNINGS,
            CONF_MIN_WARNING_LEVEL,
            CONF_INCLUDE_CONTROLLED,
            CONF_INCLUDE_FINISHED,
            CONF_INCLUDE_PLANNED_BURNS,
        )
        blob = json.dumps({k: self.config.get(k) for k in keys}, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:16]

    def resolve_location(self) -> tuple[float, float]:
        """Return the (lat, lon) alerts are measured from."""
        mode = self.config.get(CONF_LOCATION_MODE, LOCATION_HOME)
        if mode == LOCATION_CUSTOM:
            loc = self.config.get(CONF_LOCATION) or {}
            try:
                return float(loc[ATTR_LATITUDE]), float(loc[ATTR_LONGITUDE])
            except (KeyError, TypeError, ValueError):
                pass
        elif mode == LOCATION_ENTITY:
            entity_id = self.config.get(CONF_LOCATION_ENTITY)
            state = self.hass.states.get(entity_id) if entity_id else None
            if state is not None:
                try:
                    return float(state.attributes[ATTR_LATITUDE]), float(state.attributes[ATTR_LONGITUDE])
                except (KeyError, TypeError, ValueError):
                    pass
            if not self._warned_location:
                _LOGGER.warning("%s has no location yet, using the Home Assistant home location", entity_id)
                self._warned_location = True
        return self.hass.config.latitude, self.hass.config.longitude

    def build_filter(self, lat: float, lon: float) -> AlertFilter:
        """Build the alert filter from the config."""
        return AlertFilter(
            latitude=lat,
            longitude=lon,
            radius_km=float(self.config.get(CONF_RADIUS_KM, DEFAULT_RADIUS_KM)),
            agencies=self.config.get(CONF_AGENCIES, DEFAULT_AGENCIES),
            categories=self.config.get(CONF_CATEGORIES) or None,
            include_warnings=self.config.get(CONF_INCLUDE_WARNINGS, True),
            min_warning_level=WARNING_LEVEL_FROM_OPTION.get(
                self.config.get(CONF_MIN_WARNING_LEVEL, DEFAULT_MIN_WARNING_LEVEL), 1
            ),
            include_controlled=self.config.get(CONF_INCLUDE_CONTROLLED, True),
            include_finished=self.config.get(CONF_INCLUDE_FINISHED, False),
            include_planned_burns=self.config.get(CONF_INCLUDE_PLANNED_BURNS, False),
        )

    # ------------------------------------------------------------------
    # Alert listeners
    # ------------------------------------------------------------------

    @callback
    def async_add_alert_listener(self, listener: Callable[[list[Alert]], Any]) -> Callable[[], None]:
        """Register a callback for new alerts. Returns a remover."""
        self._alert_listeners.append(listener)

        @callback
        def remove() -> None:
            self._alert_listeners.remove(listener)

        return remove

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    async def _async_update_data(self) -> TurnOutData:
        if not self._loaded:
            stored = await self._store.async_load()
            if stored and stored.get("config_hash") == self.config_hash:
                self._state = stored.get("items") or {}
            self._loaded = True

        try:
            snapshot = await self._feed.async_get()
        except (FeedError, ValueError) as err:
            if not self.demo_mode:
                raise UpdateFailed(f"Could not fetch VicEmergency feed: {err}") from err
            # Demo mode still works offline.
            snapshot = FeedSnapshot(incidents=[], area_products=[], forecasts=[], last_updated=None, feature_count=0)

        lat, lon = self.resolve_location()
        # Copy incidents, as distance is set per entry and the feed is shared.
        items = [replace(i) for i in snapshot.incidents]
        if self.demo_mode:
            radius = float(self.config.get(CONF_RADIUS_KM, DEFAULT_RADIUS_KM))
            items.extend(build_demo_incidents(lat, lon, radius))
        matches = self.build_filter(lat, lon).apply(items)

        district = self.config.get(CONF_FIRE_DISTRICT)
        rating: str | None = None
        ban: bool | None = None
        if district and district != FIRE_DISTRICT_NONE and district in FIRE_DISTRICTS:
            rating, ban = forecast_for_day(snapshot.forecasts, district, melbourne_today())
        if tfb_area_covers(snapshot.area_products, lat, lon):
            ban = True

        counts: dict[str, int] = {}
        for item in matches:
            if item.kind != KIND_WARNING:
                counts[item.agency] = counts.get(item.agency, 0) + 1

        # Demo incidents never alert and are never stored.
        alerts = self._diff([m for m in matches if not m.demo], {_key(i): i for i in items if not i.demo})
        if alerts:
            self.last_alerts = alerts
            self._dispatch(alerts)
        await self._store.async_save({"config_hash": self.config_hash, "items": self._state or {}})

        return TurnOutData(
            incidents=matches,
            latitude=lat,
            longitude=lon,
            fire_district=district if district != FIRE_DISTRICT_NONE else None,
            fire_danger_rating=rating,
            total_fire_ban=ban,
            feed_updated=snapshot.last_updated,
            fetched_at=dt_util.utcnow(),
            counts=counts,
        )

    def _diff(self, matches: list[Incident], in_feed: dict[str, Incident]) -> list[Alert]:
        """Compare with what we knew last time and return alerts."""
        baseline = self._state is None
        previous = self._state or {}
        new_state: dict[str, dict[str, Any]] = {}
        alerts: list[Alert] = []

        for item in matches:
            key = _key(item)
            info = item.as_dict()
            record = {
                "rank": item.status_rank,
                "level": item.warning_level,
                "status": item.status,
                "missing": 0,
                "info": info,
            }
            old = previous.get(key)
            new_state[key] = record
            if baseline:
                continue
            if old is None:
                if item.kind == KIND_WARNING:
                    alerts.append(Alert(EVENT_TYPE_WARNING, info))
                elif item.status_bucket != STATUS_FINISHED:
                    alerts.append(Alert(EVENT_TYPE_NEW, info))
                continue
            if item.status_bucket == STATUS_FINISHED and old.get("rank", 2) > 0:
                alerts.append(Alert(EVENT_TYPE_CLOSED, info, old.get("status")))
            elif item.warning_level > old.get("level", 0) or item.status_rank > old.get("rank", 2):
                alerts.append(Alert(EVENT_TYPE_ESCALATED, info, old.get("status")))

        for key, old in previous.items():
            if key in new_state:
                continue
            still_listed = in_feed.get(key)
            if still_listed is not None:
                # Filtered out now. Report it as over only if it is finished.
                if still_listed.status_bucket == STATUS_FINISHED and old.get("rank", 2) > 0:
                    info = {**(old.get("info") or {}), "status": still_listed.status}
                    alerts.append(Alert(EVENT_TYPE_CLOSED, info, old.get("status")))
                continue
            missing = int(old.get("missing", 0)) + 1
            if missing >= MISSING_BEFORE_CLOSED:
                if old.get("rank", 2) > 0:
                    info = dict(old.get("info") or {})
                    info["status"] = "No longer listed"
                    alerts.append(Alert(EVENT_TYPE_CLOSED, info, old.get("status")))
                continue
            new_state[key] = {**old, "missing": missing}

        self._state = new_state
        return alerts

    @callback
    def _dispatch(self, alerts: list[Alert]) -> None:
        for alert in alerts:
            self.hass.bus.async_fire(
                EVENT_ALERT,
                {
                    "entry_id": self.config_entry.entry_id,
                    "place": self.place_name,
                    "event_type": alert.event_type,
                    **alert.as_event_data(),
                },
            )
        for listener in list(self._alert_listeners):
            try:
                result = listener(alerts)
                if asyncio.iscoroutine(result):
                    self.config_entry.async_create_background_task(self.hass, result, f"{DOMAIN}_alert_listener")
            except Exception:  # noqa: BLE001 - one bad listener must not stop the rest
                _LOGGER.exception("TurnOut alert listener failed")
