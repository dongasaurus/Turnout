<p align="center"><img src="assets/turnout_icon_1024.png" width="160" alt="TurnOut icon"></p>

# TurnOut

**VicEmergency alerts for CFA and VICSES volunteers and their families, in Home Assistant.**

TurnOut watches the public VicEmergency feed and tells you about CFA and VICSES incidents near a place you choose. It is built for the people around a volunteer (partners, kids, housemates) who want to know when something is happening nearby.

> [!IMPORTANT]
> TurnOut is a **supplementary source of information only**. It does not replace official volunteer paging, alerting or turnout systems, and must never be relied on for a response. Public feed data can be delayed, incomplete or wrong. In an emergency call Triple Zero (000).
>
> TurnOut is an independent project. It is not affiliated with, or endorsed by, CFA, VICSES, FRV, Triple Zero Victoria or Emergency Management Victoria.

<p align="center"><img src="assets/preview.png" width="720" alt="Sample TurnOut notifications"></p>

## Features

- **CFA, VICSES or both.** Optional extras: FRV, Forest Fire Management Victoria and Triple Zero Victoria calls not yet assigned to an agency.
- **Alert radius** from 1 to 250 km.
- **Where "home" is:** Home Assistant's home location (default), a custom spot on a map (say, the brigade station or SES unit), or a zone, person or device tracker that TurnOut follows.
- **Several areas.** Add TurnOut more than once, for example *Home* and *Brigade*.
- **Coloured notifications.** CFA alerts are red and white, VICSES alerts are orange and navy blue, with an icon for the incident type (fire, flood, storm, rescue, hazmat, medical). Coloured emoji in the title carry the colour to any notify service.
- **Public warnings** (Advice, Watch and Act, Emergency Warning), measured to the edge of the warning area, not just its label point.
- **Smart updates:** new incidents, incidents that get worse (for example *Under Control* back to *Going*), and optionally incidents that are over.
- **Storm-day friendly:** caps notifications per update and rolls the rest into one summary.
- **Quiet hours:** overnight, only Watch and Act and Emergency Warnings get through.
- **Fire Danger Rating** and **Total Fire Ban** sensors for your fire weather district.
- **Map pins** for every incident in your area.
- **Automation hooks:** an event entity and a `turnout_alert` event.

## Data source

TurnOut uses the public **VicEmergency GeoJSON feed** (`emergency.vic.gov.au/public/events-geojson.json`, with the older `osom-geojson.json` as a fallback). It is the best single public source because it combines CFA, VICSES, FRV, Forest Fire Management and Triple Zero Victoria incidents with the state's public warnings, it needs no API key, and it is what the VicEmergency app and website show.

Alternatives considered:

| Source | Why not the default |
| --- | --- |
| CFA incident RSS | CFA only, no VICSES, less detail. |
| Pager or dispatch feeds | Not public. Using them would raise privacy and legal problems. |
| CAP-AU warning feeds | Warnings only, no incidents. Already included in the VicEmergency feed. |

## Install

### HACS (recommended)

1. HACS > three dots > **Custom repositories**.
2. Add `https://github.com/dongasaurus/turnout`, type **Integration**.
3. Install **TurnOut**, then restart Home Assistant.

### Manual

Copy `custom_components/turnout` into your Home Assistant `config/custom_components/` folder and restart.

## Set up

**Settings > Devices & services > Add integration > TurnOut.**

1. Name the area, choose where to measure from, pick a radius and the agencies.
2. If you chose a custom location, drop a pin on the map. If you chose to follow something, pick the zone, person or tracker.
3. Pick who gets notified (choose `mobile_app_...` phones for coloured icons) and check the fire weather district. The district is a best guess from your location.

Everything else is under **Configure**: alert area, what to alert on, and notifications.

Then press **Developer tools > Actions > TurnOut: Send test notification** to see what the alerts look like on each phone.

## Notifications

Phones using the Home Assistant Companion app get:

| | Android | iPhone |
| --- | --- | --- |
| Agency colour | Notification accent colour | Coloured emoji in title |
| Agency badge (coloured icon) | Large icon | Thumbnail |
| Incident type icon | Status bar icon | |
| Per-agency sound and priority | Channels: *TurnOut CFA*, *TurnOut VICSES*, *TurnOut Warnings* | |
| Watch and Act | High priority | Time sensitive |
| Emergency Warning (optional) | *TurnOut Emergency Warnings* channel | Critical alert, breaks through Do Not Disturb |
| Tap | Opens the incident on VicEmergency | Same |
| Buttons | VicEmergency, Map | Same |

Updates to the same incident replace the earlier notification instead of stacking up.

The badge images are served by Home Assistant at `/turnout_static/`. Phones need to reach your Home Assistant (local network, Nabu Casa or your own remote URL) to show them.

## Entities

For an area called *Home*:

| Entity | What it shows |
| --- | --- |
| `sensor.turnout_home_incidents` | Number of matching incidents. Attributes list them, nearest first. |
| `sensor.turnout_home_cfa_incidents` | CFA incidents (one sensor per chosen agency). |
| `sensor.turnout_home_vicses_incidents` | VICSES incidents. |
| `sensor.turnout_home_nearest_incident` | Distance to the closest incident, in km. |
| `sensor.turnout_home_warnings` | Number of public warnings in the area. |
| `sensor.turnout_home_fire_danger_rating_today` | Today's Fire Danger Rating for the district. |
| `binary_sensor.turnout_home_active_incident` | On while an incident that is not yet under control is in the area. |
| `binary_sensor.turnout_home_warning_in_area` | On while a warning covers or is near the area. |
| `binary_sensor.turnout_home_total_fire_ban_today` | On when a Total Fire Ban applies. |
| `switch.turnout_home_notifications` | Pause notifications (sensors keep working). |
| `switch.turnout_home_demo_incidents` | Show sample incidents for designing dashboards. |
| `event.turnout_home_alert` | Fires `new_incident`, `escalated`, `new_warning` and `closed`. |
| `geo_location.*` | One map pin per incident (source `turnout`). |

## Demo incidents

To design your dashboard before a real callout, turn on **Demo incidents** (Settings > Devices & services > TurnOut > your area, or `switch.turnout_home_demo_incidents`).

- Adds sample CFA and VICSES incidents and warnings spread around your alert area, marked `(demo)` with a `demo: true` attribute.
- Your agency, incident type and status filters still apply, so you see what you would really see.
- Demo incidents never send notifications or fire alert events, and work even if the VicEmergency feed is down.
- Demo mode turns itself off when Home Assistant restarts.

To preview notifications instead, use the **Send test notification** action.

## Subtle Cyberpunk theme

An optional look for your dashboards: quiet dark tiles with cut corners, the Chakra Petch font and small touches of neon. It changes appearance only. The font is bundled with TurnOut, so nothing loads from Google or any other site.

1. Add this to `configuration.yaml` (with the File editor or Studio Code Server add-on):
   ```yaml
   frontend:
     themes: !include custom_components/turnout/themes/subtle_cyberpunk.yaml
   ```
   If you already have a `themes:` line such as `!include_dir_merge_named themes`, copy `custom_components/turnout/themes/subtle_cyberpunk.yaml` into that folder instead.
2. Restart Home Assistant.
3. Pick the theme:
   - **One dashboard:** open it, click **✏️**, click the pencil next to the view name, and set **Theme** to **Subtle Cyberpunk**.
   - **Everywhere:** your **Profile > Theme**.

It follows light and dark mode. Colours, font sizes and corner cuts all live in the theme file. TurnOut loads a small script that draws the cut corners; it does nothing while any other theme is in use. Map pins keep their round shape.

## Examples

### Map card

```yaml
type: map
geo_location_sources:
  - turnout
entities:
  - zone.home
hours_to_show: 0
```

### Flash a lamp red for a CFA incident within 5 km

```yaml
alias: TurnOut - CFA incident nearby
triggers:
  - trigger: state
    entity_id: event.turnout_home_alert
conditions:
  - condition: template
    value_template: >
      {{ trigger.to_state.attributes.event_type == 'new_incident'
         and trigger.to_state.attributes.agency == 'cfa'
         and trigger.to_state.attributes.distance_km | float(99) <= 5 }}
actions:
  - action: light.turn_on
    target:
      entity_id: light.kitchen
    data:
      color_name: red
      flash: long
```

### Let the family know the job is wrapping up

Turn on **Notify when an incident is over** under Configure > Notifications. A tick (✅) notification is sent when an incident you were told about is marked safe or complete, or drops off the feed.

## Icons

The app icon combines VICSES navy blue and orange (left) with CFA red and white (right), a beacon light, and an emergency-vehicle chequer band. Notification badges use the same colours. Sources are in `assets/`; to rebuild the PNGs:

```bash
python3 scripts/build_icons.py && node scripts/render_icons.mjs
```

Brand images for Home Assistant are in `custom_components/turnout/brand/`. Newer Home Assistant versions can read these from the integration; for older versions they can be submitted to the [home-assistant/brands](https://github.com/home-assistant/brands) repository.

## Releases

Versions follow [semantic versioning](https://semver.org): fixes bump the last number (0.2.1), new features the middle one (0.3.0), breaking changes the first (1.0.0). When `main` gets a new version in `manifest.json`, the Release workflow runs the tests and publishes a matching `vX.Y.Z` GitHub release automatically, and HACS offers the update.

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest
```

## Ideas for later

- A Lovelace card showing incidents as agency-coloured cards.
- Bureau of Meteorology severe weather and thunderstorm warnings (useful early notice for VICSES).
- A "volunteer is responding" mode, tied to a person entity leaving home towards the station.
- Notification text in other languages.

## Licence

MIT, see [LICENSE](LICENSE).

## Credits

- Incident data: [VicEmergency](https://emergency.vic.gov.au), Emergency Management Victoria.
- Glyphs: [Material Design Icons](https://pictogrammers.com/library/mdi/), Apache License 2.0.
