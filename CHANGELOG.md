# Changelog

HACS installs from GitHub releases; the version lives in
`custom_components/positionguard/manifest.json`.

## 0.3.6

- **Configure can change the groups again.** The form failed before it
  opened, and a saved choice would have been ignored. It now opens with
  today's groups ticked, and a new choice takes effect at once, without
  restarting Home Assistant.
- **Nothing is deleted when you untick a group.** It is no longer polled, and
  its device and entities stay in Home Assistant as unavailable, so
  automations and dashboards still point at them. Tick the group again and
  the same entities come back, with the names you gave them.
- **You can delete the device of a group you have unticked**, with its
  entities, from the device's page. The device of a ticked group can't be
  deleted.
- **Saving a new choice can make automations run once.** Saving reloads the
  integration, so every entity is unavailable for a moment and then comes
  back. An automation that reacts to someone being home, with only
  `to: "home"`, runs then, for someone who has been home all along. A
  dropped connection has always done the same. The README's arrival examples
  now avoid it with `not_from`: see "Arrivals only, not entities coming back".
- README corrections. The "Note when sharing is paused" example is gone: it
  never ran, because an unavailable entity has no `sharing_status`. Going
  from one place to another between two polls isn't a new arrival, and the
  README now says so and shows an automation that reacts to it.
- At least one group has to stay ticked, as at setup.
- Setups that were never reconfigured keep the groups picked at setup, and
  every entity id and unique id is unchanged.
- The new PositionGuard icon.

## 0.3.5 — unreleased

- **A paused account no longer makes every entity unavailable.** While the
  account that owns the API key has sharing paused, PositionGuard answers
  members, area counts and presence with `409` and the code `OWNER_PAUSED`:
  a paused account sees nobody, by design. The integration used to treat
  that as an outage. Now every entity keeps its last state for as long as
  the pause lasts, one info line is logged when the pause is first seen
  (not one per poll), and polling goes on, so the first poll after sharing
  is resumed in the app updates everything and logs one line saying so.
- Any other error behaves as before, a `409` without that code included:
  one failed poll is tolerated, the second makes entities unavailable.
- If Home Assistant starts while the account is paused there is no earlier
  state to keep, so the entry is reported not ready and Home Assistant
  retries the setup by itself until sharing is resumed.

## 0.3.4 — unreleased

- The "outside usual area" binary sensor no longer sets the SAFETY device
  class, so Home Assistant stops rendering it as **Unsafe** / **Safe**. The
  product states a fact — the member is outside their usual area — not a
  judgement about their safety. The states now read **Outside** and
  **Inside**, with plain map-marker icons.
- **Display only.** The state is still `on` / `off`, and entity ids, unique
  ids, attributes and availability are unchanged, so existing automations,
  templates and history keep working untouched.
- **One thing does change:** anyone filtering or grouping entities by
  `device_class: safety` will no longer match this sensor. Match it by
  entity id or by its `outside_usual_area` suffix instead.

## 0.3.3 — unreleased

- `position_fresh` is exposed as an attribute on the "outside usual area"
  binary sensor and on the device tracker, beside `position_age_seconds`,
  when the server sends it. It is `false` while PositionGuard holds a quiet
  phone at the saved place it was last confirmed in (`safety_status` stays
  `at_area`). Servers that don't send it leave the attribute out, never
  `False`.
- Availability is unchanged: the sensor is unavailable for `stale` only,
  never because `position_fresh` is `false`, so a held `at_area` stays
  available and off. A test pins this.
- Docs: the README said a stale "outside usual area" sensor reads `off`;
  since 0.3.2 it is `unavailable`. Corrected.

## 0.3.2

- Stale safety status renders as unavailable, not off.
