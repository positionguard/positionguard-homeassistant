"""The README's automations, run in Home Assistant.

An arrival must not be announced because an entity came back: from a reload,
a dropped connection or a pause. The YAML is read from the README itself, so
an example that is changed there is the one tested here.
"""
from __future__ import annotations

import re
from copy import deepcopy
from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from homeassistant.const import STATE_HOME, STATE_NOT_HOME, STATE_UNAVAILABLE
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.positionguard.api import PositionGuardAPIError
from custom_components.positionguard.const import CONF_GROUP_IDS, README_ARRIVALS_URL

from .fixtures_data import FRED_ID, GROUP_ID, HOME_AREA_ID, make_member
from .test_configure import WORK_ID, client, entry  # noqa: F401  (fixtures)

README = (Path(__file__).parent.parent / "README.md").read_text()
JOHN = "device_tracker.john_in_family"

EXAMPLES = {
    rule["alias"] + (" (sensor)" if "binary_sensor.sally_at" in block else ""): rule
    for block in re.findall(r"```yaml\n(automation:\n.*?)```", README, re.S)
    for rule in yaml.safe_load(block)["automation"]
}
NOT_ARRIVALS = {"Alert when Sally is outside her usual area", "Note when sharing is paused"}


# --- all of them -------------------------------------------------------------


def test_every_arrival_example_ignores_an_entity_coming_back():
    arrivals = {name: rule for name, rule in EXAMPLES.items() if name not in NOT_ARRIVALS}
    assert len(arrivals) == 5 and NOT_ARRIVALS <= EXAMPLES.keys()
    for name, rule in arrivals.items():
        for trigger in rule["trigger"]:
            assert trigger["not_from"] == ["unavailable", "unknown"], name
            assert trigger["to"] in ("home", "on"), name


@pytest.mark.parametrize("name", EXAMPLES)
async def test_home_assistant_accepts_every_example(hass, name):
    assert await async_setup_component(hass, "automation", {"automation": [deepcopy(EXAMPLES[name])]})
    await hass.async_block_till_done()
    assert [s.state for s in hass.states.async_all("automation")] == ["on"]


def test_the_form_links_to_the_section():
    anchor = README_ARRIVALS_URL.split("#")[1]
    headings = re.findall(r"^#+ (.+)$", README, re.M)
    assert anchor in {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in headings}


# --- "Welcome John home", for real -------------------------------------------


class House:
    """John's tracker, the automation from the README, and what it did."""

    def __init__(self, hass, client, entry, lights) -> None:  # noqa: F811
        self.hass, self.client, self.entry, self.lights = hass, client, entry, lights

    @property
    def john(self) -> str:
        return self.hass.states.get(JOHN).state

    async def poll(self, **member) -> None:
        if member:
            area = HOME_AREA_ID if member["inside"] else None
            self.client.list_group_members.return_value = [make_member(FRED_ID, "John", area_id=area, **member)]
        async_fire_time_changed(self.hass, dt_util.utcnow() + timedelta(seconds=31), fire_all=True)
        await self.hass.async_block_till_done(wait_background_tasks=True)

    async def save_configure(self) -> None:
        form = await self.hass.config_entries.options.async_init(self.entry.entry_id)
        await self.hass.config_entries.options.async_configure(
            form["flow_id"], {CONF_GROUP_IDS: [GROUP_ID, WORK_ID]}
        )
        await self.hass.async_block_till_done()

    async def drop_the_connection(self) -> None:
        self.client.list_groups.side_effect = PositionGuardAPIError("network error")
        await self.poll()
        assert self.john != STATE_UNAVAILABLE      # the first failed poll is bridged
        await self.poll()
        assert self.john == STATE_UNAVAILABLE

    async def reconnect(self, **member) -> None:
        self.client.list_groups.side_effect = None
        await self.poll(**member)


@pytest.fixture
async def make_house(hass, client, entry):  # noqa: F811
    async def _make(rule) -> House:
        registry = er.async_get(hass)
        fred = registry.async_get_entity_id("device_tracker", "positionguard", f"{entry.entry_id}_{GROUP_ID}_{FRED_ID}")
        registry.async_update_entity(fred, new_entity_id=JOHN)
        lights = async_mock_service(hass, "light", "turn_on")
        # A copy: Home Assistant rewrites the configuration it is given.
        assert await async_setup_component(hass, "automation", {"automation": [deepcopy(rule)]})
        house = House(hass, client, entry, lights)
        await house.poll(inside=True)
        assert house.john == STATE_HOME
        lights.clear()
        return house

    return _make


@pytest.fixture
async def house(make_house) -> House:
    return await make_house(EXAMPLES["Welcome John home"])


async def test_john_comes_home(house):
    await house.poll(inside=False)
    assert house.john == STATE_NOT_HOME and not house.lights

    await house.poll(inside=True)
    assert house.john == STATE_HOME
    assert len(house.lights) == 1


async def test_john_comes_home_from_another_zone(hass, house):
    hass.states.async_set(JOHN, "Work")

    await house.poll(inside=True)

    assert house.john == STATE_HOME
    assert len(house.lights) == 1


async def test_saving_configure_is_no_arrival(house):
    await house.save_configure()
    assert house.john == STATE_HOME
    assert not house.lights


async def test_a_dropped_connection_is_no_arrival(house):
    await house.drop_the_connection()
    await house.reconnect()
    assert house.john == STATE_HOME
    assert not house.lights


async def test_resuming_sharing_at_home_is_no_arrival(house):
    await house.poll(inside=True, sharing_disabled=True)
    assert house.john == STATE_UNAVAILABLE
    await house.poll(inside=True)
    assert house.john == STATE_HOME
    assert not house.lights


async def test_unknown_is_no_arrival(hass, house):
    hass.states.async_set(JOHN, "unknown")
    await house.poll(inside=True)
    assert house.john == STATE_HOME
    assert not house.lights


@pytest.mark.parametrize("how", ["configure", "connection"])
async def test_without_not_from_it_runs_for_someone_already_home(make_house, how):
    """What the README warns about; also shows that the tests above can fail."""
    rule = deepcopy(EXAMPLES["Welcome John home"])
    rule["trigger"] = [{k: v for k, v in t.items() if k != "not_from"} for t in rule["trigger"]]
    house = await make_house(rule)

    if how == "configure":
        await house.save_configure()
    else:
        await house.drop_the_connection()
        await house.reconnect()

    assert len(house.lights) == 1


async def test_a_departure_from_home_to_not_home_needs_no_more(make_house):
    rule = deepcopy(EXAMPLES["Welcome John home"])
    rule["trigger"] = [{"platform": "state", "entity_id": JOHN, "from": "home", "to": "not_home"}]
    house = await make_house(rule)

    await house.drop_the_connection()
    await house.reconnect(inside=False)
    assert house.john == STATE_NOT_HOME and not house.lights      # came back, not seen leaving

    await house.poll(inside=True)
    await house.poll(inside=False)
    assert len(house.lights) == 1
