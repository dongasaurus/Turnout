"""Switch to pause TurnOut notifications."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .coordinator import TurnOutConfigEntry, TurnOutCoordinator
from .entity import TurnOutEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: TurnOutConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the switch."""
    async_add_entities([NotificationsSwitch(entry.runtime_data), DemoSwitch(entry.runtime_data)])


class NotificationsSwitch(TurnOutEntity, SwitchEntity, RestoreEntity):
    """Turn phone notifications on or off. Sensors keep updating either way."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the switch."""
        super().__init__(coordinator, "notifications")

    async def async_added_to_hass(self) -> None:
        """Restore the last state."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None:
            self.coordinator.notifications_enabled = last.state != STATE_OFF

    @property
    def is_on(self) -> bool:
        """Return True if notifications are on."""
        return self.coordinator.notifications_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn notifications on."""
        self.coordinator.notifications_enabled = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn notifications off."""
        self.coordinator.notifications_enabled = False
        self.async_write_ha_state()


class DemoSwitch(TurnOutEntity, SwitchEntity):
    """Show sample incidents, for designing dashboards. Off after a restart."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the switch."""
        super().__init__(coordinator, "demo_mode")

    @property
    def is_on(self) -> bool:
        """Return True while demo incidents are shown."""
        return self.coordinator.demo_mode

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Show demo incidents."""
        self.coordinator.demo_mode = True
        await self.coordinator.async_refresh()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Hide demo incidents."""
        self.coordinator.demo_mode = False
        await self.coordinator.async_refresh()
        self.async_write_ha_state()
