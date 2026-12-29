"""Configure: changing the groups after setup.

  1. the form opens with today's groups ticked;
  2. a new choice takes effect at once, without restarting Home Assistant;
  3. nothing of a group that is no longer selected is deleted: its device and
     entities stay in the registries, unavailable, and come back as they were;
  4. the user can delete the device of a group that isn't ticked, and only that;
  5. an entry that was never reconfigured works as before.

These run the real flow and the real setup inside Home Assistant; only the
API client is a stand-in.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_HOME, STATE_UNAVAILABLE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.positionguard.api import PositionGuardAPIError
from custom_components.positionguard.const import CONF_GROUP_IDS, DOMAIN, README_ARRIVALS_URL

from .fixtures_data import GROUP_ID, make_group

WORK_ID = "11111111-1111-1111-1111-222222222222"
LEFT_ID = "11111111-1111-1111-1111-333333333333"

FRED_IN_FAMILY = "device_tracker.positionguard_family_fred_in_family"
FRED_IN_WORK = "device_tracker.positionguard_work_fred_in_work"


@pytest.fixture
def client(mock_client):
    """The stand-in client, for setup and for the form. Two groups: Family, Work."""
    mock_client.list_groups = AsyncMock(
        return_value=[make_group(), {**make_group(), "id": WORK_ID, "name": "Work"}]
    )
    with (
        patch("custom_components.positionguard.PositionGuardClient", return_value=mock_client),
        patch("custom_components.positionguard.config_flow.PositionGuardClient", return_value=mock_client),
    ):
        yield mock_client


@pytest.fixture
async def entry(hass, client, mock_config_entry):
    """Set up as every existing user is: Family in the data, no options."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    return mock_config_entry


async def _open(hass, entry):
    return await hass.config_entries.options.async_init(entry.entry_id)


async def _choose(hass, entry, group_ids):
    form = await _open(hass, entry)
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_GROUP_IDS: group_ids}
    )
    await hass.async_block_till_done()
    return result


def _ticked(form) -> list[str]:
    key = next(k for k in form["data_schema"].schema if k == CONF_GROUP_IDS)
    return key.default()


def _entity_ids(hass, entry) -> dict[str, str]:
    """unique_id -> entity_id, for all of the entry's registered entities."""
    registry = er.async_get(hass)
    return {e.unique_id: e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}


def _polled(client) -> set[str]:
    return {call.args[0] for call in client.list_group_members.await_args_list}


# --- the form ----------------------------------------------------------------


async def test_the_form_opens_with_the_groups_from_setup_ticked(hass, entry):
    form = await _open(hass, entry)

    assert form["type"] is FlowResultType.FORM
    assert form["errors"] == {}
    assert _ticked(form) == [GROUP_ID]
    # The line about automations has its link.
    assert form["description_placeholders"] == {"readme_url": README_ARRIVALS_URL}


async def test_the_form_opens_with_the_last_choice_ticked(hass, entry):
    await _choose(hass, entry, [WORK_ID])

    assert _ticked(await _open(hass, entry)) == [WORK_ID]


async def test_a_group_the_account_has_left_is_not_ticked(hass, client, mock_config_entry):
    """It isn't in the list, so a tick for it could never be submitted."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_GROUP_IDS: [GROUP_ID, LEFT_ID]}
    )
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    form = await _open(hass, mock_config_entry)
    assert _ticked(form) == [GROUP_ID]
    result = await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_GROUP_IDS: [GROUP_ID]}


async def test_no_group_at_all_is_refused_and_changes_nothing(hass, entry):
    result = await _choose(hass, entry, [])

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_GROUP_IDS: "no_selection"}
    assert entry.options == {}
    assert hass.states.get(FRED_IN_FAMILY).state == STATE_HOME


def test_the_refusal_and_the_link_have_their_text():
    folder = Path(__file__).parent.parent / "custom_components" / "positionguard"
    for name in ("strings.json", "translations/en.json"):
        options = json.loads((folder / name).read_text())["options"]
        assert options["error"]["no_selection"]
        assert "({readme_url})" in options["step"]["init"]["description"]


async def test_no_answer_from_positionguard_ends_the_form(hass, client, entry):
    client.list_groups.side_effect = PositionGuardAPIError("server error 502")

    result = await _open(hass, entry)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"


# --- the choice --------------------------------------------------------------


async def test_a_new_group_appears_without_a_restart(hass, client, entry):
    before = _entity_ids(hass, entry)
    assert hass.states.get(FRED_IN_WORK) is None

    result = await _choose(hass, entry, [GROUP_ID, WORK_ID])

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(FRED_IN_WORK).state == STATE_HOME
    assert hass.states.get(FRED_IN_FAMILY).state == STATE_HOME
    # Family's entities are the same ones.
    after = _entity_ids(hass, entry)
    assert before.items() <= after.items()


async def test_a_saved_choice_is_the_one_used_after_a_restart(hass, client, mock_config_entry):
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(mock_config_entry, options={CONF_GROUP_IDS: [WORK_ID]})

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert _polled(client) == {WORK_ID}
    assert hass.states.get(FRED_IN_WORK).state == STATE_HOME
    assert hass.states.get(FRED_IN_FAMILY) is None


async def test_nothing_of_a_removed_group_is_deleted(hass, client, entry):
    """Unavailable, not gone: automations may use it."""
    await _choose(hass, entry, [GROUP_ID, WORK_ID])
    registry = er.async_get(hass)
    registry.async_update_entity(FRED_IN_FAMILY, new_entity_id="device_tracker.my_fred")
    await hass.async_block_till_done()
    before = _entity_ids(hass, entry)
    family = {(DOMAIN, f"{entry.entry_id}_{GROUP_ID}")}
    device = dr.async_get(hass).async_get_device(identifiers=family)
    assert device is not None

    client.list_group_members.reset_mock()
    await _choose(hass, entry, [WORK_ID])

    # Not polled any more, and unavailable: never "not_home", never 0.
    assert _polled(client) == {WORK_ID}
    of_family = [i for u, i in before.items() if GROUP_ID in u and not registry.async_get(i).disabled]
    assert of_family
    for entity_id in of_family:
        assert hass.states.get(entity_id).state == STATE_UNAVAILABLE, entity_id
    # Every entity and the device are still registered; Work is untouched.
    assert _entity_ids(hass, entry) == before
    assert dr.async_get(hass).async_get_device(identifiers=family).id == device.id
    assert hass.states.get(FRED_IN_WORK).state == STATE_HOME

    # Selected again: the same entities, under the name the user gave.
    await _choose(hass, entry, [GROUP_ID, WORK_ID])
    assert _entity_ids(hass, entry) == before
    assert hass.states.get("device_tracker.my_fred").state == STATE_HOME


# --- deleting the device of a removed group ----------------------------------


@pytest.fixture
async def delete_device(hass, entry, hass_ws_client):
    """What the Delete button on a device page sends."""
    assert await async_setup_component(hass, "config", {})
    ws = await hass_ws_client(hass)

    async def _delete(group_id) -> bool:
        device = _device(hass, entry, group_id)
        await ws.send_json_auto_id(
            {
                "type": "config/device_registry/remove_config_entry",
                "config_entry_id": entry.entry_id,
                "device_id": device.id,
            }
        )
        answer = await ws.receive_json()
        await hass.async_block_till_done()
        return answer["success"]

    return _delete


def _device(hass, entry, group_id):
    return dr.async_get(hass).async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_{group_id}")})


async def test_the_device_of_a_ticked_group_cannot_be_deleted(hass, entry, delete_device):
    # Ticked at setup, before any choice in Configure.
    before = _entity_ids(hass, entry)
    assert await delete_device(GROUP_ID) is False
    assert _device(hass, entry, GROUP_ID) is not None
    assert _entity_ids(hass, entry) == before

    # Ticked in Configure, and not at setup.
    await _choose(hass, entry, [GROUP_ID, WORK_ID])
    before = _entity_ids(hass, entry)
    assert await delete_device(WORK_ID) is False
    assert await delete_device(GROUP_ID) is False
    assert _entity_ids(hass, entry) == before
    assert hass.states.get(FRED_IN_WORK).state == STATE_HOME


async def test_the_device_of_an_unticked_group_can_be_deleted(hass, entry, delete_device):
    await _choose(hass, entry, [WORK_ID])
    work = {u: i for u, i in _entity_ids(hass, entry).items() if WORK_ID in u}
    assert _device(hass, entry, GROUP_ID) is not None       # still here until the user deletes it

    assert await delete_device(GROUP_ID) is True

    assert _device(hass, entry, GROUP_ID) is None
    assert hass.states.get(FRED_IN_FAMILY) is None
    # Only that group's: Work has all of its own, and works.
    assert _entity_ids(hass, entry) == work
    assert hass.states.get(FRED_IN_WORK).state == STATE_HOME

    # Ticked again later, the group is simply set up again.
    await _choose(hass, entry, [GROUP_ID, WORK_ID])
    assert _device(hass, entry, GROUP_ID) is not None
    assert hass.states.get(FRED_IN_FAMILY).state == STATE_HOME


# --- existing setups ---------------------------------------------------------


async def test_an_entry_never_reconfigured_works_as_before(hass, client, entry):
    assert entry.options == {}
    assert entry.data[CONF_GROUP_IDS] == [GROUP_ID]
    assert _polled(client) == {GROUP_ID}
    assert hass.states.get(FRED_IN_FAMILY).state == STATE_HOME
    assert hass.states.get(FRED_IN_WORK) is None


async def test_a_new_choice_leaves_the_data_from_setup_alone(hass, entry):
    data = dict(entry.data)

    await _choose(hass, entry, [WORK_ID])

    assert dict(entry.data) == data
    assert entry.options == {CONF_GROUP_IDS: [WORK_ID]}
