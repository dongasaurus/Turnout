"""Tests for feed parsing and filtering (no Home Assistant needed)."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from custom_components.turnout.const import WARNING_WATCH_AND_ACT
from custom_components.turnout.feed import (
    KIND_BURN,
    KIND_WARNING,
    STATUS_ACTIVE,
    STATUS_CONTROLLED,
    STATUS_FINISHED,
    AlertFilter,
    agency_for,
    bearing_label,
    category_for,
    forecast_for_day,
    guess_fire_district,
    haversine_km,
    melbourne_today,
    parse_feed,
    parse_tfb,
    status_bucket,
    tfb_area_covers,
)

from .conftest import HOME_LAT, HOME_LON


def _filter(**kwargs) -> AlertFilter:
    args = {"latitude": HOME_LAT, "longitude": HOME_LON, "radius_km": 20, "agencies": ["cfa", "ses"]}
    args.update(kwargs)
    return AlertFilter(**args)


def test_parse_counts(feed) -> None:
    snap = parse_feed(feed)
    ids = {i.id for i in snap.incidents}
    # Area product, BoM and geometry-less features are not incidents.
    assert "7001" not in ids
    assert "9001" not in ids
    assert "1999" not in ids
    assert {"1001", "2001", "3001", "1002", "1003", "5001", "6001", "8001"} <= ids
    assert [a.id for a in snap.area_products] == ["7001"]
    assert snap.last_updated is not None
    assert snap.feature_count == 11


def test_agency_detection(feed) -> None:
    by_id = {i.id: i for i in parse_feed(feed).incidents}
    assert by_id["1001"].agency == "cfa"
    assert by_id["2001"].agency == "ses"
    assert by_id["3001"].agency == "frv"
    assert by_id["6001"].agency == "ffmv"
    assert by_id["8001"].agency == "esta"
    # Warning authored by CFA, published by EMV.
    assert by_id["5001"].agency == "cfa"
    assert agency_for("EMV", "cop-cap", "Victoria State Emergency Service") == "ses"
    assert agency_for("EMV", "cop-cap", "") == "emv"
    assert agency_for("NSW/RFS", "") == "other"


def test_titles_and_categories(feed) -> None:
    by_id = {i.id: i for i in parse_feed(feed).incidents}
    ses = by_id["2001"]
    assert "Undefined" not in ses.title
    assert ses.title == "Tree Down - Sturt St, Ballarat Central"
    assert ses.category == "storm"
    assert by_id["1001"].category == "fire"
    assert by_id["1001"].type_label == "Grass Fire"
    warning = by_id["5001"]
    assert warning.kind == KIND_WARNING
    assert warning.warning_level == WARNING_WATCH_AND_ACT
    assert warning.title == "Watch and Act: Bushfire - Ballarat and surrounds"
    assert by_id["6001"].kind == KIND_BURN
    assert category_for("Flooding") == "flood"
    assert category_for("Accident / Rescue") == "rescue"
    assert category_for("Hazardous Material") == "hazmat"
    assert category_for("Road Closed") == "other"


@pytest.mark.parametrize(
    ("status", "bucket"),
    [
        ("Going", STATUS_ACTIVE),
        ("Not Yet Under Control", STATUS_ACTIVE),
        ("Request For Assistance", STATUS_ACTIVE),
        ("Responding", STATUS_ACTIVE),
        ("", STATUS_ACTIVE),
        ("Under Control", STATUS_CONTROLLED),
        ("Being Controlled", STATUS_CONTROLLED),
        ("Contained", STATUS_CONTROLLED),
        ("Safe", STATUS_FINISHED),
        ("Complete", STATUS_FINISHED),
    ],
)
def test_status_bucket(status: str, bucket: str) -> None:
    assert status_bucket(status) == bucket


def test_default_filter(feed) -> None:
    matches = _filter().apply(parse_feed(feed).incidents)
    ids = [i.id for i in matches]
    # Warning (covers home) first, then nearest incidents.
    assert ids == ["5001", "2001", "1001"]
    warning = matches[0]
    assert warning.distance_km == 0.0
    ses = matches[1]
    assert ses.distance_km == pytest.approx(3.0, abs=0.1)
    assert ses.bearing == "S"
    cfa = matches[2]
    assert cfa.distance_km == pytest.approx(4.95, abs=0.1)
    assert cfa.bearing == "NE"


def test_filter_options(feed) -> None:
    items = parse_feed(feed).incidents
    only_cfa = [i.id for i in _filter(agencies=["cfa"], include_warnings=False).apply(items)]
    assert only_cfa == ["1001"]
    only_ses = [i.id for i in _filter(agencies=["ses"], include_warnings=False).apply(items)]
    assert only_ses == ["2001"]
    with_finished = {i.id for i in _filter(include_finished=True).apply(items)}
    assert "1003" in with_finished
    with_burns = {i.id for i in _filter(agencies=["cfa", "ses", "ffmv"], include_planned_burns=True).apply(items)}
    assert "6001" in with_burns
    with_extras = {i.id for i in _filter(agencies=["cfa", "ses", "frv", "esta"]).apply(items)}
    assert {"3001", "8001"} <= with_extras
    big = {i.id for i in _filter(radius_km=100).apply(items)}
    assert "1002" in big
    emergency_only = {i.id for i in _filter(min_warning_level=3).apply(items)}
    assert "5001" not in emergency_only
    fire_only = {i.id for i in _filter(categories=["fire"]).apply(items)}
    assert fire_only == {"1001", "5001"}


def test_warning_measured_to_polygon_edge(feed) -> None:
    """A warning whose label point is far away still counts if its area is close."""
    items = parse_feed(feed).incidents
    warning = next(i for i in items if i.id == "5001")
    assert haversine_km(HOME_LAT, HOME_LON, warning.latitude, warning.longitude) > 25
    assert "5001" in {i.id for i in _filter(radius_km=1).apply(items)}


def test_fire_danger_and_tfb(feed) -> None:
    snap = parse_feed(feed)
    today = melbourne_today()
    assert forecast_for_day(snap.forecasts, "central", today) == ("HIGH", False)
    assert forecast_for_day(snap.forecasts, "north_central", today) == ("EXTREME", True)
    assert forecast_for_day(snap.forecasts, "central", date(2000, 1, 1)) == (None, None)
    assert tfb_area_covers(snap.area_products, HOME_LAT, HOME_LON)
    assert not tfb_area_covers(snap.area_products, -34.0, 142.0)
    assert parse_tfb("YES - TOTAL FIRE BAN IN FORCE") is True
    assert parse_tfb("NO - RESTRICTIONS MAY APPLY") is False
    assert parse_tfb(1) is True
    assert parse_tfb("") is None


def test_district_guess() -> None:
    assert guess_fire_district(HOME_LAT, HOME_LON) == "central"  # Ballarat
    assert guess_fire_district(-37.81, 144.96) == "central"  # Melbourne
    assert guess_fire_district(-36.76, 144.28) == "north_central"  # Bendigo
    assert guess_fire_district(-34.19, 142.16) == "mallee"  # Mildura
    assert guess_fire_district(-36.71, 142.20) == "wimmera"  # Horsham
    assert guess_fire_district(-38.38, 142.48) == "south_west"  # Warrnambool
    assert guess_fire_district(-36.38, 145.40) == "northern_country"  # Shepparton
    assert guess_fire_district(-36.12, 146.89) == "north_east"  # Wodonga
    assert guess_fire_district(-38.20, 146.54) == "west_and_south_gippsland"  # Traralgon
    assert guess_fire_district(-37.82, 147.63) == "east_gippsland"  # Bairnsdale


def test_bearing() -> None:
    assert bearing_label(0, 0, 1, 0) == "N"
    assert bearing_label(0, 0, 0, 1) == "E"
    assert bearing_label(0, 0, -1, -1) == "SW"


def test_bad_feed() -> None:
    with pytest.raises(ValueError):
        parse_feed({"nope": 1})
    snap = parse_feed({"features": [None, {"properties": None}, {"properties": {"id": "1"}, "geometry": {}}]})
    assert snap.incidents == []


def test_melbourne_today() -> None:
    # 20:00 UTC on 1 Jan is 07:00 on 2 Jan in Melbourne (daylight time).
    assert melbourne_today(datetime(2026, 1, 1, 20, 0, tzinfo=UTC)) == date(2026, 1, 2)


# ---------------------------------------------------------------------------
# A trimmed snapshot of the real feed (19 Dec 2026), to catch format surprises.
# ---------------------------------------------------------------------------


def _live() -> dict:
    import json
    from pathlib import Path

    return json.loads((Path(__file__).parent / "fixtures" / "live_sample.json").read_text())


def test_live_sample_parses() -> None:
    snap = parse_feed(_live())
    by_id = {i.id: i for i in snap.incidents}
    # Earthquakes are not incidents.
    assert all(i.feed_type != "earthquake" for i in snap.incidents)
    cfa = by_id["ESTA:261216950"]
    assert cfa.agency == "cfa"
    assert cfa.title == "Building Fire - Donnybrook Rd, Mickleham"
    assert cfa.status_bucket == STATUS_ACTIVE
    assert cfa.resources == 4
    assert cfa.url == "https://emergency.vic.gov.au/respond/#!/incident/ESTA:261216950/moreinfo"
    assert cfa.created is not None
    esta = next(i for i in snap.incidents if i.agency == "esta")
    assert esta.category == "hazmat"
    assert esta.status_bucket == STATUS_FINISHED
    # Seven-digit fractional seconds parse.
    deeca = next(i for i in snap.incidents if i.agency == "ffmv" and i.kind != KIND_BURN)
    assert deeca.updated is not None


def test_live_sample_warnings() -> None:
    warnings = [i for i in parse_feed(_live()).incidents if i.kind == KIND_WARNING]
    levels = {i.id: i.warning_level for i in warnings}
    advice = next(i for i in warnings if i.category1 == "Advice" and i.agency == "cfa")
    assert advice.warning_level == 1
    assert advice.title.startswith("Advice: Grass Fire - ")
    community = next(i for i in warnings if i.category1 == "Community Update")
    assert levels[community.id] == 0
    assert community.title.startswith("Community Update: Grass Fire")
    # Information-only notices never pass the filter.
    everywhere = AlertFilter(latitude=-37.0, longitude=144.0, radius_km=2000, agencies=["cfa", "ses"])
    ids = {i.id for i in everywhere.apply(parse_feed(_live()).incidents)}
    assert community.id not in ids
    assert advice.id in ids


def test_live_forecasts() -> None:
    snap = parse_feed(_live())
    rating, ban = forecast_for_day(snap.forecasts, "mallee", date(2026, 12, 20))
    assert rating == "HIGH"
    assert ban is False
