"""DVLA sensor platform."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import DVLACoordinator

SENSOR_TYPES = [
    SensorEntityDescription(
        key="registrationNumber", name="Registration Number", icon="mdi:car"
    ),
    SensorEntityDescription(key="taxStatus", name="Tax Status", icon="mdi:car"),
    SensorEntityDescription(
        key="taxDueDate",
        name="Tax Due Date",
        icon="mdi:calendar-clock",
        device_class=SensorDeviceClass.DATE,
    ),
    SensorEntityDescription(key="motStatus", name="MOT Status", icon="mdi:car"),
    SensorEntityDescription(key="make", name="Make", icon="mdi:car"),
    SensorEntityDescription(
        key="yearOfManufacture", name="Year of Manufacture", icon="mdi:car"
    ),
    SensorEntityDescription(
        key="engineCapacity", name="Engine Capacity", icon="mdi:engine"
    ),
    SensorEntityDescription(
        key="co2Emissions", name="CO2 Emissions", icon="mdi:engine"
    ),
    SensorEntityDescription(key="fuelType", name="Fuel Type", icon="mdi:engine"),
    SensorEntityDescription(key="colour", name="Colour", icon="mdi:spray"),
    SensorEntityDescription(key="typeApproval", name="Type Approval", icon="mdi:car"),
    SensorEntityDescription(
        key="revenueWeight",
        name="Revenue Weight",
        icon="mdi:weight",
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
    ),
    SensorEntityDescription(
        key="dateOfLastV5CIssued",
        name="Date of Last V5C Issued",
        icon="mdi:calendar",
        device_class=SensorDeviceClass.DATE,
    ),
    SensorEntityDescription(
        key="motExpiryDate",
        name="MOT Expiry Date",
        icon="mdi:calendar-check",
        device_class=SensorDeviceClass.DATE,
    ),
    SensorEntityDescription(key="wheelplan", name="Wheelplan", icon="mdi:car"),
    SensorEntityDescription(
        key="monthOfFirstRegistration",
        name="Month of First Registration",
        icon="mdi:calendar",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors from a config entry created in the integrations UI."""
    coordinator: DVLACoordinator = hass.data[DOMAIN][entry.entry_id]
    data = coordinator.data or {}

    entities = [
        DVLASensor(coordinator, description)
        for description in SENSOR_TYPES
        if description.key in data
    ]

    async_add_entities(entities)


class DVLASensor(CoordinatorEntity[DVLACoordinator], SensorEntity):
    """Define a DVLA sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DVLACoordinator,
        description: SensorEntityDescription,
    ) -> None:
        """Initialise."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = (
            f"{coordinator.reg_number}-{description.key}".lower()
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
    def native_value(self) -> Any:
        """Return the state."""
        raw = (self.coordinator.data or {}).get(self.entity_description.key)
        if raw is None:
            return None
        if (
            self.entity_description.device_class == SensorDeviceClass.DATE
            and isinstance(raw, str)
        ):
            return date.fromisoformat(raw)
        return raw

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the full DVLA response as attributes."""
        return dict(self.coordinator.data) if self.coordinator.data else {}
