"""Common fixtures for the DVLA tests."""

from __future__ import annotations

from typing import Any

import sys
from pathlib import Path

import aiohttp
import pytest
import pytest_socket

# Make the repository root importable so homeassistant.loader can find the
# custom_components.dvla namespace package during tests.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Windows compatibility: pytest-socket's GuardedSocket blocks the AF_INET
# loopback socketpair that the asyncio proactor event loop needs to start.
# All network access in these tests is mocked, so the guard is a no-op.
pytest_socket.disable_socket = lambda *args, **kwargs: None


# pytest-homeassistant-custom-component mounts its own testing_config
# directory (which contains a custom_components package) as the HA config
# dir; homeassistant.loader imports and caches that package in sys.modules,
# shadowing the integration under test. Disable the mount so that
# `import custom_components` resolves to this repository's package.
from homeassistant import loader as _ha_loader  # noqa: E402

_ha_loader._async_mount_config_dir = lambda hass: None

import custom_components  # noqa: F401,E402

assert any(
    (Path(p) / "dvla").is_dir() for p in custom_components.__path__
), "repo custom_components package is shadowed"

from homeassistant.const import CONF_API_KEY, CONF_SCAN_INTERVAL
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant_custom_component.common import MockConfigEntry

SAMPLE_VEHICLE: dict[str, Any] = {
    "registrationNumber": "AB12CDE",
    "make": "PEUGEOT 208",
    "fuelType": "Diesel",
    "engineCapacity": "1199",
    "co2Emissions": "99",
    "taxStatus": "Taxed",
    "taxDueDate": "2027-01-01",
    "motStatus": "Valid",
    "motExpiryDate": "2027-05-20",
    "colour": "Blue",
    "yearOfManufacture": "2015",
    "markedForExport": False,
    "monthOfFirstRegistration": "2015-06",
    "wheelplan": "Front Wheel Drive",
    "typeApproval": "Part approval",
    "dateOfLastV5CIssued": "2015-07-01",
    "revenueWeight": "1115",
    "euroStatus": "Euro 6",
    "realDrivingEmissions": "0",
}


class FakeResponse:
    """Minimal aiohttp response stand-in."""

    def __init__(self, status: int, payload: Any) -> None:
        self.status = status
        self._payload = payload

    async def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload

    async def text(self) -> str:
        return str(self._payload)


class DVLAApiMock:
    """Records calls to the DVLA API and returns configurable responses."""

    def __init__(self) -> None:
        self.calls = 0
        self.status = 200
        self.payload: Any = SAMPLE_VEHICLE
        self.last_kwargs: dict[str, Any] = {}

    async def __call__(
        self, method: str, url: str, *args, **kwargs
    ) -> FakeResponse:
        self.calls += 1
        self.last_kwargs = kwargs
        return FakeResponse(self.status, self.payload)


@pytest.fixture
def dvla_api(monkeypatch: pytest.MonkeyPatch) -> DVLAApiMock:
    """Patch aiohttp so no real network calls are made."""
    mock = DVLAApiMock()
    monkeypatch.setattr(aiohttp.ClientSession, "request", mock)
    return mock


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a realistic DVLA config entry."""
    return MockConfigEntry(
        domain="dvla",
        title="AB12CDE",
        unique_id="AB12CDE",
        data={
            CONF_API_KEY: "test-api-key",
            "reg_number": "AB12CDE",
            CONF_SCAN_INTERVAL: 21600,
            "calendars": ["None"],
        },
    )


@pytest.fixture
async def loaded_entry(
    hass,
    dvla_api: DVLAApiMock,
    mock_config_entry: MockConfigEntry,
    enable_custom_integrations,
) -> MockConfigEntry:
    """Add a loaded DVLA config entry to hass."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.LOADED
    return mock_config_entry
