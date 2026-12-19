"""Config flow for the DVLA integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.calendar import CalendarEntityFeature
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.const import CONF_API_KEY, CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import (
    CONF_CALENDARS,
    CONF_REG_NUMBER,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .coordinator import DVLACoordinator

_LOGGER = logging.getLogger(__name__)

# Sentinel key offered in the calendar multi-select for users who do not
# want DVLA dates written to an existing calendar entity.
NO_CALENDAR = "None"


async def _get_calendar_entities(hass: HomeAssistant) -> dict[str, str]:
    """Return calendar entities that support creating events."""
    entity_registry = er.async_get(hass)
    calendar_entities: dict[str, str] = {}
    for entity_id, entity in entity_registry.entities.items():
        # entity.platform is the platform domain (str in current releases)
        platform = getattr(entity.platform, "domain", entity.platform)
        if platform != "calendar":
            continue
        state = hass.states.get(entity_id)
        if not state:
            continue
        supported_features = state.attributes.get("supported_features", 0)
        if supported_features & CalendarEntityFeature.CREATE_EVENT:
            calendar_entities[entity_id] = entity.name or entity_id

    calendar_entities[NO_CALENDAR] = "Do not create calendar events"
    return calendar_entities


def _user_schema(calendar_entities: dict[str, str]) -> vol.Schema:
    """Return the schema for the initial user step."""
    return vol.Schema(
        {
            vol.Required(CONF_API_KEY): cv.string,
            vol.Required(CONF_REG_NUMBER): cv.string,
            vol.Required(
                CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
            ): cv.positive_int,
            vol.Optional(CONF_CALENDARS, default=[]): cv.multi_select(
                calendar_entities
            ),
        }
    )


class ConfigFlowHandler(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for DVLA."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        calendar_entities = await _get_calendar_entities(self.hass)

        if user_input is not None:
            reg_number = str(user_input[CONF_REG_NUMBER]).strip().upper()
            user_input[CONF_REG_NUMBER] = reg_number

            await self.async_set_unique_id(reg_number)
            self._abort_if_unique_id_configured()

            errors = await self._validate_user_input(user_input)
            if not errors:
                return self.async_create_entry(
                    title=reg_number, data=dict(user_input)
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(calendar_entities),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> FlowResult:
        """Handle initiation of reauthentication (invalid API key)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle confirmation of reauthentication with a new API key."""
        errors: dict[str, str] = {}

        if user_input is not None:
            entry = self._get_reauth_entry()
            data = {**entry.data, CONF_API_KEY: user_input[CONF_API_KEY]}

            errors = await self._validate_user_input(data)
            if not errors:
                self.hass.config_entries.async_update_entry(entry, data=data)
                return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {vol.Required(CONF_API_KEY): cv.string}
            ),
            errors=errors,
        )

    async def _validate_user_input(
        self, data: dict[str, Any]
    ) -> dict[str, str]:
        """Validate that we can reach the DVLA API with the given key."""
        errors: dict[str, str] = {}

        if not data.get(CONF_CALENDARS):
            errors["base"] = "no_calendar_selected"
            return errors

        session = async_get_clientsession(self.hass)
        coordinator = DVLACoordinator(self.hass, session, data)
        await coordinator.async_refresh()

        if coordinator.last_update_success:
            return {}

        exception = coordinator.last_exception
        if isinstance(exception, ConfigEntryAuthFailed):
            errors["base"] = "invalid_auth"
        elif isinstance(exception, UpdateFailed):
            if "rate limit" in str(exception).lower():
                errors["base"] = "rate_limit"
            else:
                errors["base"] = "cannot_connect"
        else:
            _LOGGER.exception("Unexpected exception validating DVLA input")
            errors["base"] = "unknown"

        return errors

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return DVLAOptionsFlowHandler()


class DVLAOptionsFlowHandler(OptionsFlow):
    """Handle options for the DVLA integration."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options.

        Options are stored in ``entry.options`` (never replacing
        ``entry.data``) and take effect via the options update listener,
        which reloads the config entry.
        """
        calendar_entities = await _get_calendar_entities(self.hass)

        if user_input is not None:
            # The options flow manager stores the returned data in
            # entry.options and triggers the options update listener.
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=current.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    ): cv.positive_int,
                    vol.Optional(
                        CONF_CALENDARS,
                        default=current.get(CONF_CALENDARS, []),
                    ): cv.multi_select(calendar_entities),
                }
            ),
        )
