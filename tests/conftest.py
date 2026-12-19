"""Shared test fixtures for TurnOut."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

# Ballarat, Victoria.
HOME_LAT = -37.5622
HOME_LON = 143.8503


def offset(lat: float, lon: float, north_km: float, east_km: float) -> tuple[float, float]:
    """Move a point by km (good enough for tests)."""
    import math

    return lat + north_km / 110.574, lon + east_km / (111.320 * math.cos(math.radians(lat)))


def _pt(north_km: float, east_km: float) -> dict[str, Any]:
    lat, lon = offset(HOME_LAT, HOME_LON, north_km, east_km)
    return {"type": "Point", "coordinates": [lon, lat]}


def _square(half_km: float, north_km: float = 0, east_km: float = 0) -> list[list[float]]:
    pts = []
    for dn, de in ((-1, -1), (-1, 1), (1, 1), (1, -1), (-1, -1)):
        lat, lon = offset(HOME_LAT, HOME_LON, north_km + dn * half_km, east_km + de * half_km)
        pts.append([lon, lat])
    return pts


def _feature(props: dict[str, Any], geometry: dict[str, Any] | None) -> dict[str, Any]:
    return {"type": "Feature", "properties": props, "geometry": geometry}


def make_feed(extra: list[dict[str, Any]] | None = None, now: datetime | None = None) -> dict[str, Any]:
    """A realistic VicEmergency feed around Ballarat."""
    now = now or datetime.now(UTC)
    iso = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    melb_midnight = datetime.combine(now.astimezone(ZoneInfo("Australia/Melbourne")).date(), datetime.min.time())
    forecast_date = (melb_midnight.replace(tzinfo=ZoneInfo("Australia/Melbourne"))).astimezone(UTC)
    features = [
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/CFA",
                "sourceFeed": "cfa-incident",
                "sourceTitle": "",
                "id": "1001",
                "category1": "Fire",
                "category2": "Grass Fire",
                "status": "Going",
                "location": "Smiths Rd, Invermay",
                "created": iso,
                "updated": iso,
                "resources": 3,
                "sizeFmt": "Small",
            },
            _pt(3.5, 3.5),
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/SES",
                "sourceFeed": "ses-incidents",
                "sourceTitle": "Undefined",
                "id": "2001",
                "category1": "Tree Down",
                "category2": "Tree Down",
                "status": "Request For Assistance",
                "location": "Sturt St, Ballarat Central",
                "created": iso,
                "updated": iso,
                "resources": 1,
            },
            _pt(-3, 0),
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/FRV",
                "sourceFeed": "frv-incident",
                "id": "3001",
                "category1": "Fire",
                "category2": "Structure Fire",
                "status": "Going",
                "location": "Ballarat East",
                "created": iso,
                "updated": iso,
            },
            _pt(0, 8),
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/CFA",
                "sourceFeed": "cfa-incident",
                "id": "1002",
                "category1": "Fire",
                "category2": "Bushfire",
                "status": "Not Yet Under Control",
                "location": "Far Away",
                "created": iso,
                "updated": iso,
            },
            _pt(60, 0),
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/CFA",
                "sourceFeed": "cfa-incident",
                "id": "1003",
                "category1": "Fire",
                "category2": "Car Fire",
                "status": "Safe",
                "location": "Wendouree",
                "created": iso,
                "updated": iso,
            },
            _pt(2, -2),
        ),
        _feature(
            {
                "feedType": "warning",
                "sourceOrg": "EMV",
                "sourceFeed": "cop-cap",
                "sourceTitle": "Watch and Act",
                "id": "5001",
                "category1": "Watch and Act",
                "category2": "Fire",
                "status": "Minor",
                "location": "Ballarat and surrounds",
                "action": "Prepare to leave",
                "created": iso,
                "updated": iso,
                "cap": {"event": "Bushfire", "senderName": "Country Fire Authority", "severity": "Severe"},
            },
            {
                "type": "GeometryCollection",
                "geometries": [_pt(30, 0), {"type": "Polygon", "coordinates": [_square(10, 5, 0)]}],
            },
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/DEECA",
                "sourceFeed": "deeca-burns",
                "id": "6001",
                "category1": "Planned Burn",
                "category2": "Planned Burn",
                "status": "Patrolled",
                "location": "Creswick State Forest",
                "created": iso,
                "updated": iso,
            },
            _pt(5, 0),
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/CFA",
                "sourceFeed": "cfa-fdrtfb",
                "id": "7001",
                "category1": "Fire",
                "category2": "Fire Ban District",
                "status": "TOTAL FIRE BAN IN FORCE",
                "location": "Central",
            },
            {"type": "Polygon", "coordinates": [_square(40)]},
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "VIC/ESTA",
                "sourceFeed": "esta-cad-event",
                "id": "8001",
                "category1": "Fire",
                "category2": "Structure Fire",
                "status": "Responding",
                "location": "Alfredton",
                "created": iso,
                "updated": iso,
            },
            _pt(0, -4),
        ),
        _feature(
            {
                "feedType": "incident",
                "sourceOrg": "AU/BOM",
                "sourceFeed": "bom-warnings",
                "id": "9001",
                "category1": "Met",
                "category2": "Weather",
                "status": "",
                "location": "Central",
            },
            _pt(0, 0),
        ),
        _feature({"feedType": "incident", "sourceOrg": "VIC/CFA", "id": "1999"}, None),
    ]
    features.extend(extra or [])
    return {
        "type": "FeatureCollection",
        "properties": {
            "lastUpdated": iso,
            "conditions": {
                "forecasts": [
                    {
                        "date": forecast_date.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                        "fdr": {"Central": "HIGH", "North Central": "EXTREME"},
                        "tfb": {
                            "Central": "NO - RESTRICTIONS MAY APPLY",
                            "North Central": "YES - TOTAL FIRE BAN IN FORCE",
                        },
                    },
                    {
                        "date": (forecast_date + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                        "fdr": {"Central": "MODERATE"},
                        "tfb": {"Central": "NO - RESTRICTIONS MAY APPLY"},
                    },
                ]
            },
        },
        "features": features,
    }


def cfa_incident(item_id: str, north_km: float, east_km: float, status: str = "Going", **props: Any) -> dict[str, Any]:
    """Build one extra CFA incident."""
    base = {
        "feedType": "incident",
        "sourceOrg": "VIC/CFA",
        "sourceFeed": "cfa-incident",
        "id": item_id,
        "category1": "Fire",
        "category2": "Grass Fire",
        "status": status,
        "location": f"Test location {item_id}",
        "resources": 2,
    }
    base.update(props)
    return _feature(base, _pt(north_km, east_km))


@pytest.fixture
def feed() -> dict[str, Any]:
    """Return a sample feed."""
    return make_feed()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request: pytest.FixtureRequest):
    """Enable custom integrations for Home Assistant tests only."""
    if "hass" in request.fixturenames:
        request.getfixturevalue("enable_custom_integrations")
