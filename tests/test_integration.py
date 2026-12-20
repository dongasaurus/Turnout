"""Home Assistant tests: config flow, setup, entities and notifications."""

from __future__ import annotations

from copy import deepcopy
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events, async_mock_service

from custom_components.turnout.const import (
    CFA_RED,
    CONF_AGENCIES,
    CONF_FIRE_DISTRICT,
    CONF_INCLUDE_WARNINGS,
    CONF_LOCATION,
    CONF_LOCATION_ENTITY,
    CONF_LOCATION_MODE,
    CONF_MAX_PER_UPDATE,
    CONF_NOTIFY_CLOSED,
    CONF_NOTIFY_TARGETS,
    CONF_RADIUS_KM,
    DOMAIN,
    EVENT_ALERT,
    SES_ORANGE,
)

from .conftest import HOME_LAT, HOME_LON, cfa_incident, make_feed

PHONE = "mobile_app_test_phone"


class FakeFeed:
    """Stands in for the VicEmergency server."""

    def __init__(self) -> None:
        self.data = make_feed()
        self.fail = False

    async def fetch(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        if self.fail:
            from custom_components.turnout.api import FeedError

            raise FeedError("boom")
        return deepcopy(self.data)


@pytest.fixture
def fake_feed():
    """Patch the feed client and turn off the shared cache."""
    fake = FakeFeed()
    with (
        patch("custom_components.turnout.api.VicEmergencyClient.async_fetch", side_effect=fake.fetch),
        patch("custom_components.turnout.coordinator.FEED_CACHE_SECONDS", 0),
    ):
        yield fake


@pytest.fixture
async def victoria(hass: HomeAssistant) -> None:
    """Put Home Assistant's home in Ballarat."""
    hass.config.latitude = HOME_LAT
    hass.config.longitude = HOME_LON
    await hass.config.async_set_time_zone("Australia/Melbourne")


def _entry(**overrides: Any) -> MockConfigEntry:
    data = {
        "name": "Home",
        CONF_LOCATION_MODE: "home",
        CONF_RADIUS_KM: 20,
        CONF_AGENCIES: ["cfa", "ses"],
        CONF_INCLUDE_WARNINGS: True,
        CONF_NOTIFY_TARGETS: [PHONE],
        CONF_FIRE_DISTRICT: "central",
    }
    data.update(overrides)
    return MockConfigEntry(domain=DOMAIN, title="Home", data=data)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _refresh(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_config_flow_home(hass: HomeAssistant, victoria, fake_feed) -> None:
    """The default flow uses Home Assistant's home location."""
    async_mock_service(hass, "notify", PHONE)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Home",
            CONF_LOCATION_MODE: "home",
            CONF_RADIUS_KM: 15.0,
            CONF_AGENCIES: [],
            CONF_INCLUDE_WARNINGS: True,
        },
    )
    assert result["errors"] == {CONF_AGENCIES: "no_agencies"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Home",
            CONF_LOCATION_MODE: "home",
            CONF_RADIUS_KM: 15.0,
            CONF_AGENCIES: ["cfa"],
            CONF_INCLUDE_WARNINGS: True,
        },
    )
    assert result["step_id"] == "notifications"
    schema_keys = {str(k): k for k in result["data_schema"].schema}
    assert schema_keys[CONF_FIRE_DISTRICT].default() == "central"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NOTIFY_TARGETS: [PHONE], CONF_FIRE_DISTRICT: "central"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home"
    assert result["data"][CONF_RADIUS_KM] == 15
    assert isinstance(result["data"][CONF_RADIUS_KM], int)
    assert result["data"][CONF_AGENCIES] == ["cfa"]
    await hass.async_block_till_done()
    assert hass.states.get("sensor.turnout_home_cfa_incidents").state == "1"


async def test_config_flow_custom_and_entity(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Custom map location and entity-following flows."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Brigade",
            CONF_LOCATION_MODE: "custom",
            CONF_RADIUS_KM: 10,
            CONF_AGENCIES: ["cfa"],
            CONF_INCLUDE_WARNINGS: False,
        },
    )
    assert result["step_id"] == "custom_location"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_LOCATION: {"latitude": -36.76, "longitude": 144.28}}
    )
    assert result["step_id"] == "notifications"
    schema_keys = {str(k): k for k in result["data_schema"].schema}
    assert schema_keys[CONF_FIRE_DISTRICT].default() == "north_central"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_FIRE_DISTRICT: "north_central"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_LOCATION] == {"latitude": -36.76, "longitude": 144.28}

    hass.states.async_set("zone.ses_unit", "0", {"latitude": HOME_LAT, "longitude": HOME_LON, "radius": 100})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "SES unit",
            CONF_LOCATION_MODE: "entity",
            CONF_RADIUS_KM: 10,
            CONF_AGENCIES: ["ses"],
            CONF_INCLUDE_WARNINGS: True,
        },
    )
    assert result["step_id"] == "entity_location"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_LOCATION_ENTITY: "zone.ses_unit"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_FIRE_DISTRICT: "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.turnout_ses_unit_vicses_incidents").state == "1"
    # The Brigade area in Bendigo has nothing nearby.
    assert hass.states.get("sensor.turnout_brigade_incidents").state == "0"


async def test_entities(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Sensors, binary sensors and map pins reflect the feed."""
    calls = async_mock_service(hass, "notify", PHONE)
    entry = _entry()
    await _setup(hass, entry)

    incidents = hass.states.get("sensor.turnout_home_incidents")
    assert incidents.state == "2"
    assert [i["id"] for i in incidents.attributes["incidents"]] == ["2001", "1001"]
    assert incidents.attributes["by_agency"] == {"CFA": 1, "VICSES": 1}
    assert hass.states.get("sensor.turnout_home_cfa_incidents").state == "1"
    assert hass.states.get("sensor.turnout_home_vicses_incidents").state == "1"
    assert float(hass.states.get("sensor.turnout_home_nearest_incident").state) == pytest.approx(3.0, abs=0.1)
    assert hass.states.get("sensor.turnout_home_warnings").state == "1"
    assert hass.states.get("sensor.turnout_home_fire_danger_rating_today").state == "High"
    assert hass.states.get("binary_sensor.turnout_home_active_incident").state == "on"
    assert hass.states.get("binary_sensor.turnout_home_warning_in_area").state == "on"
    # The district forecast says no ban, but a TFB area covers home, so on.
    assert hass.states.get("binary_sensor.turnout_home_total_fire_ban_today").state == "on"
    assert hass.states.get("switch.turnout_home_notifications").state == "on"

    pins = hass.states.async_all("geo_location")
    assert len(pins) == 3
    names = sorted(p.name for p in pins)
    assert "CFA Grass Fire - Smiths Rd, Invermay" in names
    assert all(p.attributes["source"] == DOMAIN for p in pins)

    # First load is a baseline: nothing is sent.
    assert calls == []


async def test_new_incident_notifies(hass: HomeAssistant, victoria, fake_feed) -> None:
    """A new CFA incident sends a coloured notification and fires events."""
    calls = async_mock_service(hass, "notify", PHONE)
    events = async_capture_events(hass, EVENT_ALERT)
    entry = _entry()
    await _setup(hass, entry)

    fake_feed.data["features"].append(cfa_incident("1500", 1, 1))
    await _refresh(hass, entry)

    assert len(calls) == 1
    call = calls[0].data
    assert call["title"] == "\U0001f534 CFA: Grass Fire (Going)"
    assert "Test location 1500" in call["message"]
    assert "km NE of Home" in call["message"]
    assert call["data"]["color"] == CFA_RED
    assert call["data"]["icon_url"] == "/turnout_static/badge_cfa_fire.png"
    assert call["data"]["notification_icon"] == "mdi:fire"
    assert call["data"]["channel"] == "TurnOut CFA"
    assert call["data"]["clickAction"].startswith("https://emergency.vic.gov.au/respond/#!/incident/1500")
    assert len(events) == 1
    assert events[0].data["event_type"] == "new_incident"
    assert events[0].data["id"] == "1500"
    event_state = hass.states.get("event.turnout_home_alert")
    assert event_state.attributes["event_type"] == "new_incident"
    assert len(hass.states.async_all("geo_location")) == 4

    # Same feed again: nothing new.
    await _refresh(hass, entry)
    assert len(calls) == 1


async def test_ses_notification_colours(hass: HomeAssistant, victoria, fake_feed) -> None:
    """VICSES alerts use orange."""
    calls = async_mock_service(hass, "notify", PHONE)
    entry = _entry()
    await _setup(hass, entry)
    fake_feed.data["features"].append(
        cfa_incident(
            "2500",
            -1,
            0,
            status="Request For Assistance",
            sourceOrg="VIC/SES",
            category1="Flooding",
            category2="Flooding",
        )
    )
    await _refresh(hass, entry)
    assert len(calls) == 1
    assert calls[0].data["title"].startswith("\U0001f7e0 VICSES: Flooding")
    assert calls[0].data["data"]["color"] == SES_ORANGE
    assert calls[0].data["data"]["icon_url"] == "/turnout_static/badge_ses_flood.png"


async def test_escalation_and_closed(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Status getting worse, and incidents ending, are reported."""
    calls = async_mock_service(hass, "notify", PHONE)
    entry = _entry(**{CONF_NOTIFY_CLOSED: True})
    fake_feed.data["features"].append(cfa_incident("1600", 1, 0, status="Under Control"))
    await _setup(hass, entry)

    fake_feed.data["features"][-1]["properties"]["status"] = "Going"
    await _refresh(hass, entry)
    assert len(calls) == 1
    assert "now Going" in calls[0].data["title"]
    assert "was Under Control" in calls[0].data["message"]

    fake_feed.data["features"][-1]["properties"]["status"] = "Safe"
    await _refresh(hass, entry)
    assert len(calls) == 2
    assert calls[1].data["title"].startswith("\u2705")

    # An incident that disappears is closed after two missed updates.
    fake_feed.data["features"] = [f for f in fake_feed.data["features"] if f["properties"].get("id") != "1001"]
    await _refresh(hass, entry)
    assert len(calls) == 2
    await _refresh(hass, entry)
    assert len(calls) == 3
    assert "no longer listed" in calls[2].data["title"]


async def test_summary_and_mute(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Too many alerts are grouped, and the switch mutes them."""
    calls = async_mock_service(hass, "notify", PHONE)
    entry = _entry(**{CONF_MAX_PER_UPDATE: 2})
    await _setup(hass, entry)

    for n in range(5):
        fake_feed.data["features"].append(cfa_incident(f"17{n}", 1 + n, 0))
    await _refresh(hass, entry)
    assert len(calls) == 3
    assert "3 more alerts near Home" in calls[2].data["title"]

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.turnout_home_notifications"}, blocking=True
    )
    fake_feed.data["features"].append(cfa_incident("1800", 2, 2))
    await _refresh(hass, entry)
    assert len(calls) == 3
    # Sensors still update while muted.
    assert hass.states.get("sensor.turnout_home_cfa_incidents").state == "7"


async def test_test_service_and_failure(hass: HomeAssistant, victoria, fake_feed) -> None:
    """The test service sends samples; a feed failure marks entities unavailable."""
    calls = async_mock_service(hass, "notify", PHONE)
    entry = _entry()
    await _setup(hass, entry)
    await hass.services.async_call(DOMAIN, "send_test_notification", {}, blocking=True)
    await hass.async_block_till_done()
    assert len(calls) == 2
    assert calls[0].data["title"].startswith("[TEST]")
    assert calls[1].data["data"]["color"] == SES_ORANGE

    fake_feed.fail = True
    await _refresh(hass, entry)
    assert hass.states.get("sensor.turnout_home_incidents").state == "unavailable"


async def test_options_flow(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Options menu changes filters and re-baselines without spamming."""
    calls = async_mock_service(hass, "notify", PHONE)
    entry = _entry()
    await _setup(hass, entry)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "filters"})
    assert result["step_id"] == "filters"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_AGENCIES: ["cfa", "ses", "frv"],
            "categories": ["fire", "storm", "flood", "rescue", "hazmat", "medical", "other"],
            CONF_INCLUDE_WARNINGS: True,
            "min_warning_level": "advice",
            "include_controlled": True,
            "include_finished": False,
            "include_planned_burns": False,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.turnout_home_incidents").state == "3"
    assert hass.states.get("sensor.turnout_home_frv_incidents").state == "1"
    assert calls == []

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "notifications"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "notify_new": True,
            "notify_escalation": True,
            "notify_closed": False,
            "critical_warnings": True,
            "max_per_update": 4.0,
            "persistent_notification": True,
            "scan_interval": 90.0,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_NOTIFY_TARGETS] == []
    assert entry.options["scan_interval"] == 90

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "area"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_LOCATION_MODE: "entity", CONF_RADIUS_KM: 5, CONF_FIRE_DISTRICT: "central"}
    )
    assert result["errors"] == {CONF_LOCATION_ENTITY: "entity_required"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_LOCATION_MODE: "home", CONF_RADIUS_KM: 3.0, CONF_FIRE_DISTRICT: "none"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.turnout_home_incidents").state == "0"
    assert hass.states.get("binary_sensor.turnout_home_warning_in_area").state == "on"


async def test_unload(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Entries unload cleanly."""
    entry = _entry()
    await _setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.async_all("geo_location") == []


async def test_demo_mode(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Demo incidents fill sensors and the map, but never notify or persist."""
    calls = async_mock_service(hass, "notify", PHONE)
    events = async_capture_events(hass, EVENT_ALERT)
    entry = _entry()
    await _setup(hass, entry)
    assert hass.states.get("switch.turnout_home_demo_incidents").state == "off"
    real_pins = len(hass.states.async_all("geo_location"))

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.turnout_home_demo_incidents"}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("switch.turnout_home_demo_incidents").state == "on"
    incidents = hass.states.get("sensor.turnout_home_incidents")
    # Real: 1 CFA + 1 VICSES. Demo adds 3 CFA + 2 active/controlled VICSES (complete one hidden).
    assert incidents.state == "7"
    assert incidents.attributes["demo_mode"] is True
    demo = [i for i in incidents.attributes["incidents"] if i.get("demo")]
    assert len(demo) == 5
    assert all(i["distance_km"] <= 20 for i in demo)
    assert hass.states.get("sensor.turnout_home_cfa_incidents").state == "4"
    assert hass.states.get("sensor.turnout_home_warnings").state == "3"
    assert len(hass.states.async_all("geo_location")) == real_pins + 7
    assert calls == []
    assert events == []

    # Still no alerts on later updates, and nothing demo is stored.
    await _refresh(hass, entry)
    assert calls == []
    assert not any(k.split(":", 1)[1].startswith("demo-") for k in entry.runtime_data._state)

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.turnout_home_demo_incidents"}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.turnout_home_incidents").state == "2"
    assert len(hass.states.async_all("geo_location")) == real_pins
    assert calls == []


async def test_demo_mode_works_offline(hass: HomeAssistant, victoria, fake_feed) -> None:
    """Demo mode keeps working if the feed is down."""
    entry = _entry(**{CONF_AGENCIES: ["ses"]})
    await _setup(hass, entry)
    fake_feed.fail = True
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.turnout_home_demo_incidents"}, blocking=True
    )
    await hass.async_block_till_done()
    # Only VICSES demo incidents, as only VICSES is selected.
    assert hass.states.get("sensor.turnout_home_incidents").state == "2"
    assert hass.states.get("sensor.turnout_home_vicses_incidents").state == "2"
