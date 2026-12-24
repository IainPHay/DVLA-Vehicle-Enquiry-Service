"""DVLA binary sensor platform."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import DVLACoordinator


@dataclass(frozen=True, kw_only=True)
class DVLABinarySensorEntityDescription(BinarySensorEntityDescription):
    """DVLA binary sensor description."""

    on_value: str | bool = True


SENSOR_TYPES = [
    DVLABinarySensorEntityDescription(
        key="taxStatus", name="Taxed", icon="mdi:car", on_value="Taxed"
    ),
    DVLABinarySensorEntityDescription(
        key="motStatus", name="MOT Valid", icon="mdi:car", on_value="Valid"
    ),
    DVLABinarySensorEntityDescription(
        key="markedForExport", name="Marked for Export", icon="mdi:export"
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors from a config entry created in the UI."""
    coordinator: DVLACoordinator = hass.data[DOMAIN][entry.entry_id]
    data = coordinator.data or {}

    entities = [
        DVLABinarySensor(coordinator, description)
        for description in SENSOR_TYPES
        if description.key in data
    ]

    async_add_entities(entities)


class DVLABinarySensor(CoordinatorEntity[DVLACoordinator], BinarySensorEntity):
    """Define a DVLA binary sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DVLACoordinator,
        description: DVLABinarySensorEntityDescription,
    ) -> None:
        """Initialise."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = (
            f"{coordinator.reg_number}-{description.key}-binary".lower()
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.reg_number)},
            manufacturer=DOMAIN.upper(),
            model=coordinator.data.get("make") if coordinator.data else None,
            name=coordinator.reg_number,
            configuration_url="https://github.com/IainPHay/DVLA-Vehicle-Enquiry-Service",
        )

    @property
    def available(self) -> bool:
        """Return True if the coordinator has data."""
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def is_on(self) -> bool:
        """Return true if the binary sensor is on."""
        value = (self.coordinator.data or {}).get(
            self.entity_description.key
        )
        on_value = self.entity_description.on_value

        if isinstance(on_value, str):
            return isinstance(value, str) and value.casefold() == on_value.casefold()

        return bool(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the full DVLA response as attributes."""
        return dict(self.coordinator.data) if self.coordinator.data else {}
