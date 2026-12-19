"""Base entity for TurnOut."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN, NAME
from .coordinator import TurnOutCoordinator


class TurnOutEntity(CoordinatorEntity[TurnOutCoordinator]):
    """Common bits for every TurnOut entity."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: TurnOutCoordinator, key: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=f"{NAME} {coordinator.place_name}",
            manufacturer=NAME,
            model="VicEmergency alert area",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://emergency.vic.gov.au/respond/",
        )
