"""Sensors for TurnOut."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    AGENCY_COLORS,
    AGENCY_SHORT_NAMES,
    CONF_AGENCIES,
    DEFAULT_AGENCIES,
    FIRE_DISTRICTS,
    WARNING_LEVEL_NAMES,
)
from .coordinator import TurnOutConfigEntry, TurnOutCoordinator
from .entity import TurnOutEntity
from .feed import KIND_WARNING, Incident

MAX_LISTED = 25


def _incidents(coordinator: TurnOutCoordinator) -> list[Incident]:
    return [i for i in coordinator.data.incidents if i.kind != KIND_WARNING]


def _warnings(coordinator: TurnOutCoordinator) -> list[Incident]:
    return [i for i in coordinator.data.incidents if i.kind == KIND_WARNING]


async def async_setup_entry(
    hass: HomeAssistant, entry: TurnOutConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        IncidentCountSensor(coordinator),
        NearestIncidentSensor(coordinator),
        WarningCountSensor(coordinator),
    ]
    entities.extend(
        AgencyCountSensor(coordinator, agency) for agency in coordinator.config.get(CONF_AGENCIES, DEFAULT_AGENCIES)
    )
    if coordinator.data.fire_district:
        entities.append(FireDangerRatingSensor(coordinator))
    async_add_entities(entities)


class IncidentCountSensor(TurnOutEntity, SensorEntity):
    """Number of matching incidents in the alert area."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "incidents")

    @property
    def native_value(self) -> int:
        """Return the count."""
        return len(_incidents(self.coordinator))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List the incidents, nearest first."""
        items = sorted(_incidents(self.coordinator), key=lambda i: i.distance_km or 0)
        data = self.coordinator.data
        return {
            "incidents": [i.as_dict() for i in items[:MAX_LISTED]],
            "by_agency": {AGENCY_SHORT_NAMES.get(k, k): v for k, v in data.counts.items()},
            "latitude_from": round(data.latitude, 5),
            "longitude_from": round(data.longitude, 5),
            "feed_updated": data.feed_updated.isoformat() if data.feed_updated else None,
            "demo_mode": self.coordinator.demo_mode,
        }


class AgencyCountSensor(TurnOutEntity, SensorEntity):
    """Number of matching incidents for one agency."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TurnOutCoordinator, agency: str) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, f"{agency}_incidents")
        self._agency = agency
        self._attr_translation_key = "agency_incidents"
        self._attr_translation_placeholders = {"agency": AGENCY_SHORT_NAMES.get(agency, agency.upper())}

    def _items(self) -> list[Incident]:
        return [i for i in _incidents(self.coordinator) if i.agency == self._agency]

    @property
    def native_value(self) -> int:
        """Return the count."""
        return len(self._items())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List this agency's incidents."""
        items = sorted(self._items(), key=lambda i: i.distance_km or 0)
        return {
            "agency": self._agency,
            "colour": AGENCY_COLORS.get(self._agency),
            "incidents": [i.as_dict() for i in items[:MAX_LISTED]],
        }


class NearestIncidentSensor(TurnOutEntity, SensorEntity):
    """Distance to the closest matching incident."""

    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "nearest_incident")

    def _nearest(self) -> Incident | None:
        items = _incidents(self.coordinator)
        return min(items, key=lambda i: i.distance_km or 0) if items else None

    @property
    def native_value(self) -> float | None:
        """Return the distance."""
        nearest = self._nearest()
        return None if nearest is None or nearest.distance_km is None else round(nearest.distance_km, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Describe the nearest incident."""
        nearest = self._nearest()
        return nearest.as_dict() if nearest else {}


class WarningCountSensor(TurnOutEntity, SensorEntity):
    """Number of public warnings affecting the alert area."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "warnings")

    @property
    def native_value(self) -> int:
        """Return the count."""
        return len(_warnings(self.coordinator))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List warnings, highest level first."""
        items = _warnings(self.coordinator)
        top = max((i.warning_level for i in items), default=0)
        return {
            "highest_level": WARNING_LEVEL_NAMES.get(top) if top else None,
            "warnings": [i.as_dict() for i in items[:MAX_LISTED]],
        }


class FireDangerRatingSensor(TurnOutEntity, SensorEntity):
    """Today's Fire Danger Rating for the chosen district."""

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "fire_danger_rating")

    @property
    def native_value(self) -> str | None:
        """Return the rating, title case."""
        rating = self.coordinator.data.fire_danger_rating
        return rating.title() if rating else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the district and ban status."""
        district = self.coordinator.data.fire_district
        return {
            "district": FIRE_DISTRICTS[district][0] if district in FIRE_DISTRICTS else district,
            "total_fire_ban": self.coordinator.data.total_fire_ban,
        }

    @property
    def icon(self) -> str:
        """Pick an icon by rating."""
        rating = (self.coordinator.data.fire_danger_rating or "").lower()
        if "catastrophic" in rating or "extreme" in rating:
            return "mdi:fire-alert"
        if "high" in rating:
            return "mdi:fire"
        return "mdi:gauge"
