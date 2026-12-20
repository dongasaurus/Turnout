"""Parse and filter the VicEmergency GeoJSON feed.

This module is plain Python (no Home Assistant imports) so it is easy to test.

Notes on the feed, learnt the hard way by others:
- One endpoint carries several publishers. ``sourceOrg`` says which one:
  VIC/CFA, VIC/SES, VIC/FRV, VIC/DEECA, VIC/ESTA (Triple Zero Victoria calls not
  yet owned by an agency), EMV (the public warning layer) and AU/BOM.
- ``category1`` is the warning level on warnings, but the incident type on
  incidents.
- VICSES sends ``sourceTitle`` as the literal string "Undefined".
- CFA publishes Fire Danger Rating / Total Fire Ban "area products" as
  pseudo-incidents. They are not incidents and must not trigger alerts.
- Geometry is usually a Point, but warnings often use polygons or a
  GeometryCollection.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from .const import (
    AGENCY_CFA,
    AGENCY_EMV,
    AGENCY_ESTA,
    AGENCY_FFMV,
    AGENCY_FRV,
    AGENCY_OTHER,
    AGENCY_SES,
    CATEGORY_FIRE,
    CATEGORY_FLOOD,
    CATEGORY_HAZMAT,
    CATEGORY_MEDICAL,
    CATEGORY_OTHER,
    CATEGORY_RESCUE,
    CATEGORY_STORM,
    FIRE_DISTRICTS,
    VICEMERGENCY_LINK,
    WARNING_ADVICE,
    WARNING_EMERGENCY,
    WARNING_LEVEL_NAMES,
    WARNING_NONE,
    WARNING_WATCH_AND_ACT,
)

MELBOURNE = ZoneInfo("Australia/Melbourne")
EARTH_RADIUS_KM = 6371.0088

KIND_INCIDENT = "incident"
KIND_WARNING = "warning"
KIND_AREA = "area"
KIND_BURN = "burn"
KIND_MET = "met"
KIND_OTHER = "other"

STATUS_ACTIVE = "active"
STATUS_CONTROLLED = "controlled"
STATUS_FINISHED = "finished"
STATUS_RANK = {STATUS_FINISHED: 0, STATUS_CONTROLLED: 1, STATUS_ACTIVE: 2}
UNKNOWN_AUTHOR_CATEGORIES = {CATEGORY_FIRE, CATEGORY_FLOOD, CATEGORY_STORM, CATEGORY_HAZMAT}

Ring = list[tuple[float, float]]  # (lon, lat) pairs


@dataclass(slots=True)
class Incident:
    """One item from the feed, normalised."""

    id: str
    kind: str
    feed_type: str
    agency: str
    source_org: str
    source_feed: str
    category: str
    category1: str
    category2: str
    type_label: str
    title: str
    status: str
    status_bucket: str
    location: str
    latitude: float
    longitude: float
    polygons: list[Ring] = field(default_factory=list)
    created: datetime | None = None
    updated: datetime | None = None
    resources: int | None = None
    size: str = ""
    url: str = ""
    warning_level: int = WARNING_NONE
    action: str = ""
    text: str = ""
    distance_km: float | None = None
    bearing: str | None = None
    demo: bool = False

    @property
    def status_rank(self) -> int:
        """Return a number that grows as the incident gets worse."""
        return STATUS_RANK.get(self.status_bucket, 2)

    @property
    def warning_level_name(self) -> str:
        """Return the Australian Warning System level name."""
        return WARNING_LEVEL_NAMES.get(self.warning_level, "")

    def as_dict(self) -> dict[str, Any]:
        """Return a compact dict for entity attributes and events."""
        data = {
            "id": self.id,
            "kind": self.kind,
            "agency": self.agency,
            "category": self.category,
            "type": self.type_label,
            "title": self.title,
            "status": self.status,
            "location": self.location,
            "latitude": round(self.latitude, 5),
            "longitude": round(self.longitude, 5),
            "distance_km": None if self.distance_km is None else round(self.distance_km, 1),
            "bearing": self.bearing,
            "resources": self.resources,
            "size": self.size or None,
            "warning_level": self.warning_level_name if self.warning_level else None,
            "action": self.action or None,
            "created": self.created.isoformat() if self.created else None,
            "updated": self.updated.isoformat() if self.updated else None,
            "url": self.url,
        }
        if self.demo:
            data["demo"] = True
        return data


@dataclass(slots=True)
class FeedSnapshot:
    """Everything useful from one fetch of the feed."""

    incidents: list[Incident]
    area_products: list[Incident]
    forecasts: list[dict[str, Any]]
    last_updated: datetime | None
    feature_count: int


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _s(value: Any) -> str:
    """Return a tidy string, or empty string for None."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _parse_time(value: Any) -> datetime | None:
    text = _s(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %I:%M:%S %p", "%a, %d %b %Y %H:%M:%S %z"):
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        else:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=MELBOURNE)
    return parsed


def _parse_int(value: Any) -> int | None:
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _agency_code(text: str) -> str | None:
    text = text.upper()
    if "CFA" in text:
        return AGENCY_CFA
    if re.search(r"(^|[^A-Z])SES", text):
        return AGENCY_SES
    if "FRV" in text or "MFB" in text:
        return AGENCY_FRV
    if any(key in text for key in ("DEECA", "DELWP", "FFM")):
        return AGENCY_FFMV
    if "ESTA" in text or "TZV" in text:
        return AGENCY_ESTA
    return None


def agency_for(source_org: str, source_feed: str = "", extra_text: str = "") -> str:
    """Work out which agency published an item. The publisher wins over the feed name."""
    for text in (source_org, source_feed):
        if code := _agency_code(text):
            return code
    org = f"{source_org} {source_feed}".upper()
    # Warnings come from EMV, so look at who wrote them.
    text = extra_text.upper()
    if "COUNTRY FIRE AUTHORITY" in text or re.search(r"\bCFA\b", text):
        return AGENCY_CFA
    if "STATE EMERGENCY SERVICE" in text or re.search(r"\bVIC ?SES\b|\bSES\b", text):
        return AGENCY_SES
    if "FIRE RESCUE VICTORIA" in text or re.search(r"\bFRV\b", text):
        return AGENCY_FRV
    if "FOREST FIRE MANAGEMENT" in text or "DEECA" in text:
        return AGENCY_FFMV
    if "EMV" in org:
        return AGENCY_EMV
    return AGENCY_OTHER


def category_for(*texts: str) -> str:
    """Group an incident type into a broad category."""
    text = " ".join(t for t in texts if t).lower()
    if re.search(r"road (closed|affected)|closure|outage", text):
        return CATEGORY_OTHER
    if re.search(r"flood|water over|riverine|storm surge|tsunami|dam fail|inundat", text):
        return CATEGORY_FLOOD
    if re.search(r"hazmat|hazardous|chemical|gas leak|spill|toxic|asbestos", text):
        return CATEGORY_HAZMAT
    if re.search(r"fire|burn|smoke|alarm|explosion", text):
        return CATEGORY_FIRE
    if re.search(r"tree|building damage|storm|wind|damage|roof|power ?line|landslide|earthquake|weather", text):
        return CATEGORY_STORM
    if re.search(r"rescue|accident|crash|collision|vehicle|trapped|road|rail|aircraft|marine|search|missing", text):
        return CATEGORY_RESCUE
    if re.search(r"medical|emr|cardiac|ambulance|assist", text):
        return CATEGORY_MEDICAL
    return CATEGORY_OTHER


def status_bucket(status: str) -> str:
    """Map a free-text status to active / controlled / finished."""
    text = status.lower().strip()
    if not text:
        return STATUS_ACTIVE
    if "not yet" in text or "escalat" in text:
        return STATUS_ACTIVE
    if any(k in text for k in ("safe", "complete", "closed", "finalised", "finalized", "no longer", "cancel")):
        return STATUS_FINISHED
    if any(k in text for k in ("under control", "contained", "controlled", "patrolled")):
        return STATUS_CONTROLLED
    return STATUS_ACTIVE


def warning_level_for(*texts: str) -> int:
    """Map warning text to an Australian Warning System level (0 = information only)."""
    text = " ".join(t for t in texts if t).lower()
    if "emergency warning" in text or text.startswith("emergency"):
        return WARNING_EMERGENCY
    if "watch and act" in text or "watch & act" in text:
        return WARNING_WATCH_AND_ACT
    if "advice" in text:
        return WARNING_ADVICE
    if any(k in text for k in ("community", "information", "update", "all clear", "notice")):
        return WARNING_NONE
    return WARNING_ADVICE


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


_COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def bearing_label(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Compass point from the first location to the second."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(x, y)) + 360) % 360
    return _COMPASS[int((deg + 11.25) // 22.5) % 16]


def _valid_pair(pair: Any) -> tuple[float, float] | None:
    if not isinstance(pair, (list, tuple)) or len(pair) < 2:
        return None
    try:
        lon, lat = float(pair[0]), float(pair[1])
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lon, lat


def _ring(coords: Any) -> Ring:
    if not isinstance(coords, list):
        return []
    ring = [p for p in (_valid_pair(c) for c in coords) if p]
    return ring if len(ring) >= 3 else []


def parse_geometry(geometry: Any) -> tuple[tuple[float, float] | None, list[Ring]]:
    """Return a label point (lat, lon) and outer polygon rings."""
    point: tuple[float, float] | None = None
    rings: list[Ring] = []

    def walk(geo: Any) -> None:
        nonlocal point
        if not isinstance(geo, dict):
            return
        gtype = geo.get("type")
        coords = geo.get("coordinates")
        if gtype == "Point":
            pair = _valid_pair(coords)
            if pair and point is None:
                point = (pair[1], pair[0])
        elif gtype == "MultiPoint" and isinstance(coords, list):
            for c in coords:
                pair = _valid_pair(c)
                if pair and point is None:
                    point = (pair[1], pair[0])
        elif gtype == "Polygon" and isinstance(coords, list) and coords:
            ring = _ring(coords[0])
            if ring:
                rings.append(ring)
        elif gtype == "MultiPolygon" and isinstance(coords, list):
            for poly in coords:
                if isinstance(poly, list) and poly:
                    ring = _ring(poly[0])
                    if ring:
                        rings.append(ring)
        elif gtype == "GeometryCollection":
            for sub in geo.get("geometries") or []:
                walk(sub)

    walk(geometry)
    if point is None and rings:
        ring = max(rings, key=len)
        point = (sum(p[1] for p in ring) / len(ring), sum(p[0] for p in ring) / len(ring))
    return point, rings


def point_in_ring(lat: float, lon: float, ring: Ring) -> bool:
    """Ray-casting point in polygon test."""
    inside = False
    j = len(ring) - 1
    for i, (xi, yi) in enumerate(ring):
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat):
            x_cross = (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi
            if lon < x_cross:
                inside = not inside
        j = i
    return inside


def _ring_distance_km(lat: float, lon: float, ring: Ring) -> float:
    """Distance from a point to the edge of a ring, in a local flat projection."""
    kx = 111.320 * math.cos(math.radians(lat))
    ky = 110.574
    best = math.inf
    pts = [((plon - lon) * kx, (plat - lat) * ky) for plon, plat in ring]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1], strict=True):
        dx, dy = x2 - x1, y2 - y1
        seg = dx * dx + dy * dy
        t = 0.0 if seg == 0 else max(0.0, min(1.0, -(x1 * dx + y1 * dy) / seg))
        px, py = x1 + t * dx, y1 + t * dy
        best = min(best, math.hypot(px, py))
    return best


def distance_to(incident: Incident, lat: float, lon: float) -> float:
    """Distance from a location to an incident. Zero if inside its area."""
    best = haversine_km(lat, lon, incident.latitude, incident.longitude)
    for ring in incident.polygons:
        if point_in_ring(lat, lon, ring):
            return 0.0
        best = min(best, _ring_distance_km(lat, lon, ring))
    return best


def contains(incident: Incident, lat: float, lon: float) -> bool:
    """Return True if a location is inside an incident's polygons."""
    return any(point_in_ring(lat, lon, ring) for ring in incident.polygons)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def _kind_for(props: dict[str, Any], feed_type: str, source_org: str, source_feed: str, cat1: str, cat2: str) -> str:
    feed_type_l = feed_type.lower()
    source_feed_l = source_feed.lower()
    text = f"{cat1} {cat2}".lower()
    if feed_type_l == "burn-area" or "planned burn" in text or "burn off" in text or source_feed_l.endswith("-burns"):
        return KIND_BURN
    if source_org.upper().startswith("AU/BOM") or source_feed_l.startswith("bom-"):
        return KIND_MET
    if (
        source_feed_l.startswith(("cfa-fdr", "cfa-prepare"))
        or "fire danger rating" in text
        or "fire ban district" in text
        or "total fire ban" in text
    ):
        return KIND_AREA
    if feed_type_l == "warning":
        return KIND_WARNING
    if feed_type_l in ("incident", ""):
        return KIND_INCIDENT
    return KIND_OTHER


def _deep_link(props: dict[str, Any], feed_type: str, item_id: str) -> str:
    path = f"{feed_type or 'incident'}/{item_id}"
    incident_list = props.get("incidentList")
    if feed_type == "warning" and isinstance(incident_list, list) and incident_list:
        first = incident_list[0]
        if isinstance(first, dict) and first.get("id"):
            path = f"incident/{first['id']}/{path}"
    return VICEMERGENCY_LINK.format(path=path)


def parse_feature(feature: Any) -> Incident | None:
    """Turn one GeoJSON feature into an Incident, or None if unusable."""
    if not isinstance(feature, dict):
        return None
    props = feature.get("properties")
    if not isinstance(props, dict):
        return None
    item_id = _s(props.get("id")) or _s(props.get("sourceId"))
    if not item_id:
        return None
    point, rings = parse_geometry(feature.get("geometry"))
    if point is None:
        return None

    feed_type = _s(props.get("feedType")).lower()
    source_org = _s(props.get("sourceOrg"))
    source_feed = _s(props.get("sourceFeed"))
    cat1 = _s(props.get("category1"))
    cat2 = _s(props.get("category2"))
    cap = props.get("cap") if isinstance(props.get("cap"), dict) else {}
    cap_event = _s(cap.get("event"))
    sender = " ".join(
        _s(v) for v in (cap.get("senderName"), cap.get("sender"), props.get("webHeadline"), props.get("sourceTitle"))
    )
    kind = _kind_for(props, feed_type, source_org, source_feed, cat1, cat2)
    agency = agency_for(source_org, source_feed, sender if kind == KIND_WARNING else "")
    location = _s(props.get("location"))
    status = _s(props.get("status"))

    if kind == KIND_WARNING:
        level = warning_level_for(cat1, _s(props.get("sourceTitle")), _s(props.get("name")))
        type_label = cap_event or cat2 or "Warning"
        label = WARNING_LEVEL_NAMES[level] if level else (cat1 or "Community Information")
        title = f"{label}: {type_label}"
        if location:
            title = f"{title} - {location}"
        category = category_for(cap_event, cat2, _s(cap.get("category")))
    else:
        level = WARNING_NONE
        type_label = cat2 if cat2 and cat2.lower() != cat1.lower() else cat1 or "Incident"
        # sourceTitle is unreliable (a road name for CFA, "Undefined" for VICSES),
        # so build the title from what and where.
        title = f"{type_label} - {location}" if location else type_label
        category = category_for(cat1, cat2)

    return Incident(
        id=item_id,
        kind=kind,
        feed_type=feed_type,
        agency=agency,
        source_org=source_org,
        source_feed=source_feed,
        category=category,
        category1=cat1,
        category2=cat2,
        type_label=type_label,
        title=title,
        status=status,
        status_bucket=status_bucket(status),
        location=location,
        latitude=point[0],
        longitude=point[1],
        polygons=rings,
        created=_parse_time(props.get("created")),
        updated=_parse_time(props.get("updated")) or _parse_time(props.get("created")),
        resources=_parse_int(props.get("resources")),
        size=_s(props.get("sizeFmt")) or _s(props.get("size")),
        url=_deep_link(props, feed_type, item_id),
        warning_level=level,
        action=_s(props.get("action")),
        text=_s(props.get("text") or props.get("webBody"))[:500],
    )


def parse_feed(data: Any) -> FeedSnapshot:
    """Parse a whole feed document."""
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        raise ValueError("Feed has no features list")
    incidents: list[Incident] = []
    areas: list[Incident] = []
    seen: set[str] = set()
    for feature in data["features"]:
        item = parse_feature(feature)
        if item is None:
            continue
        key = f"{item.kind}:{item.id}"
        if key in seen:
            continue
        seen.add(key)
        if item.kind == KIND_AREA:
            areas.append(item)
        elif item.kind in (KIND_INCIDENT, KIND_WARNING, KIND_BURN):
            incidents.append(item)

    props = data.get("properties") if isinstance(data.get("properties"), dict) else {}
    conditions = props.get("conditions") if isinstance(props.get("conditions"), dict) else {}
    forecasts = conditions.get("forecasts") if isinstance(conditions.get("forecasts"), list) else []
    return FeedSnapshot(
        incidents=incidents,
        area_products=areas,
        forecasts=[f for f in forecasts if isinstance(f, dict)],
        last_updated=_parse_time(props.get("lastUpdated")),
        feature_count=len(data["features"]),
    )


# ---------------------------------------------------------------------------
# Filtering
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class AlertFilter:
    """What a user wants to hear about."""

    latitude: float
    longitude: float
    radius_km: float
    agencies: Iterable[str]
    categories: Iterable[str] | None = None
    include_warnings: bool = True
    min_warning_level: int = WARNING_ADVICE
    include_controlled: bool = True
    include_finished: bool = False
    include_planned_burns: bool = False

    def matches(self, item: Incident) -> bool:
        """Return True if the item passes every filter except distance."""
        if item.kind == KIND_BURN and not self.include_planned_burns:
            return False
        if item.kind == KIND_WARNING:
            if not self.include_warnings or item.warning_level < self.min_warning_level:
                return False
            # Keep warnings from a chosen agency. Warnings whose author is
            # unknown are kept only for fire, flood, storm and hazmat.
            if item.agency not in set(self.agencies) and not (
                item.agency in (AGENCY_EMV, AGENCY_OTHER) and item.category in UNKNOWN_AUTHOR_CATEGORIES
            ):
                return False
        else:
            if item.agency not in set(self.agencies):
                return False
            if item.status_bucket == STATUS_FINISHED and not self.include_finished:
                return False
            if item.status_bucket == STATUS_CONTROLLED and not self.include_controlled:
                return False
        cats = set(self.categories) if self.categories else None
        if cats is not None and item.category not in cats:
            return False
        return True

    def apply(self, items: Iterable[Incident]) -> list[Incident]:
        """Filter and sort items, setting distance and bearing."""
        out: list[Incident] = []
        for item in items:
            if not self.matches(item):
                continue
            dist = distance_to(item, self.latitude, self.longitude)
            if dist > self.radius_km:
                continue
            item.distance_km = dist
            item.bearing = bearing_label(self.latitude, self.longitude, item.latitude, item.longitude)
            out.append(item)
        out.sort(key=lambda i: (-i.warning_level, i.distance_km or 0.0))
        return out


# ---------------------------------------------------------------------------
# Fire Danger Rating / Total Fire Ban
# ---------------------------------------------------------------------------


def _norm_district(name: str) -> str:
    return re.sub(r"[^a-z]+", "_", name.lower()).strip("_")


def guess_fire_district(lat: float, lon: float) -> str:
    """Suggest the nearest CFA fire weather district."""
    return min(FIRE_DISTRICTS, key=lambda key: haversine_km(lat, lon, FIRE_DISTRICTS[key][1], FIRE_DISTRICTS[key][2]))


def forecast_for_day(forecasts: list[dict[str, Any]], district: str, day: date) -> tuple[str | None, bool | None]:
    """Return (fire danger rating, total fire ban) for a district on a day."""
    for forecast in forecasts:
        when = _parse_time(forecast.get("date"))
        if when is None or when.astimezone(MELBOURNE).date() != day:
            continue
        rating = None
        ban = None
        for key, value in (forecast.get("fdr") or {}).items():
            if _norm_district(str(key)) == district:
                rating = _s(value).upper() or None
        for key, value in (forecast.get("tfb") or {}).items():
            if _norm_district(str(key)) == district:
                ban = parse_tfb(value)
        return rating, ban
    return None, None


def parse_tfb(value: Any) -> bool | None:
    """Interpret a Total Fire Ban value from the feed."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = _s(value).upper()
    if not text:
        return None
    if text.startswith("YES") or "TOTAL FIRE BAN IN FORCE" in text or text in ("Y", "TRUE", "1"):
        return True
    if text.startswith("NO") or text in ("N", "FALSE", "0"):
        return False
    return None


def tfb_area_covers(areas: list[Incident], lat: float, lon: float) -> bool:
    """Return True if a Total Fire Ban area product covers a location."""
    return any("total fire ban" in f"{a.status} {a.category2}".lower() and contains(a, lat, lon) for a in areas)


def melbourne_today(now: datetime | None = None) -> date:
    """Today's date in Victoria."""
    return (now or datetime.now(UTC)).astimezone(MELBOURNE).date()
