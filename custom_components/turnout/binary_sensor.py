"""Binary sensors for TurnOut."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import TurnOutConfigEntry, TurnOutCoordinator
from .entity import TurnOutEntity
from .feed import KIND_WARNING, STATUS_ACTIVE


async def async_setup_entry(
    hass: HomeAssistant, entry: TurnOutConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up binary sensors."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [ActiveIncidentBinarySensor(coordinator), WarningBinarySensor(coordinator)]
    if coordinator.data.fire_district:
        entities.append(TotalFireBanBinarySensor(coordinator))
    async_add_entities(entities)


class ActiveIncidentBinarySensor(TurnOutEntity, BinarySensorEntity):
    """On while an active (not yet controlled) incident is in the area."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "active_incident")

    @property
    def is_on(self) -> bool:
        """Return True if an active incident is nearby."""
        return any(i.kind != KIND_WARNING and i.status_bucket == STATUS_ACTIVE for i in self.coordinator.data.incidents)


class WarningBinarySensor(TurnOutEntity, BinarySensorEntity):
    """On while a public warning covers or is near the area."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "warning_active")

    @property
    def is_on(self) -> bool:
        """Return True if a warning is in the area."""
        return any(i.kind == KIND_WARNING for i in self.coordinator.data.incidents)


class TotalFireBanBinarySensor(TurnOutEntity, BinarySensorEntity):
    """On when a Total Fire Ban applies today."""

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "total_fire_ban")

    @property
    def is_on(self) -> bool | None:
        """Return the ban status, or None if unknown."""
        return self.coordinator.data.total_fire_ban
