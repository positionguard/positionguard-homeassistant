# PositionGuard — Home Assistant Integration

Privacy-first family location for Home Assistant. PositionGuard exposes
your family group's presence as native `device_tracker` and
`binary_sensor` entities, at the level of places — home, school,
grandma's house — instead of exact coordinates.

Built for Home Assistant users who want reliable family presence
detection without handing their family's location data to third-party
services.

![PositionGuard family dashboard](docs/images/dashboard-hero.png)

---

## What's different about this

- **Places, not coordinates.** PositionGuard reports presence as "at
  this place" or "not at this place" — never exact GPS coordinates.
  Your dashboard shows where family members are *grouped*, not where
  they stand.
- **One install per person.** Family members install the PositionGuard
  app on their phone once. They don't need a Home Assistant account, the
  HA Companion app, or any HA configuration on their device.
- **Works around iOS Private Wi-Fi Address rotation.** Position is
  reported by the phone, not detected by the router. Family members'
  iPhones report reliably regardless of MAC randomization.
- **Privacy-first by design.** No data sale, no ads, no third-party
  trackers. Sharing can be paused per-person at any time.

---

## What this integration provides

When configured, the integration exposes one device per group with the
following entities per family member:

- **`device_tracker.<member>_in_<group>`** — whole-group presence.
  States: `home` (member is at any place in this group), `not_home`
  (member is at none of the group's places), `unavailable` (sharing
  paused).
- **`binary_sensor.<member>_at_<place>`** — per-place presence, one per
  member and place. State `on` (at this place), `off` (not at this
  place), `unavailable` (sharing paused).
  *Disabled by default* — enable only the ones you want to use.
- **`binary_sensor.<member>_outside_usual_area`** — Safety Zone status,
  one per member per group. `on` exactly when PositionGuard has a fresh
  position for the member and it is **confirmed outside their usual
  area** — the zone PositionGuard computes from that member's own saved
  places. `off` while they are at a saved place or inside their usual
  area. `unavailable` while their position is *stale*: a phone that has
  gone quiet is no evidence either way, so it never fires this alarm and
  never reads as `off` (the device tracker's `safety_status` attribute
  reads `stale` if you want to automate on staleness separately). Also
  `unavailable` when PositionGuard sends no safety data for the member —
  absence of knowledge is never shown as being inside. In the UI the two
  states read **Outside** and **Inside**; the state itself stays `on` /
  `off`, which is what automations and history use.

The device tracker's `area` attribute names the place in the group the
member is at, if any. When PositionGuard provides Safety Zone data, the
tracker and the "outside usual area" sensor carry more:
`safety_status` (`at_area` / `in_zone` / `out_of_zone` /
`stale`), `safety_area` (the name of the member's own matched place,
when you're allowed to see it), `position_age_seconds`, and
`position_fresh`. `position_fresh` is `false` while PositionGuard holds a
quiet phone at the saved place it was last confirmed in: `safety_status`
stays `at_area` and the sensor stays available, so check `position_fresh`
in automations that need "there right now". Servers that don't send it
leave the attribute out.

Both paused sharing and a temporary inability to reach PositionGuard render
the entity `unavailable`, and an `unavailable` entity has none of these
attributes. The tracker's `sharing_status` can't tell the two apart either:
it reads `active` while the entity is available, and is gone when the member
pauses. What differs is how many entities it takes: a lost connection makes
all of the integration's entities `unavailable` at once, a pause only that
member's.

**When your own account is paused.** Pausing in the PositionGuard app works
both ways: nobody sees you, and you don't see others, and that includes this
integration. While the account that owns the API key is paused, every entity
keeps the state it last had instead of going `unavailable`, and the log gets
one info line saying so. Polling continues, and entities update again on the
first poll after you resume sharing. If Home Assistant restarts during the
pause there is no earlier state to keep, so the integration waits and sets
itself up once sharing is resumed.

The integration creates one device per group with all member entities,
visible under Settings → Devices & Services → PositionGuard.

---

## Compatibility

- **Home Assistant**: 2026.3 or later (required for proper icon
  rendering)
- **PositionGuard app**: latest version, for iPhone on the
  [App Store](https://apps.apple.com/app/id6758687496) or for Android on
  [Google Play](https://play.google.com/store/apps/details?id=com.positionguard.app).
  Creating an API key in the app needs PositionGuard 3.0 or later.
- **HACS**: recommended for installation, though manual install is
  supported

---

## Account and usage limits

The integration requires a PositionGuard account (free) and an API key
(see [step 2](#2-get-an-api-key)). The free tier covers a typical
household:

- Up to 3 groups of your own
- Up to 5 places
- Up to 10 members per private group

Premium adds more places, unlimited groups and members, for larger
setups. A typical family — one group, with home, school and work
as places, everyone in it — fits comfortably in the free tier.

The integration polls the PositionGuard API every 30 seconds per configured group, 
which is well within the API's rate limits — no tuning needed.

---

## Installation

You'll use the PositionGuard app (to set up your account and family,
and to create an API key), and HACS (to install this integration).

### 1. Install the PositionGuard app and set up your family

1. Install PositionGuard from the [App Store](https://apps.apple.com/app/id6758687496)
   or [Google Play](https://play.google.com/store/apps/details?id=com.positionguard.app).
2. Sign in with your phone number (SMS verification).
3. Create a family group. Default name is "Family"; rename if you like.
4. Add places to the group: at minimum a "Home" place centered on your
   house. Add others as needed (work, school, grandma's house, etc.).
   The integration will expose every member and place as a binary
   sensor.
5. Invite family members to the group. They install the app and accept
   the invite. Sharing can be paused per-person at any time.
6. Confirm your own and family members' positions update on the app's
   map. **Wait at least 30 seconds after any change** for presence
   state to propagate before checking in HA.

### 2. Get an API key

**In the app**, on iPhone or Android, PositionGuard 3.0 or later:

1. Open **Settings → Developer → Create a key**.
2. Give it a descriptive name (e.g., "Home Assistant") and choose
   **Integration**.
3. Leave the read permissions on, as they start. Home Assistant uses all
   four. Leave **Can move places** off (it's off unless you turn it on):
   this integration never moves places.
4. Tap **Create key** and copy the key — it's shown once only. Store it
   somewhere safe (a password manager works well).

**Or in the developer portal**, from any browser:

1. Visit [dev.positionguardai.com](https://dev.positionguardai.com).
2. Sign in with the same phone number you used for the app.
3. Click **New key**, give it a descriptive name, choose **Integration**,
   and click **Create key**.
4. Copy the key — it's shown once only.

Keys from the app and from the portal are the same kind of key, and
either works here.

### 3. Install the integration via HACS

1. In Home Assistant, open HACS.
2. Click the three-dot menu (top right) → **Custom repositories**.
3. Add this repository:
   - **Repository**: `https://github.com/positionguard/positionguard-homeassistant`
   - **Type**: `Integration`
4. Click **Add**.
5. Find PositionGuard in HACS and click **Download**.
6. Restart Home Assistant when prompted.

### 4. Configure the integration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for "PositionGuard" and select it.
3. Paste your API key.

![PositionGuard config flow API key entry](docs/images/config-flow.png)

4. Select which group(s) you want to expose to Home Assistant. You can
   select multiple groups (Family, Work, Activity groups, etc.). Each
   becomes a separate device with its own member entities.
5. Done. Your family members will appear as `device_tracker` entities
   within ~30 seconds.
   


### Manual installation (without HACS)

If you don't use HACS:

1. Clone or download this repo.
2. Copy `custom_components/positionguard/` into your Home Assistant
   `/config/custom_components/` directory.
3. Restart Home Assistant.
4. Configure as in step 4 above.

### Updates

In-place version updates are supported. When a new version is released,
HACS will offer the update; accept and restart HA. Entity IDs are
preserved across updates — you won't see suffixes like `_2` appended
to your existing entities.

---
## Multi-instance / multi-site support

The integration is architected to support multiple Home Assistant instances
(e.g. main home + vacation property, or separate hubs at different
locations) — each instance runs the integration independently, and family
members only join the PositionGuard group once regardless of how many
instances you run.

**How it's expected to work:**
- Each HA instance runs the integration independently (same or separate
  API keys).
- "Home" / present place can be configured differently per instance if
  desired.
- Family members set up the app once — no extra setup per instance on
  their side.
- The `area` attribute shows which place a member is at, from any
  instance.

**Verified status:** confirmed working in multi-instance setups on
Hubitat, using the same underlying architecture. I haven't personally run
it across multiple HA instances yet, so I'm not calling this fully
verified on HA — but the mechanism doesn't differ per platform, and early
Hubitat feedback has been positive.

If you're running a multi-site setup, I'd love to hear how it goes!

---

## Privacy

PositionGuard is built privacy-first. The integration shows presence at
**the level of places only**, never exact coordinates. The map in Home
Assistant shows the place a member is at, as a circle the size of the
place around its centre, never the member's own position.

What's shared:
- Whether each member is at any place in the group (`home` / `not_home`)
- Which place, if any, they're at
- Whether sharing is active or paused

What's never shared:
- Exact GPS coordinates
- Movement history beyond arriving at and leaving places
- Any data about non-family-members nearby

When a family member pauses sharing in the app, the integration
respects this immediately. Their entities become `unavailable` rather
than reporting stale or fabricated data — automations correctly do not
fire on paused users.

---

## Automation examples

The examples below use a sample LA family group with parents Fred and
Sarah, and kids Peter, John, and Sally. Places: Home, School,
Grandma's House.

### Arrivals only, not entities coming back

Entities are sometimes `unavailable` for a while, and then come back with
the state they had. An automation with only `to: "home"` runs at that
moment, for someone who has been home all along. It happens when:

- you save a new choice of groups in **Configure**, or reload the
  integration;
- PositionGuard couldn't be reached. One failed poll is bridged; after the
  second in a row, entities are `unavailable` until the connection is back;
- a member resumes sharing.

The arrival examples below therefore have `not_from`:

```yaml
    trigger:
      - platform: state
        entity_id: device_tracker.john_in_family
        not_from:
          - "unavailable"
          - "unknown"
        to: "home"
```

It still runs when they come from any other state, another zone included.
The price: someone who arrives while the entity is `unavailable` isn't
announced. For departures, `from: "home"` with `to: "not_home"` does the
same job.

### Getting notified when someone is outside their usual area

The Safety Zone sensor exists for exactly one automation: tell me when a
family member is somewhere unexpected. No templates needed — trigger on
the binary sensor directly:

```yaml
automation:
  - alias: "Alert when Sally is outside her usual area"
    trigger:
      - platform: state
        entity_id: binary_sensor.sally_outside_usual_area
        to: "on"
    action:
      - service: notify.mobile_app_freds_phone
        data:
          title: "PositionGuard"
          message: >
            Sally is outside her usual area
            (last position {{ state_attr('binary_sensor.sally_outside_usual_area',
            'position_age_seconds') // 60 }} minutes ago).
```

Two properties worth knowing before you trust it with announcements:
a *stale* position never fires this (a phone dying in a pocket is not
evidence of being outside — check the device tracker's `safety_status`
attribute for `stale` if you want a separate "no recent position"
automation), and when PositionGuard has no safety data at all the sensor
goes `unavailable` rather than claiming the member is inside.

This example has no `not_from`, on purpose: a phone that goes quiet and
comes back outside the usual area goes from `unavailable` to `on`, and
that is when you want to know. It can therefore run again after a reload
or a dropped connection, if the member is still outside.

### Welcome someone home

The simplest case — trigger on a member arriving home:

```yaml
automation:
  - alias: "Welcome John home"
    trigger:
      - platform: state
        entity_id: device_tracker.john_in_family
        not_from:
          - "unavailable"
          - "unknown"
        to: "home"
    action:
      - service: light.turn_on
        target:
          entity_id: light.living_room
```

This fires when John goes from none of the group's places to any of
them. If you want to be specific about *which* place he arrived at, see
the next example.

### Triggering on arrival at a specific place

The `device_tracker` entity exposes an `area` attribute naming the place
within the group the member is at. Use a template condition to match a
particular place:

```yaml
automation:
  - alias: "Music when family arrives at Beach House"
    trigger:
      - platform: state
        entity_id: device_tracker.fred_in_family
        not_from:
          - "unavailable"
          - "unknown"
        to: "home"
    condition:
      - condition: template
        value_template: >
          {{ state_attr('device_tracker.fred_in_family', 'area')
             == 'Beach House' }}
    action:
      - service: media_player.play_media
        target:
          entity_id: media_player.beach_house_speaker
        data:
          media_content_id: "spotify:playlist:..."
          media_content_type: "playlist"
```

This pattern lets you keep one Family group with several places
(Home, School, Beach House, Grandma's House) and use templates to
distinguish *which* place triggered the automation. You don't need to
create a separate group per place.

### Triggering when a child arrives at school

A reliable "kid arrived at school safely" notification is one of the
killer use cases for family presence. Two approaches — pick whichever
fits your style.

**Using the `area` attribute (no entity setup needed):**

```yaml
automation:
  - alias: "Notify when Sally arrives at School"
    trigger:
      - platform: state
        entity_id: device_tracker.sally_in_family
        not_from:
          - "unavailable"
          - "unknown"
        to: "home"
    condition:
      - condition: template
        value_template: >
          {{ state_attr('device_tracker.sally_in_family', 'area')
             == 'School' }}
    action:
      - service: notify.parents
        data:
          message: "Sally arrived at school"
```

**Using the per-place binary sensor (cleaner, requires enabling the
sensor first):**

```yaml
automation:
  - alias: "Notify when Sally arrives at School"
    trigger:
      - platform: state
        entity_id: binary_sensor.sally_at_school
        not_from:
          - "unavailable"
          - "unknown"
        to: "on"
    action:
      - service: notify.parents
        data:
          message: "Sally arrived at school"
```

The binary sensor approach is more readable in YAML but requires
enabling the sensor first (see next section). It also runs when Sally
comes straight from another of the group's places, which the `area`
example doesn't (see [Several places in one group](#several-places-in-one-group)).

### Per-place binary sensors (advanced)

For each member and place, a `binary_sensor` exists but is
**disabled by default** to avoid cluttering Home Assistant with dozens
of entities most users won't reference.

To enable a binary sensor:

1. **Settings → Devices & Services → PositionGuard**
2. Click your group device
3. Click the binary sensor entity (e.g.,
   `binary_sensor.sally_at_school`)
4. Toggle "Enabled" on
5. Restart HA or reload the integration

Once enabled, automations using these sensors are simpler than the
template-based approach — no `state_attr` calls, just direct state
checks.

### Several places in one group

The integration shines when you have several meaningful places in a
single group. Add all your common destinations as places in the
PositionGuard app, then write automations using the `area` attribute:

```yaml
automation:
  - alias: "Announce who arrived where"
    trigger:
      - platform: state
        entity_id:
          - device_tracker.fred_in_family
          - device_tracker.sarah_in_family
          - device_tracker.john_in_family
          - device_tracker.peter_in_family
          - device_tracker.sally_in_family
        not_from:
          - "unavailable"
          - "unknown"
        to: "home"
    action:
      - service: notify.family
        data:
          message: >
            {{ trigger.to_state.attributes.friendly_name }}
            arrived at
            {{ trigger.to_state.attributes.area }}
```

This single automation announces arrivals for the whole family, with the
place's name in the notification.

**Going from one place to another between two polls isn't a new arrival.**
PositionGuard is polled every 30 seconds. If a member leaves one place and
is at the next one by the following poll, the state stays `home` and only
the `area` attribute changes, so nothing with `to: "home"` runs. To react to
that too, trigger on the attribute instead:

```yaml
automation:
  - alias: "Announce every change of place"
    trigger:
      - platform: state
        entity_id:
          - device_tracker.fred_in_family
          - device_tracker.sarah_in_family
          - device_tracker.john_in_family
          - device_tracker.peter_in_family
          - device_tracker.sally_in_family
        attribute: area
    condition:
      - condition: template
        value_template: >
          {{ trigger.to_state.state == 'home'
             and trigger.from_state
             and trigger.from_state.state not in ['unavailable', 'unknown'] }}
    action:
      - service: notify.family
        data:
          message: >
            {{ trigger.to_state.attributes.friendly_name }}
            is now at
            {{ trigger.to_state.attributes.area }}
```

It runs for ordinary arrivals as well, so use it instead of the one above,
not beside it. The condition does what `not_from` does in the others: an
entity that comes back from `unavailable` isn't announced.

### Respecting sharing status

When a family member pauses sharing in the PositionGuard app, their
entities become `unavailable` rather than `not_home`. Automations that
trigger on `home → not_home` transitions will correctly **not fire**
when someone simply pauses sharing — only on actual departures.

---

## Companion widgets

[**AlertTicker Card**](https://github.com/djdevil/AlertTicker-Card) by
djdevil pairs nicely with PositionGuard for moment-based presence
notifications on a dashboard. Use `auto_dismiss_after` for transient
arrival/departure alerts that don't clutter the dashboard:

```yaml
type: custom:alertticker-card
alerts:
  - entity: binary_sensor.sally_at_school
    state: "on"
    message: "🎒 Sally arrived at School"
    theme: success
    auto_dismiss_after: 60
  - entity: device_tracker.fred_in_family
    on_change: true
    message: "👤 {{ state_attr('device_tracker.fred_in_family',
                                'friendly_name') }}: {{ state }}"
    auto_dismiss_after: 60
```

The first variant shows arrivals at a specific place. The second shows on
any state transition (arrival or departure) and includes the state in the
message. The card has no `not_from`, so both can also show when an entity
comes back from `unavailable`.

In practice, this looks like:

![AlertTicker rendering a PositionGuard presence event](docs/images/alertticker-example.png)


---

## Limitations

This integration is **read-only**. From Home Assistant, you cannot:

- Create, modify, or delete groups, places, or members
- Change sharing permissions
- Send messages, invitations, or notifications

These actions remain in the PositionGuard app where group members can
manage their own privacy directly.

The integration polls the PositionGuard API every 30 seconds. Position
changes typically reflect in Home Assistant within 30–60 seconds of
the actual change.

---

## Questions, feedback, bug reports

Use the
[Discussions](https://github.com/positionguard/positionguard-homeassistant/discussions)
tab for questions or feedback, and
[Issues](https://github.com/positionguard/positionguard-homeassistant/issues)
for bug reports.

For information about PositionGuard the app or the developer portal,
visit [positionguardai.com](https://positionguardai.com).
