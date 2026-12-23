"""TurnOut: VicEmergency alerts for CFA and VICSES volunteers and their families."""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, SERVICE_REFRESH, SERVICE_TEST_NOTIFICATION, STATIC_URL, THEME_JS_URL
from .coordinator import TurnOutConfigEntry, TurnOutCoordinator
from .notifier import Notifier

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.GEO_LOCATION,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SCHEMA = vol.Schema({vol.Optional("config_entry_id"): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up things shared by every TurnOut entry."""
    hass.data.setdefault(DOMAIN, {})
    await _async_register_static(hass)

    def _entries(call: ServiceCall) -> list[TurnOutConfigEntry]:
        entry_id = call.data.get("config_entry_id")
        entries = [
            e for e in hass.config_entries.async_loaded_entries(DOMAIN) if entry_id is None or e.entry_id == entry_id
        ]
        if not entries:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_entries")
        return entries

    async def _test(call: ServiceCall) -> None:
        for entry in _entries(call):
            await entry.runtime_data.notifier.async_send_test()

    async def _refresh(call: ServiceCall) -> None:
        for entry in _entries(call):
            await entry.runtime_data.async_request_refresh()

    hass.services.async_register(DOMAIN, SERVICE_TEST_NOTIFICATION, _test, schema=SERVICE_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _refresh, schema=SERVICE_SCHEMA)
    return True


async def _async_register_static(hass: HomeAssistant) -> None:
    """Serve the notification badges and the Subtle Cyberpunk theme helper."""
    http = getattr(hass, "http", None)
    if http is None or hass.data[DOMAIN].get("static_registered"):
        return
    try:
        from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

        await http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "static"), True)]
        )
        hass.data[DOMAIN]["static_registered"] = True
    except Exception:  # noqa: BLE001 - badges are nice to have, not essential
        _LOGGER.warning("TurnOut could not register its notification images")
        return
    if "frontend" in hass.config.components:
        # Does nothing unless the Subtle Cyberpunk theme is in use.
        from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415

        version = (await async_get_integration(hass, DOMAIN)).version
        add_extra_js_url(hass, f"{THEME_JS_URL}?v={version}")


async def async_setup_entry(hass: HomeAssistant, entry: TurnOutConfigEntry) -> bool:
    """Set up one TurnOut alert area."""
    coordinator = TurnOutCoordinator(hass, entry)
    coordinator.notifier = Notifier(hass, coordinator)
    entry.async_on_unload(coordinator.async_add_alert_listener(coordinator.notifier.async_handle_alerts))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: TurnOutConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TurnOutConfigEntry) -> bool:
    """Unload an entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
