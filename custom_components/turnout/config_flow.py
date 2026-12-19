"""Config and options flow for TurnOut."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CATEGORIES,
    CONF_AGENCIES,
    CONF_CATEGORIES,
    CONF_CRITICAL_WARNINGS,
    CONF_FIRE_DISTRICT,
    CONF_INCLUDE_CONTROLLED,
    CONF_INCLUDE_FINISHED,
    CONF_INCLUDE_PLANNED_BURNS,
    CONF_INCLUDE_WARNINGS,
    CONF_LOCATION,
    CONF_LOCATION_ENTITY,
    CONF_LOCATION_MODE,
    CONF_MAX_PER_UPDATE,
    CONF_MIN_WARNING_LEVEL,
    CONF_NOTIFY_CLOSED,
    CONF_NOTIFY_ESCALATION,
    CONF_NOTIFY_NEW,
    CONF_NOTIFY_TARGETS,
    CONF_PERSISTENT,
    CONF_QUIET_END,
    CONF_QUIET_START,
    CONF_RADIUS_KM,
    CONF_SCAN_INTERVAL,
    DEFAULT_AGENCIES,
    DEFAULT_MAX_PER_UPDATE,
    DEFAULT_MIN_WARNING_LEVEL,
    DEFAULT_NAME,
    DEFAULT_RADIUS_KM,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    FIRE_DISTRICT_NONE,
    FIRE_DISTRICTS,
    LOCATION_CUSTOM,
    LOCATION_ENTITY,
    LOCATION_HOME,
    LOCATION_MODES,
    MIN_SCAN_INTERVAL,
    NAME,
    SELECTABLE_AGENCIES,
    WARNING_LEVEL_OPTIONS,
)
from .feed import guess_fire_district

LOCATION_ENTITY_DOMAINS = ["zone", "person", "device_tracker"]


def _home(hass: HomeAssistant) -> dict[str, float]:
    return {ATTR_LATITUDE: hass.config.latitude, ATTR_LONGITUDE: hass.config.longitude}


def _notify_services(hass: HomeAssistant) -> list[str]:
    services = hass.services.async_services_for_domain("notify")
    return sorted(s for s in services if s not in ("send_message", "persistent_notification"))


def _select(options: list[str], key: str, multiple: bool = False, custom: bool = False) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            multiple=multiple,
            custom_value=custom,
            translation_key=key,
            mode=selector.SelectSelectorMode.LIST if multiple and not custom else selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _notify_selector(hass: HomeAssistant) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=_notify_services(hass),
            multiple=True,
            custom_value=True,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


RADIUS_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=1, max=250, step=1, unit_of_measurement="km", mode=selector.NumberSelectorMode.SLIDER
    )
)
DISTRICT_OPTIONS = [FIRE_DISTRICT_NONE, *FIRE_DISTRICTS]


def _area_schema(hass: HomeAssistant) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_LOCATION_MODE): _select(LOCATION_MODES, CONF_LOCATION_MODE),
            vol.Optional(CONF_LOCATION): selector.LocationSelector(selector.LocationSelectorConfig(radius=False)),
            vol.Optional(CONF_LOCATION_ENTITY): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=LOCATION_ENTITY_DOMAINS)
            ),
            vol.Required(CONF_RADIUS_KM): RADIUS_SELECTOR,
            vol.Required(CONF_FIRE_DISTRICT): _select(DISTRICT_OPTIONS, CONF_FIRE_DISTRICT),
        }
    )


FILTER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_AGENCIES): _select(SELECTABLE_AGENCIES, CONF_AGENCIES, multiple=True),
        vol.Required(CONF_CATEGORIES): _select(CATEGORIES, CONF_CATEGORIES, multiple=True),
        vol.Required(CONF_INCLUDE_WARNINGS): selector.BooleanSelector(),
        vol.Required(CONF_MIN_WARNING_LEVEL): _select(WARNING_LEVEL_OPTIONS, CONF_MIN_WARNING_LEVEL),
        vol.Required(CONF_INCLUDE_CONTROLLED): selector.BooleanSelector(),
        vol.Required(CONF_INCLUDE_FINISHED): selector.BooleanSelector(),
        vol.Required(CONF_INCLUDE_PLANNED_BURNS): selector.BooleanSelector(),
    }
)


def _notification_schema(hass: HomeAssistant) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(CONF_NOTIFY_TARGETS): _notify_selector(hass),
            vol.Required(CONF_NOTIFY_NEW): selector.BooleanSelector(),
            vol.Required(CONF_NOTIFY_ESCALATION): selector.BooleanSelector(),
            vol.Required(CONF_NOTIFY_CLOSED): selector.BooleanSelector(),
            vol.Required(CONF_CRITICAL_WARNINGS): selector.BooleanSelector(),
            vol.Required(CONF_MAX_PER_UPDATE): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=20, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(CONF_QUIET_START): selector.TimeSelector(),
            vol.Optional(CONF_QUIET_END): selector.TimeSelector(),
            vol.Required(CONF_PERSISTENT): selector.BooleanSelector(),
            vol.Required(CONF_SCAN_INTERVAL): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL,
                    max=900,
                    step=30,
                    unit_of_measurement="s",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )


DEFAULTS: dict[str, Any] = {
    CONF_RADIUS_KM: DEFAULT_RADIUS_KM,
    CONF_AGENCIES: DEFAULT_AGENCIES,
    CONF_CATEGORIES: CATEGORIES,
    CONF_INCLUDE_WARNINGS: True,
    CONF_MIN_WARNING_LEVEL: DEFAULT_MIN_WARNING_LEVEL,
    CONF_INCLUDE_CONTROLLED: True,
    CONF_INCLUDE_FINISHED: False,
    CONF_INCLUDE_PLANNED_BURNS: False,
    CONF_NOTIFY_TARGETS: [],
    CONF_NOTIFY_NEW: True,
    CONF_NOTIFY_ESCALATION: True,
    CONF_NOTIFY_CLOSED: False,
    CONF_CRITICAL_WARNINGS: False,
    CONF_MAX_PER_UPDATE: DEFAULT_MAX_PER_UPDATE,
    CONF_PERSISTENT: False,
    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
}


def _clean_numbers(data: dict[str, Any]) -> dict[str, Any]:
    """Selectors return floats; keep whole numbers as int."""
    for key in (CONF_RADIUS_KM, CONF_MAX_PER_UPDATE, CONF_SCAN_INTERVAL):
        if key in data and data[key] is not None:
            data[key] = int(data[key])
    return data


class TurnOutConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a TurnOut alert area."""

    VERSION = 1

    def __init__(self) -> None:
        """Start a new flow."""
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> TurnOutOptionsFlow:
        """Return the options flow."""
        return TurnOutOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """First step: name, where, how far and which agencies."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_AGENCIES):
                errors[CONF_AGENCIES] = "no_agencies"
            else:
                self._data.update(_clean_numbers(user_input))
                mode = user_input[CONF_LOCATION_MODE]
                if mode == LOCATION_CUSTOM:
                    return await self.async_step_custom_location()
                if mode == LOCATION_ENTITY:
                    return await self.async_step_entity_location()
                return await self.async_step_notifications()

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector(),
                vol.Required(CONF_LOCATION_MODE, default=LOCATION_HOME): _select(LOCATION_MODES, CONF_LOCATION_MODE),
                vol.Required(CONF_RADIUS_KM, default=DEFAULT_RADIUS_KM): RADIUS_SELECTOR,
                vol.Required(CONF_AGENCIES, default=DEFAULT_AGENCIES): _select(
                    SELECTABLE_AGENCIES, CONF_AGENCIES, multiple=True
                ),
                vol.Required(CONF_INCLUDE_WARNINGS, default=True): selector.BooleanSelector(),
            }
        )
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_custom_location(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a spot on the map."""
        if user_input is not None and CONF_LOCATION in user_input:
            self._data[CONF_LOCATION] = user_input[CONF_LOCATION]
            return await self.async_step_notifications()
        schema = vol.Schema(
            {
                vol.Required(CONF_LOCATION, default=_home(self.hass)): selector.LocationSelector(
                    selector.LocationSelectorConfig(radius=False)
                )
            }
        )
        return self.async_show_form(step_id="custom_location", data_schema=schema)

    async def async_step_entity_location(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Follow a zone, person or device tracker."""
        if user_input is not None and user_input.get(CONF_LOCATION_ENTITY):
            self._data[CONF_LOCATION_ENTITY] = user_input[CONF_LOCATION_ENTITY]
            return await self.async_step_notifications()
        schema = vol.Schema(
            {
                vol.Required(CONF_LOCATION_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=LOCATION_ENTITY_DOMAINS)
                )
            }
        )
        return self.async_show_form(step_id="entity_location", data_schema=schema)

    def _guess_district(self) -> str:
        loc = self._data.get(CONF_LOCATION) or _home(self.hass)
        entity_id = self._data.get(CONF_LOCATION_ENTITY)
        if entity_id and (state := self.hass.states.get(entity_id)) is not None:
            if ATTR_LATITUDE in state.attributes and ATTR_LONGITUDE in state.attributes:
                loc = state.attributes
        try:
            return guess_fire_district(float(loc[ATTR_LATITUDE]), float(loc[ATTR_LONGITUDE]))
        except (KeyError, TypeError, ValueError):
            return FIRE_DISTRICT_NONE

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Last step: who gets notified, and the fire district."""
        if user_input is not None:
            self._data.update(user_input)
            data = {**DEFAULTS, **self._data}
            name = data.get(CONF_NAME) or DEFAULT_NAME
            return self.async_create_entry(title=f"{name}", data=data)

        schema = vol.Schema(
            {
                vol.Optional(CONF_NOTIFY_TARGETS, default=[]): _notify_selector(self.hass),
                vol.Required(CONF_FIRE_DISTRICT, default=self._guess_district()): _select(
                    DISTRICT_OPTIONS, CONF_FIRE_DISTRICT
                ),
            }
        )
        return self.async_show_form(
            step_id="notifications", data_schema=schema, description_placeholders={"name": NAME}
        )


class TurnOutOptionsFlow(OptionsFlow):
    """Change a TurnOut alert area."""

    @property
    def _current(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the options menu."""
        return self.async_show_menu(step_id="init", menu_options=["area", "filters", "notifications"])

    def _save(self, user_input: dict[str, Any], optional_keys: tuple[str, ...] = ()) -> ConfigFlowResult:
        options = dict(self.config_entry.options)
        # A cleared optional field is missing from user_input; store it as empty
        # so it does not fall back to the value from the original setup.
        for key in optional_keys:
            options[key] = [] if key == CONF_NOTIFY_TARGETS else None
        options.update(_clean_numbers(dict(user_input)))
        return self.async_create_entry(data=options)

    async def async_step_area(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Where alerts are measured from."""
        errors: dict[str, str] = {}
        if user_input is not None:
            mode = user_input.get(CONF_LOCATION_MODE)
            if mode == LOCATION_ENTITY and not user_input.get(CONF_LOCATION_ENTITY):
                errors[CONF_LOCATION_ENTITY] = "entity_required"
            else:
                return self._save(user_input, (CONF_LOCATION, CONF_LOCATION_ENTITY))
        current = self._current
        current.setdefault(CONF_LOCATION, _home(self.hass))
        current.setdefault(CONF_FIRE_DISTRICT, FIRE_DISTRICT_NONE)
        schema = self.add_suggested_values_to_schema(_area_schema(self.hass), user_input or current)
        return self.async_show_form(step_id="area", data_schema=schema, errors=errors)

    async def async_step_filters(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Which incidents count."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_AGENCIES):
                errors[CONF_AGENCIES] = "no_agencies"
            elif not user_input.get(CONF_CATEGORIES):
                errors[CONF_CATEGORIES] = "no_categories"
            else:
                return self._save(user_input)
        schema = self.add_suggested_values_to_schema(FILTER_SCHEMA, user_input or self._current)
        return self.async_show_form(step_id="filters", data_schema=schema, errors=errors)

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """How and when to notify."""
        if user_input is not None:
            return self._save(user_input, (CONF_NOTIFY_TARGETS, CONF_QUIET_START, CONF_QUIET_END))
        schema = self.add_suggested_values_to_schema(_notification_schema(self.hass), self._current)
        return self.async_show_form(step_id="notifications", data_schema=schema)
