"""Constants for TurnOut."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "turnout"
NAME: Final = "TurnOut"
ATTRIBUTION: Final = "Data provided by VicEmergency (emergency.vic.gov.au)"

# The public VicEmergency GeoJSON feed. The first URL is the current one, the
# second is the long-standing legacy name kept as a fallback.
FEED_URLS: Final = (
    "https://emergency.vic.gov.au/public/events-geojson.json",
    "https://emergency.vic.gov.au/public/osom-geojson.json",
)
VICEMERGENCY_LINK: Final = "https://emergency.vic.gov.au/respond/#!/{path}/moreinfo"

STATIC_URL: Final = "/turnout_static"
THEME_JS_URL: Final = f"{STATIC_URL}/theme/subtle-cyberpunk.js"

# ---------------------------------------------------------------------------
# Config keys
# ---------------------------------------------------------------------------
CONF_LOCATION_MODE: Final = "location_mode"
CONF_LOCATION_ENTITY: Final = "location_entity"
CONF_LOCATION: Final = "location"
CONF_RADIUS_KM: Final = "radius_km"
CONF_AGENCIES: Final = "agencies"
CONF_CATEGORIES: Final = "categories"
CONF_INCLUDE_WARNINGS: Final = "include_warnings"
CONF_MIN_WARNING_LEVEL: Final = "min_warning_level"
CONF_INCLUDE_CONTROLLED: Final = "include_controlled"
CONF_INCLUDE_FINISHED: Final = "include_finished"
CONF_INCLUDE_PLANNED_BURNS: Final = "include_planned_burns"
CONF_FIRE_DISTRICT: Final = "fire_district"
CONF_SCAN_INTERVAL: Final = "scan_interval"

CONF_NOTIFY_TARGETS: Final = "notify_targets"
CONF_NOTIFY_NEW: Final = "notify_new"
CONF_NOTIFY_ESCALATION: Final = "notify_escalation"
CONF_NOTIFY_CLOSED: Final = "notify_closed"
CONF_PERSISTENT: Final = "persistent_notification"
CONF_MAX_PER_UPDATE: Final = "max_per_update"
CONF_QUIET_START: Final = "quiet_start"
CONF_QUIET_END: Final = "quiet_end"
CONF_CRITICAL_WARNINGS: Final = "critical_warnings"

LOCATION_HOME: Final = "home"
LOCATION_CUSTOM: Final = "custom"
LOCATION_ENTITY: Final = "entity"
LOCATION_MODES: Final = [LOCATION_HOME, LOCATION_CUSTOM, LOCATION_ENTITY]

# ---------------------------------------------------------------------------
# Agencies
# ---------------------------------------------------------------------------
AGENCY_CFA: Final = "cfa"
AGENCY_SES: Final = "ses"
AGENCY_FRV: Final = "frv"
AGENCY_FFMV: Final = "ffmv"
AGENCY_ESTA: Final = "esta"
AGENCY_EMV: Final = "emv"
AGENCY_OTHER: Final = "other"

# Agencies a user can pick. CFA and VICSES are the point of the app, the rest
# are optional extras.
SELECTABLE_AGENCIES: Final = [AGENCY_CFA, AGENCY_SES, AGENCY_FRV, AGENCY_FFMV, AGENCY_ESTA]
DEFAULT_AGENCIES: Final = [AGENCY_CFA, AGENCY_SES]

AGENCY_SHORT_NAMES: Final = {
    AGENCY_CFA: "CFA",
    AGENCY_SES: "VICSES",
    AGENCY_FRV: "FRV",
    AGENCY_FFMV: "FFMVic",
    AGENCY_ESTA: "Triple Zero Vic",
    AGENCY_EMV: "EMV",
    AGENCY_OTHER: "Other",
}

# Brand-inspired colours. VICSES: orange and navy blue. CFA: red and white.
# These are close approximations, kept in one place so they are easy to tune.
SES_ORANGE: Final = "#F47B20"
SES_BLUE: Final = "#0B2E6F"
CFA_RED: Final = "#D7282F"
CFA_WHITE: Final = "#FFFFFF"

AGENCY_COLORS: Final = {
    AGENCY_CFA: CFA_RED,
    AGENCY_SES: SES_ORANGE,
    AGENCY_FRV: "#8E1B2B",
    AGENCY_FFMV: "#2E7D32",
    AGENCY_ESTA: "#5B4B9A",
    AGENCY_EMV: "#455A64",
    AGENCY_OTHER: "#607D8B",
}

# ---------------------------------------------------------------------------
# Incident categories
# ---------------------------------------------------------------------------
CATEGORY_FIRE: Final = "fire"
CATEGORY_FLOOD: Final = "flood"
CATEGORY_STORM: Final = "storm"
CATEGORY_RESCUE: Final = "rescue"
CATEGORY_HAZMAT: Final = "hazmat"
CATEGORY_MEDICAL: Final = "medical"
CATEGORY_OTHER: Final = "other"

CATEGORIES: Final = [
    CATEGORY_FIRE,
    CATEGORY_FLOOD,
    CATEGORY_STORM,
    CATEGORY_RESCUE,
    CATEGORY_HAZMAT,
    CATEGORY_MEDICAL,
    CATEGORY_OTHER,
]

CATEGORY_ICONS: Final = {
    CATEGORY_FIRE: "mdi:fire",
    CATEGORY_FLOOD: "mdi:home-flood",
    CATEGORY_STORM: "mdi:weather-lightning-rainy",
    CATEGORY_RESCUE: "mdi:car-emergency",
    CATEGORY_HAZMAT: "mdi:biohazard",
    CATEGORY_MEDICAL: "mdi:medical-bag",
    CATEGORY_OTHER: "mdi:alert-circle",
}
WARNING_ICON: Final = "mdi:alert"

# ---------------------------------------------------------------------------
# Australian Warning System levels
# ---------------------------------------------------------------------------
WARNING_NONE: Final = 0
WARNING_ADVICE: Final = 1
WARNING_WATCH_AND_ACT: Final = 2
WARNING_EMERGENCY: Final = 3

WARNING_LEVEL_NAMES: Final = {
    WARNING_NONE: "None",
    WARNING_ADVICE: "Advice",
    WARNING_WATCH_AND_ACT: "Watch and Act",
    WARNING_EMERGENCY: "Emergency Warning",
}
WARNING_LEVEL_OPTIONS: Final = ["advice", "watch_and_act", "emergency_warning"]
WARNING_LEVEL_FROM_OPTION: Final = {
    "advice": WARNING_ADVICE,
    "watch_and_act": WARNING_WATCH_AND_ACT,
    "emergency_warning": WARNING_EMERGENCY,
}

# ---------------------------------------------------------------------------
# CFA fire weather districts (used for Fire Danger Rating / Total Fire Ban)
# ---------------------------------------------------------------------------
FIRE_DISTRICT_NONE: Final = "none"
# Rough centre points, only used to suggest a default district.
FIRE_DISTRICTS: Final = {
    "mallee": ("Mallee", -35.20, 142.50),
    "wimmera": ("Wimmera", -36.60, 142.00),
    "south_west": ("South West", -38.00, 142.40),
    "northern_country": ("Northern Country", -36.30, 145.30),
    "north_central": ("North Central", -36.80, 144.00),
    "central": ("Central", -37.80, 144.60),
    "north_east": ("North East", -36.60, 146.60),
    "west_and_south_gippsland": ("West and South Gippsland", -38.30, 146.30),
    "east_gippsland": ("East Gippsland", -37.50, 148.00),
}

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_NAME: Final = "Home"
DEFAULT_RADIUS_KM: Final = 20
DEFAULT_SCAN_INTERVAL: Final = 120
MIN_SCAN_INTERVAL: Final = 60
DEFAULT_MAX_PER_UPDATE: Final = 3
DEFAULT_MIN_WARNING_LEVEL: Final = "advice"
UPDATE_TIMEOUT: Final = timedelta(seconds=30)

# Events
EVENT_ALERT: Final = f"{DOMAIN}_alert"
EVENT_TYPE_NEW: Final = "new_incident"
EVENT_TYPE_ESCALATED: Final = "escalated"
EVENT_TYPE_WARNING: Final = "new_warning"
EVENT_TYPE_CLOSED: Final = "closed"
EVENT_TYPES: Final = [EVENT_TYPE_NEW, EVENT_TYPE_ESCALATED, EVENT_TYPE_WARNING, EVENT_TYPE_CLOSED]

SERVICE_TEST_NOTIFICATION: Final = "send_test_notification"
SERVICE_REFRESH: Final = "refresh"

STORAGE_VERSION: Final = 1
