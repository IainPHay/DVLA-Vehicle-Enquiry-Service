"""Tests for the DVLA entity platforms."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er


async def test_setup_creates_expected_entities(hass, loaded_entry, enable_custom_integrations):
    """The shared coordinator produces sensors, binary sensors and a calendar."""
    entity_reg = er.async_get(hass)

    assert entity_reg.async_get("sensor.ab12cde_tax_status") is not None
    assert entity_reg.async_get("sensor.ab12cde_mot_expiry_date") is not None
    assert entity_reg.async_get("binary_sensor.ab12cde_taxed") is not None
    assert entity_reg.async_get("binary_sensor.ab12cde_mot_valid") is not None
    assert entity_reg.async_get("binary_sensor.ab12cde_marked_for_export") is not None
    assert entity_reg.async_get("calendar.ab12cde_dvla") is not None


async def test_single_coordinator_single_api_call(hass, loaded_entry, dvla_api, enable_custom_integrations):
    """Only one API call is made per refresh cycle, not one per platform."""
    # Setup performs exactly one first refresh.
    assert dvla_api.calls == 1

    await hass.config_entries.async_reload(loaded_entry.entry_id)
    await hass.async_block_till_done()

    # A reload adds exactly one more call (total 2), not 4 (one per platform).
    assert dvla_api.calls == 2


async def test_sensor_states(hass, loaded_entry, enable_custom_integrations):
    """Sensor states reflect the DVLA payload."""
    # Tax/MOT states are normalised to the same slugs as the
    # Home Assistant Core DVLA integration (taxed/sorn/valid/...).
    state = hass.states.get("sensor.ab12cde_tax_status")
    assert state is not None
    assert state.state == "taxed"

    state = hass.states.get("sensor.ab12cde_mot_expiry_date")
    assert state is not None
    assert state.state == "2027-05-20"

    state = hass.states.get("sensor.ab12cde_make")
    assert state is not None
    assert state.state == "PEUGEOT 208"


async def test_binary_sensor_states(hass, loaded_entry, enable_custom_integrations):
    """Binary sensors map API strings to on/off correctly."""
    state = hass.states.get("binary_sensor.ab12cde_taxed")
    assert state is not None
    assert state.state == "on"

    state = hass.states.get("binary_sensor.ab12cde_mot_valid")
    assert state is not None
    assert state.state == "on"

    state = hass.states.get("binary_sensor.ab12cde_marked_for_export")
    assert state is not None
    assert state.state == "off"


async def test_auth_failure_during_setup(hass, dvla_api, mock_config_entry, enable_custom_integrations):
    """A 401 during setup puts the entry into SETUP_ERROR and requests reauth."""
    dvla_api.status = 401

    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert result is False
    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR


async def test_calendar_entity_exposes_date_events(hass, loaded_entry, enable_custom_integrations):
    """The calendar entity exposes MOT/tax due dates via the get_events service."""
    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": "calendar.ab12cde_dvla",
            "start_date_time": "2026-01-01T00:00:00+00:00",
            "end_date_time": "2028-01-01T00:00:00+00:00",
        },
        blocking=True,
        return_response=True,
    )

    events = response["calendar.ab12cde_dvla"]["events"]
    summaries = {event["summary"] for event in events}
    assert summaries == {
        "Tax Due - AB12CDE",
        "MOT Expiry - AB12CDE",
    }


async def test_unload_entry(hass, loaded_entry, enable_custom_integrations):
    """Unloading removes entities and data."""
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.NOT_LOADED
