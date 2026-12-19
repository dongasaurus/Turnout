"""Send TurnOut alerts to phones and other notify services."""

from __future__ import annotations

import logging
from datetime import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import (
    AGENCY_COLORS,
    AGENCY_OTHER,
    AGENCY_SHORT_NAMES,
    CATEGORY_ICONS,
    CATEGORY_OTHER,
    CONF_CRITICAL_WARNINGS,
    CONF_MAX_PER_UPDATE,
    CONF_NOTIFY_CLOSED,
    CONF_NOTIFY_ESCALATION,
    CONF_NOTIFY_NEW,
    CONF_NOTIFY_TARGETS,
    CONF_PERSISTENT,
    CONF_QUIET_END,
    CONF_QUIET_START,
    DEFAULT_MAX_PER_UPDATE,
    EVENT_TYPE_CLOSED,
    EVENT_TYPE_ESCALATED,
    EVENT_TYPE_NEW,
    EVENT_TYPE_WARNING,
    STATIC_URL,
    WARNING_EMERGENCY,
    WARNING_ICON,
    WARNING_LEVEL_NAMES,
    WARNING_WATCH_AND_ACT,
)
from .coordinator import Alert, TurnOutCoordinator

_LOGGER = logging.getLogger(__name__)

# Coloured emoji give an agency colour cue on any notify service, even ones
# that ignore rich data (Telegram, email, etc).
AGENCY_EMOJI = {
    "cfa": "\U0001f534",  # red circle
    "ses": "\U0001f7e0",  # orange circle
    "frv": "\U0001f7e5",  # red square
    "ffmv": "\U0001f7e2",  # green circle
    "esta": "\U0001f7e3",  # purple circle
    "emv": "\u26aa",  # white circle
    "other": "\u26aa",
}
WARNING_EMOJI = "\u26a0\ufe0f"
ESCALATED_EMOJI = "\u23eb"
CLOSED_EMOJI = "\u2705"

WARNING_LEVEL_BY_NAME = {name: level for level, name in WARNING_LEVEL_NAMES.items()}

BADGE_AGENCIES = {"cfa", "ses", "frv", "ffmv", "esta", "other"}


def badge_path(agency: str, category: str, warning: bool = False) -> str:
    """Return the relative URL of a coloured notification badge."""
    agency = agency if agency in BADGE_AGENCIES else AGENCY_OTHER
    if warning:
        return f"{STATIC_URL}/badge_{agency}_warning.png"
    category = category if category in CATEGORY_ICONS else CATEGORY_OTHER
    return f"{STATIC_URL}/badge_{agency}_{category}.png"


def _warning_level(info: dict[str, Any]) -> int:
    return WARNING_LEVEL_BY_NAME.get(info.get("warning_level") or "", 0)


def _distance_text(info: dict[str, Any], place: str) -> str:
    dist = info.get("distance_km")
    if dist is None:
        return ""
    if dist < 0.5:
        return f"At {place}" if info.get("kind") != "warning" else f"Includes {place}"
    bearing = info.get("bearing") or ""
    return f"{dist:.1f} km {bearing} of {place}".replace("  ", " ")


def build_message(alert: Alert, place: str) -> tuple[str, str]:
    """Return (title, message) for an alert."""
    info = alert.incident
    agency = info.get("agency") or AGENCY_OTHER
    agency_name = AGENCY_SHORT_NAMES.get(agency, agency.upper())
    emoji = AGENCY_EMOJI.get(agency, AGENCY_EMOJI["other"])
    kind_type = info.get("type") or "Incident"
    status = info.get("status") or ""
    location = info.get("location") or ""
    lines: list[str] = []

    if info.get("kind") == "warning":
        level = info.get("warning_level") or "Warning"
        prefix = ESCALATED_EMOJI if alert.event_type == EVENT_TYPE_ESCALATED else WARNING_EMOJI
        title = f"{prefix} {level}: {kind_type}"
        if alert.event_type == EVENT_TYPE_CLOSED:
            title = f"{CLOSED_EMOJI} Warning ended: {kind_type}"
        if location:
            lines.append(location)
        if info.get("action") and alert.event_type != EVENT_TYPE_CLOSED:
            lines.append(str(info["action"]))
    else:
        if alert.event_type == EVENT_TYPE_ESCALATED:
            title = f"{ESCALATED_EMOJI}{emoji} {agency_name}: {kind_type} now {status}"
        elif alert.event_type == EVENT_TYPE_CLOSED:
            title = f"{CLOSED_EMOJI}{emoji} {agency_name}: {kind_type} {status.lower() or 'closed'}"
        else:
            title = f"{emoji} {agency_name}: {kind_type}"
            if status:
                title = f"{title} ({status})"
        if location:
            lines.append(location)

    where = _distance_text(info, place)
    if where:
        lines.append(where)
    extras: list[str] = []
    if info.get("resources") and alert.event_type != EVENT_TYPE_CLOSED:
        count = int(info["resources"])
        extras.append(f"{count} resource{'s' if count != 1 else ''}")
    if info.get("size") and info.get("category") == "fire":
        extras.append(str(info["size"]))
    if alert.previous_status and alert.event_type == EVENT_TYPE_ESCALATED:
        extras.append(f"was {alert.previous_status}")
    if extras:
        lines.append(", ".join(extras))
    return title, "\n".join(lines) or kind_type


def build_mobile_data(alert: Alert, tag: str, critical_warnings: bool) -> dict[str, Any]:
    """Rich data for the Home Assistant Companion app (Android and iOS)."""
    info = alert.incident
    agency = info.get("agency") or AGENCY_OTHER
    category = info.get("category") or CATEGORY_OTHER
    is_warning = info.get("kind") == "warning"
    level = _warning_level(info)
    url = info.get("url") or "https://emergency.vic.gov.au/respond/"
    badge = badge_path(agency, category, is_warning)
    lat, lon = info.get("latitude"), info.get("longitude")
    agency_name = AGENCY_SHORT_NAMES.get(agency, agency.upper())

    data: dict[str, Any] = {
        "tag": tag,
        "group": f"turnout-{'warning' if is_warning else agency}",
        # Android: one channel per agency, so sounds can be set per agency.
        "channel": "TurnOut Warnings" if is_warning else f"TurnOut {agency_name}",
        "importance": "high",
        "priority": "high",
        "color": AGENCY_COLORS.get(agency, AGENCY_COLORS[AGENCY_OTHER]),
        "notification_icon": WARNING_ICON if is_warning else CATEGORY_ICONS.get(category, CATEGORY_ICONS["other"]),
        "icon_url": badge,
        "clickAction": url,
        "url": url,
        "attachment": {"url": badge, "content-type": "png", "hide-thumbnail": False},
        "actions": [{"action": "URI", "title": "VicEmergency", "uri": url}],
    }
    if lat is not None and lon is not None:
        data["actions"].append(
            {"action": "URI", "title": "Map", "uri": f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"}
        )
    if alert.event_type == EVENT_TYPE_CLOSED:
        data["importance"] = "default"
        data["priority"] = "default"
        data["push"] = {"interruption-level": "passive"}
    elif is_warning and level >= WARNING_EMERGENCY and critical_warnings:
        data["channel"] = "TurnOut Emergency Warnings"
        data["ttl"] = 0
        data["push"] = {"interruption-level": "critical", "sound": {"name": "default", "critical": 1, "volume": 1.0}}
    elif is_warning and level >= WARNING_WATCH_AND_ACT:
        data["ttl"] = 0
        data["push"] = {"interruption-level": "time-sensitive"}
    else:
        data["push"] = {"interruption-level": "active"}
    return data


def _parse_time(value: Any) -> time | None:
    if not value:
        return None
    try:
        return time.fromisoformat(str(value))
    except ValueError:
        return None


def in_quiet_hours(now: time, start: time | None, end: time | None) -> bool:
    """Return True if now is inside the quiet window (which may wrap midnight)."""
    if start is None or end is None or start == end:
        return False
    if start < end:
        return start <= now < end
    return now >= start or now < end


def _priority(alert: Alert) -> tuple[int, float]:
    info = alert.incident
    level = _warning_level(info)
    order = {EVENT_TYPE_WARNING: 0, EVENT_TYPE_ESCALATED: 1, EVENT_TYPE_NEW: 2, EVENT_TYPE_CLOSED: 3}
    return (-level * 10 + order.get(alert.event_type, 4), float(info.get("distance_km") or 0))


class Notifier:
    """Turns coordinator alerts into notifications."""

    def __init__(self, hass: HomeAssistant, coordinator: TurnOutCoordinator) -> None:
        """Set up the notifier."""
        self.hass = hass
        self.coordinator = coordinator

    @property
    def _config(self) -> dict[str, Any]:
        return self.coordinator.config

    def _wanted(self, alert: Alert) -> bool:
        cfg = self._config
        if alert.event_type in (EVENT_TYPE_NEW, EVENT_TYPE_WARNING):
            return cfg.get(CONF_NOTIFY_NEW, True)
        if alert.event_type == EVENT_TYPE_ESCALATED:
            return cfg.get(CONF_NOTIFY_ESCALATION, True)
        if alert.event_type == EVENT_TYPE_CLOSED:
            return cfg.get(CONF_NOTIFY_CLOSED, False)
        return False

    async def async_handle_alerts(self, alerts: list[Alert]) -> None:
        """Send notifications for a batch of alerts."""
        if not self.coordinator.notifications_enabled:
            return
        wanted = [a for a in alerts if self._wanted(a)]
        quiet = in_quiet_hours(
            dt_util.now().time(),
            _parse_time(self._config.get(CONF_QUIET_START)),
            _parse_time(self._config.get(CONF_QUIET_END)),
        )
        if quiet:
            wanted = [a for a in wanted if _warning_level(a.incident) >= WARNING_WATCH_AND_ACT]
        if not wanted:
            return
        wanted.sort(key=_priority)
        limit = max(1, int(self._config.get(CONF_MAX_PER_UPDATE, DEFAULT_MAX_PER_UPDATE)))
        for alert in wanted[:limit]:
            await self.async_send_alert(alert)
        rest = wanted[limit:]
        if rest:
            await self._async_send_summary(rest)

    async def async_send_alert(self, alert: Alert, test: bool = False) -> None:
        """Send one alert to every target."""
        place = self.coordinator.place_name
        title, message = build_message(alert, place)
        if test:
            title = f"[TEST] {title}"
        entry_id = self.coordinator.config_entry.entry_id
        tag = f"turnout-{entry_id[-6:]}-{alert.incident.get('id', 'x')}"
        data = build_mobile_data(alert, tag, bool(self._config.get(CONF_CRITICAL_WARNINGS, False)))
        await self._async_deliver(title, message, data, tag)

    async def _async_send_summary(self, alerts: list[Alert]) -> None:
        place = self.coordinator.place_name
        emoji = "".join(sorted({AGENCY_EMOJI.get(a.incident.get("agency", "other"), "") for a in alerts}))
        title = f"{emoji} {len(alerts)} more alerts near {place}"
        lines = []
        for alert in alerts[:8]:
            info = alert.incident
            agency = AGENCY_SHORT_NAMES.get(info.get("agency", "other"), "")
            dist = info.get("distance_km")
            dist_text = f" ({dist:.0f} km)" if isinstance(dist, (int, float)) else ""
            lines.append(f"{agency} {info.get('type', '')}, {info.get('location', '')}{dist_text}".strip())
        if len(alerts) > 8:
            lines.append(f"and {len(alerts) - 8} more")
        tag = f"turnout-{self.coordinator.config_entry.entry_id[-6:]}-summary"
        data = {
            "tag": tag,
            "group": "turnout-summary",
            "channel": "TurnOut Summary",
            "color": AGENCY_COLORS["ses"] if "ses" in emoji else AGENCY_COLORS["cfa"],
            "notification_icon": "mdi:bell-alert",
            "icon_url": f"{STATIC_URL}/turnout_icon.png",
            "clickAction": "https://emergency.vic.gov.au/respond/",
            "url": "https://emergency.vic.gov.au/respond/",
        }
        await self._async_deliver(title, "\n".join(lines), data, tag)

    async def _async_deliver(self, title: str, message: str, data: dict[str, Any], tag: str) -> None:
        targets: list[str] = list(self._config.get(CONF_NOTIFY_TARGETS) or [])
        for target in targets:
            service = target.removeprefix("notify.")
            if not self.hass.services.has_service("notify", service):
                _LOGGER.warning("TurnOut: notify.%s does not exist, skipping", service)
                continue
            payload: dict[str, Any] = {"title": title, "message": message}
            if service.startswith("mobile_app_"):
                payload["data"] = data
            try:
                await self.hass.services.async_call("notify", service, payload, blocking=False)
            except Exception:  # noqa: BLE001 - keep going for the other targets
                _LOGGER.exception("TurnOut: sending to notify.%s failed", service)
        if self._config.get(CONF_PERSISTENT, False):
            persistent_notification.async_create(
                self.hass, message.replace("\n", "  \n"), title=title, notification_id=slugify(tag)
            )

    async def async_send_test(self) -> None:
        """Send sample notifications so users can preview them."""
        lat, lon = self.coordinator.resolve_location()
        samples = [
            Alert(
                EVENT_TYPE_NEW,
                {
                    "id": "test-cfa",
                    "kind": "incident",
                    "agency": "cfa",
                    "category": "fire",
                    "type": "Grass Fire",
                    "status": "Going",
                    "location": "Sample Rd, Example",
                    "latitude": lat + 0.03,
                    "longitude": lon + 0.02,
                    "distance_km": 3.8,
                    "bearing": "NE",
                    "resources": 3,
                    "url": "https://emergency.vic.gov.au/respond/",
                },
            ),
            Alert(
                EVENT_TYPE_NEW,
                {
                    "id": "test-ses",
                    "kind": "incident",
                    "agency": "ses",
                    "category": "storm",
                    "type": "Tree Down",
                    "status": "Request For Assistance",
                    "location": "Sample St, Example",
                    "latitude": lat - 0.02,
                    "longitude": lon - 0.01,
                    "distance_km": 2.1,
                    "bearing": "SW",
                    "resources": 1,
                    "url": "https://emergency.vic.gov.au/respond/",
                },
            ),
        ]
        for alert in samples:
            await self.async_send_alert(alert, test=True)
