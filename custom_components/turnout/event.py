"""Event entity that fires for every TurnOut alert, for use in automations."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_TYPES
from .coordinator import Alert, TurnOutConfigEntry, TurnOutCoordinator
from .entity import TurnOutEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: TurnOutConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the event entity."""
    async_add_entities([AlertEvent(entry.runtime_data)])


class AlertEvent(TurnOutEntity, EventEntity):
    """Fires new_incident, escalated, new_warning and closed events."""

    _attr_event_types = EVENT_TYPES

    def __init__(self, coordinator: TurnOutCoordinator) -> None:
        """Set up the entity."""
        super().__init__(coordinator, "alert")

    async def async_added_to_hass(self) -> None:
        """Listen for alerts."""
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.async_add_alert_listener(self._handle_alerts))

    @callback
    def _handle_alerts(self, alerts: list[Alert]) -> None:
        for alert in alerts:
            self._trigger_event(alert.event_type, alert.as_event_data())
            self.async_write_ha_state()
