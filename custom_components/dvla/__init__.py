"""The DVLA integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN
from .coordinator import DVLACoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.CALENDAR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up DVLA from a config entry.

    A single DataUpdateCoordinator is created per config entry and shared
    by all platforms, so the rate-limited DVLA API is polled once per cycle.
    """
    hass.data.setdefault(DOMAIN, {})

    # Reload the entry when options are updated (scan interval, calendars).
    entry.async_on_unload(entry.add_update_listener(options_update_listener))

    session = async_get_clientsession(hass)
    coordinator = DVLACoordinator(
        hass, session, _merged_config(entry), config_entry=entry
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def options_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update by reloading the config entry."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id, None)
        if coordinator is not None:
            await coordinator.async_shutdown()

    return unload_ok


def _merged_config(entry: ConfigEntry) -> dict:
    """Return config entry data with options overlaid."""
    return {**entry.data, **entry.options}
