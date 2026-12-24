"""DVLA data coordinator."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import CONF_REG_NUMBER, DEFAULT_SCAN_INTERVAL, DOMAIN, HOST

_LOGGER = logging.getLogger(__name__)


class DVLACoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch vehicle data from the DVLA Vehicle Enquiry Service.

    One coordinator instance is shared by all platforms of a config entry
    so the rate-limited DVLA API is queried exactly once per scan interval.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        session,
        data: dict[str, Any],
        config_entry: ConfigEntry | None = None,
    ) -> None:
        """Initialize coordinator."""
        scan_interval = int(data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=timedelta(seconds=scan_interval),
        )

        self.session = session
        self.api_key: str = data[CONF_API_KEY]
        self.reg_number: str = str(data[CONF_REG_NUMBER]).upper()

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from the DVLA API endpoint."""
        try:
            resp = await self.session.request(
                "post",
                HOST,
                headers={
                    "x-api-key": self.api_key,
                    "accept": "application/json",
                },
                json={"registrationNumber": self.reg_number},
            )
        except (TimeoutError, ClientError) as err:
            raise UpdateFailed(
                f"Error communicating with the DVLA API: {err}"
            ) from err

        if resp.status in (401, 403):
            raise ConfigEntryAuthFailed(
                "The DVLA API rejected the configured API key"
            )

        if resp.status == 429:
            raise UpdateFailed(
                "DVLA API rate limit exceeded; consider increasing the scan "
                "interval or requesting a higher enquiry volume"
            )

        if resp.status != 200:
            raise UpdateFailed(
                f"Unexpected response from the DVLA API (HTTP {resp.status})"
            )

        body = await resp.json()

        if "errors" in body:
            error = body["errors"][0]
            raise UpdateFailed(
                f"Error enquiring {self.reg_number}: "
                f"{error.get('title')} ({error.get('code')}) - {error.get('detail')}"
            )

        if "message" in body:
            raise UpdateFailed(f"Error enquiring {self.reg_number}: {body['message']}")

        return body
