"""Sample incidents for designing dashboards. Never notified, never stored."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from .const import (
    AGENCY_CFA,
    AGENCY_ESTA,
    AGENCY_FRV,
    AGENCY_SES,
    CATEGORY_FIRE,
    CATEGORY_FLOOD,
    CATEGORY_RESCUE,
    CATEGORY_STORM,
    WARNING_ADVICE,
    WARNING_LEVEL_NAMES,
    WARNING_NONE,
    WARNING_WATCH_AND_ACT,
)
from .feed import KIND_INCIDENT, KIND_WARNING, Incident, Ring, status_bucket

DEMO_PREFIX = "demo-"

# id, kind, agency, category, cat1, cat2, status, bearing (deg), share of radius,
# resources, size, warning level, action
_SAMPLES = [
    ("cfa-1", KIND_INCIDENT, AGENCY_CFA, CATEGORY_FIRE, "Fire", "Grass Fire", "Going", 45, 0.25, 4, "Small", 0, ""),
    (
        "cfa-2",
        KIND_INCIDENT,
        AGENCY_CFA,
        CATEGORY_FIRE,
        "Fire",
        "Building Fire",
        "Under Control",
        270,
        0.5,
        6,
        "",
        0,
        "",
    ),
    (
        "cfa-3",
        KIND_INCIDENT,
        AGENCY_CFA,
        CATEGORY_RESCUE,
        "Accident / Rescue",
        "Vehicle Accident",
        "Responding",
        120,
        0.4,
        3,
        "",
        0,
        "",
    ),
    (
        "ses-1",
        KIND_INCIDENT,
        AGENCY_SES,
        CATEGORY_STORM,
        "Tree Down",
        "Tree Down",
        "Request For Assistance",
        180,
        0.15,
        1,
        "",
        0,
        "",
    ),
    (
        "ses-2",
        KIND_INCIDENT,
        AGENCY_SES,
        CATEGORY_FLOOD,
        "Flooding",
        "Flooding",
        "Request For Assistance",
        135,
        0.6,
        2,
        "",
        0,
        "",
    ),
    (
        "ses-3",
        KIND_INCIDENT,
        AGENCY_SES,
        CATEGORY_STORM,
        "Building Damage",
        "Building Damage",
        "Complete",
        315,
        0.35,
        0,
        "",
        0,
        "",
    ),
    ("frv-1", KIND_INCIDENT, AGENCY_FRV, CATEGORY_FIRE, "Fire", "Structure Fire", "Going", 0, 0.45, 5, "", 0, ""),
    ("esta-1", KIND_INCIDENT, AGENCY_ESTA, CATEGORY_FIRE, "Fire", "Alarm", "Responding", 90, 0.3, 1, "", 0, ""),
    (
        "warn-1",
        KIND_WARNING,
        AGENCY_CFA,
        CATEGORY_FIRE,
        "Watch and Act",
        "Bushfire",
        "",
        45,
        0.3,
        None,
        "",
        WARNING_WATCH_AND_ACT,
        "Prepare to leave",
    ),
    (
        "warn-2",
        KIND_WARNING,
        AGENCY_SES,
        CATEGORY_FLOOD,
        "Advice",
        "Riverine Flood",
        "",
        135,
        0.7,
        None,
        "",
        WARNING_ADVICE,
        "Stay informed",
    ),
]

_PLACES = {
    "cfa-1": "Demo Rd",
    "cfa-2": "Sample St",
    "cfa-3": "Example Hwy",
    "ses-1": "Test Ave",
    "ses-2": "Pretend Creek",
    "ses-3": "Mock Ct",
    "frv-1": "Practice Pde",
    "esta-1": "Trial Tce",
    "warn-1": "Demo Hills and surrounds",
    "warn-2": "Pretend Creek and nearby low-lying areas",
}


def _move(lat: float, lon: float, bearing_deg: float, km: float) -> tuple[float, float]:
    t = math.radians(bearing_deg)
    return (
        lat + (km * math.cos(t)) / 110.574,
        lon + (km * math.sin(t)) / (111.320 * math.cos(math.radians(lat))),
    )


def _square(lat: float, lon: float, half_km: float) -> Ring:
    ring: Ring = []
    for north, east in ((-1, -1), (-1, 1), (1, 1), (1, -1)):
        plat = lat + north * half_km / 110.574
        plon = lon + east * half_km / (111.320 * math.cos(math.radians(lat)))
        ring.append((plon, plat))
    return ring


def build_demo_incidents(lat: float, lon: float, radius_km: float, now: datetime | None = None) -> list[Incident]:
    """Sample incidents spread across the alert area."""
    now = now or datetime.now(UTC)
    out: list[Incident] = []
    for n, (
        sid,
        kind,
        agency,
        category,
        cat1,
        cat2,
        status,
        bearing,
        share,
        resources,
        size,
        level,
        action,
    ) in enumerate(_SAMPLES):
        plat, plon = _move(lat, lon, bearing, max(0.2, radius_km * share))
        place = _PLACES[sid]
        polygons: list[Ring] = []
        if kind == KIND_WARNING:
            polygons = [_square(plat, plon, max(0.3, radius_km * 0.2))]
            title = f"{WARNING_LEVEL_NAMES[level]}: {cat2} - {place}"
            type_label = cat2
        else:
            type_label = cat2
            title = f"{type_label} - {place}"
        created = now - timedelta(minutes=5 + n * 7)
        out.append(
            Incident(
                id=f"{DEMO_PREFIX}{sid}",
                kind=kind,
                feed_type="warning" if kind == KIND_WARNING else "incident",
                agency=agency,
                source_org="DEMO",
                source_feed="demo",
                category=category,
                category1=cat1,
                category2=cat2,
                type_label=type_label,
                title=f"[DEMO] {title}",
                status=status,
                status_bucket=status_bucket(status),
                location=f"{place} (demo)",
                latitude=plat,
                longitude=plon,
                polygons=polygons,
                created=created,
                updated=created + timedelta(minutes=2),
                resources=resources,
                size=size,
                url="https://emergency.vic.gov.au/respond/",
                warning_level=level if kind == KIND_WARNING else WARNING_NONE,
                action=action,
                text="Sample incident from TurnOut demo mode. Not real.",
                demo=True,
            )
        )
    return out
