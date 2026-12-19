"""Map pins for TurnOut incidents (use a Map card with geo_location_sources: turnout)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import AGENCY_SHORT_NAMES, ATTRIBUTION, CATEGORY_ICONS, DOMAIN, WARNING_ICON
from .coordinator import TurnOutConfigEntry, TurnOutCoordinator
from .feed import KIND_WARNING, Incident


async def async_setup_entry(
    hass: HomeAssistant, entry: TurnOutConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Keep one geo_location entity per incident in the area."""
    coordinator = entry.runtime_data
    tracked: dict[str, IncidentLocation] = {}

    @callback
    def _sync() -> None:
        current = {f"{i.kind}:{i.id}": i for i in coordinator.data.incidents}
        for key in list(tracked):
            if key not in current:
                entity = tracked.pop(key)
                hass.async_create_task(entity.async_remove(force_remove=True))
        new = [IncidentLocation(coordinator, key) for key in current if key not in tracked]
        for entity in new:
            tracked[entity.key] = entity
        if new:
            async_add_entities(new)

    _sync()
    entry.async_on_unload(coordinator.async_add_listener(_sync))


class IncidentLocation(CoordinatorEntity[TurnOutCoordinator], GeolocationEvent):
    """One incident on the map."""

    _attr_should_poll = False
    _attr_source = DOMAIN
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: TurnOutCoordinator, key: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator)
        self.key = key

    def _item(self) -> Incident | None:
        for item in self.coordinator.data.incidents:
            if f"{item.kind}:{item.id}" == self.key:
                return item
        return None

    @property
    def available(self) -> bool:
        """Available while the incident is still listed."""
        return super().available and self._item() is not None

    @property
    def name(self) -> str:
        """Return a short name."""
        item = self._item()
        if item is None:
            return "Incident"
        if item.kind == KIND_WARNING:
            return item.title
        agency = AGENCY_SHORT_NAMES.get(item.agency, item.agency.upper())
        return f"{agency} {item.type_label} - {item.location}".strip(" -")

    @property
    def icon(self) -> str:
        """Category icon."""
        item = self._item()
        if item is None:
            return CATEGORY_ICONS["other"]
        return WARNING_ICON if item.kind == KIND_WARNING else CATEGORY_ICONS.get(item.category, CATEGORY_ICONS["other"])

    @property
    def distance(self) -> float | None:
        """Distance from the alert location."""
        item = self._item()
        return None if item is None or item.distance_km is None else round(item.distance_km, 1)

    @property
    def latitude(self) -> float | None:
        """Latitude."""
        item = self._item()
        return item.latitude if item else None

    @property
    def longitude(self) -> float | None:
        """Longitude."""
        item = self._item()
        return item.longitude if item else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Incident details."""
        item = self._item()
        if item is None:
            return {}
        data = item.as_dict()
        for key in ("latitude", "longitude", "distance_km"):
            data.pop(key, None)
        return data
