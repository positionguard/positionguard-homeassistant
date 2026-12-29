"""The PositionGuard integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import PositionGuardClient
from .const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_GROUP_IDS,
    DEFAULT_BASE_URL,
    DOMAIN,
)
from .coordinator import PositionGuardCoordinator

_LOGGER = logging.getLogger(__name__)

# Which entity platforms this integration provides: device_tracker and
# binary_sensor, plus sensor (per-area member counts).
PLATFORMS: list[Platform] = [
    Platform.DEVICE_TRACKER,
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
]


def selected_group_ids(entry: ConfigEntry) -> list[str]:
    """The groups to integrate: the last choice in Configure, else setup's.

    Configure saves to the entry's options and leaves its data as it was, so
    an entry that was never reconfigured has no options and keeps the groups
    picked at setup.
    """
    return entry.options.get(CONF_GROUP_IDS, entry.data.get(CONF_GROUP_IDS, []))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up PositionGuard from a config entry.

    Called when HA starts (for existing entries) and when the user completes
    the config flow (for new entries). Must return True on success.
    """
    _LOGGER.debug("Setting up PositionGuard integration for entry %s", entry.entry_id)

    # Build the API client from config entry data.
    session = async_get_clientsession(hass)
    client = PositionGuardClient(
        session=session,
        api_key=entry.data[CONF_API_KEY],
        base_url=entry.data.get(CONF_BASE_URL, DEFAULT_BASE_URL),
    )

    # Create the coordinator and do the first fetch.
    coordinator = PositionGuardCoordinator(
        hass=hass,
        client=client,
        group_ids=selected_group_ids(entry),
    )
    await coordinator.async_config_entry_first_refresh()

    # Stash the coordinator so entity platforms can reach it.
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Forward setup to the entity platforms (device_tracker, etc.)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Listen for options changes (user clicks 'Configure' and picks new groups).
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    Called when the user removes the integration. Must clean up everything
    async_setup_entry created.
    """
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device_entry: dr.DeviceEntry
) -> bool:
    """Whether the user may delete this device. Only they ever do.

    A device is a group. One that is ticked in Configure would come back at
    the next reload, so it can't be deleted; one that isn't, can.
    """
    ticked = {(DOMAIN, f"{entry.entry_id}_{gid}") for gid in selected_group_ids(entry)}
    return not ticked & device_entry.identifiers


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options updates (from the 'Configure' button).

    We just reload the entry — coordinator re-inits with fresh config.

    A group that is no longer selected is not polled, and its entities are
    not created. They are NOT deleted: Home Assistant keeps its device and
    entities in the registries, shown as unavailable, so automations,
    dashboards and renamed entities still point at them, and selecting the
    group again brings the same entities back.
    """
    await hass.config_entries.async_reload(entry.entry_id)