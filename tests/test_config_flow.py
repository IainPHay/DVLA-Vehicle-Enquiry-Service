"""Tests for the DVLA config flow."""

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_KEY, CONF_SCAN_INTERVAL


async def test_user_flow_success(hass, dvla_api, enable_custom_integrations):
    """A valid registration creates a loaded config entry."""
    result = await hass.config_entries.flow.async_init(
        "dvla",
        context={"source": SOURCE_USER},
        data={
            CONF_API_KEY: "test-api-key",
            "reg_number": "ab12cde",
            CONF_SCAN_INTERVAL: 21600,
            "calendars": ["None"],
        },
    )

    assert result["type"] == "create_entry"
    assert result["title"] == "AB12CDE"
    # One call to validate during the flow, one for the entry's first refresh.
    assert dvla_api.calls == 2
    assert dvla_api.last_kwargs["json"] == {"registrationNumber": "AB12CDE"}


async def test_user_flow_duplicate_vehicle_aborts(hass, loaded_entry, enable_custom_integrations):
    """Adding the same registration twice is aborted."""
    result = await hass.config_entries.flow.async_init(
        "dvla",
        context={"source": SOURCE_USER},
        data={
            CONF_API_KEY: "test-api-key",
            "reg_number": "AB12CDE",
            CONF_SCAN_INTERVAL: 21600,
            "calendars": ["None"],
        },
    )

    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


async def test_user_flow_invalid_auth(hass, dvla_api, enable_custom_integrations):
    """A 401 from the API surfaces an invalid_auth error."""
    dvla_api.status = 401

    result = await hass.config_entries.flow.async_init(
        "dvla",
        context={"source": SOURCE_USER},
        data={
            CONF_API_KEY: "bad-key",
            "reg_number": "AB12CDE",
            CONF_SCAN_INTERVAL: 21600,
            "calendars": ["None"],
        },
    )

    assert result["type"] == "form"
    assert result["errors"]["base"] == "invalid_auth"


async def test_user_flow_rate_limit(hass, dvla_api, enable_custom_integrations):
    """A 429 from the API surfaces a rate_limit error."""
    dvla_api.status = 429

    result = await hass.config_entries.flow.async_init(
        "dvla",
        context={"source": SOURCE_USER},
        data={
            CONF_API_KEY: "test-api-key",
            "reg_number": "AB12CDE",
            CONF_SCAN_INTERVAL: 21600,
            "calendars": ["None"],
        },
    )

    assert result["type"] == "form"
    assert result["errors"]["base"] == "rate_limit"


async def test_user_flow_empty_calendars_accepted(hass, dvla_api, enable_custom_integrations):
    """An empty calendar selection is valid: no calendar events are created."""
    result = await hass.config_entries.flow.async_init(
        "dvla",
        context={"source": SOURCE_USER},
        data={
            CONF_API_KEY: "test-api-key",
            "reg_number": "AB12CDE",
            CONF_SCAN_INTERVAL: 21600,
            "calendars": [],
        },
    )

    assert result["type"] == "create_entry"
    # One call to validate during the flow, one for the entry's first refresh.
    assert dvla_api.calls == 2


async def test_options_flow_preserves_data(hass, loaded_entry, enable_custom_integrations):
    """Options updates must not wipe entry data."""
    entry = loaded_entry
    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] == "form"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_SCAN_INTERVAL: 3600, "calendars": ["None"]},
    )
    assert result["type"] == "create_entry"

    await hass.async_block_till_done()

    # Data is preserved, options recorded, and the reload succeeded.
    assert entry.data[CONF_API_KEY] == "test-api-key"
    assert entry.data["reg_number"] == "AB12CDE"
    assert entry.options[CONF_SCAN_INTERVAL] == 3600
