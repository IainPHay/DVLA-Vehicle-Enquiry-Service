"""DVLA calendar platform."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import date, datetime, timezone
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_CALENDARS, DOMAIN
from .coordinator import DVLACoordinator
from .sensor import SENSOR_TYPES

_LOGGER = logging.getLogger(__name__)

DATE_SENSOR_DESCRIPTIONS = [
    st for st in SENSOR_TYPES if st.device_class == "date"
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the DVLA calendar entity from a config entry."""
    coordinator: DVLACoordinator = hass.data[DOMAIN][entry.entry_id]
    reg_number = coordinator.reg_number

    # Calendars may be overridden via the options flow.
    calendars = entry.options.get(
        CONF_CALENDARS, entry.data.get(CONF_CALENDARS, [])
    )

    calendar_entity = DVLACalendar(coordinator)

    # Write MOT/tax due dates into the selected calendars.
    for calendar in calendars:
        if calendar == "None":
            continue
        events = calendar_entity.get_events_from_today()
        for event in events:
            await add_to_calendar(hass, calendar, event, entry)

    # A calendar entity is only created when the "None" sentinel is
    # selected, i.e. the user wants DVLA dates in their own calendar.
    if "None" in calendars:
        async_add_entities([calendar_entity])


async def create_event(hass: HomeAssistant, service_data: dict[str, Any]) -> None:
    """Create a calendar event via the calendar service."""
    try:
        await hass.services.async_call(
            "calendar",
            "create_event",
            service_data,
            blocking=True,
            return_response=True,
        )
    except (ServiceValidationError, HomeAssistantError):
        await hass.services.async_call(
            "calendar",
            "create_event",
            service_data,
            blocking=True,
        )


class DateTimeEncoder(json.JSONEncoder):
    """Encode date/datetime objects for stable UUID generation."""

    def default(self, o: Any) -> Any:
        """Encode date/datetime objects."""
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        return super().default(o)


def generate_uuid_from_json(json_obj: Any) -> str:
    """Generate a deterministic UUID from a JSON-serialisable object."""
    json_string = json.dumps(json_obj, cls=DateTimeEncoder, sort_keys=True)
    sha1_hash = hashlib.sha1(json_string.encode("utf-8")).digest()
    return str(uuid.UUID(bytes=sha1_hash[:16]))


async def get_event_uid(hass: HomeAssistant, service_data: dict[str, Any]) -> str | None:
    """Fetch the created event by matching details in service_data."""
    entity_id = service_data["entity_id"]
    start_time = service_data["start_date"]
    end_time = service_data["end_date"]

    try:
        events = await hass.services.async_call(
            "calendar",
            "get_events",
            {
                "entity_id": entity_id,
                "start_date_time": f"{start_time}T00:00:00+0000",
                "end_date_time": f"{end_time}T00:00:00+0000",
            },
            return_response=True,
            blocking=True,
        )
    except (ServiceValidationError, HomeAssistantError):
        events = None

    if events and entity_id in events:
        for event in events[entity_id].get("events", []):
            if (
                event.get("summary") == service_data["summary"]
                and str(event.get("description"))
                == str(service_data["description"])
                and str(event.get("location")) == str(service_data["location"])
            ):
                return generate_uuid_from_json(service_data)

    return None


async def add_to_calendar(
    hass: HomeAssistant,
    calendar: str,
    event: CalendarEvent,
    entry: ConfigEntry,
) -> None:
    """Add an event to a calendar, avoiding duplicates."""
    service_data = {
        "entity_id": calendar,
        "start_date": event.start,
        "end_date": event.end,
        "summary": event.summary,
        "description": str(event.description),
        "location": str(event.location),
    }

    uid = await get_event_uid(hass, service_data)

    uids = list(entry.data.get("uids", []))

    if uid not in uids:
        await create_event(hass, service_data)

        created_event_uid = await get_event_uid(hass, service_data)

        if created_event_uid is not None and created_event_uid not in uids:
            uids.append(created_event_uid)

    if uids != entry.data.get("uids", []):
        hass.config_entries.async_update_entry(entry, data={**entry.data, "uids": uids})


class DVLACalendar(CoordinatorEntity[DVLACoordinator], CalendarEntity):
    """Define a DVLA calendar entity."""

    _attr_has_entity_name = True
    _attr_name = "DVLA"

    def __init__(
        self,
        coordinator: DVLACoordinator,
    ) -> None:
        """Initialise."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.reg_number}-calendar".lower()
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.reg_number)},
            manufacturer=DOMAIN.upper(),
            model=coordinator.data.get("make") if coordinator.data else None,
            name=coordinator.reg_number,
            configuration_url="https://github.com/IainPHay/DVLA-Vehicle-Enquiry-Service",
        )
        self.reg_number = coordinator.reg_number

    @property
    def available(self) -> bool:
        """Return True if the coordinator has data."""
        return bool(self.coordinator.last_update_success and self.coordinator.data)

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event."""
        events = self.get_events_from_today()
        if not events:
            return None
        return sorted(events, key=lambda c: c.start)[0]

    def get_events_from_today(self) -> list[CalendarEvent]:
        """Return calendar events for all date fields from today."""
        return self._events_from(datetime.now(tz=timezone.utc))

    def _events_from(self, start: datetime) -> list[CalendarEvent]:
        """Return calendar events on or after the given date."""
        events: list[CalendarEvent] = []
        data = self.coordinator.data or {}
        for description in DATE_SENSOR_DESCRIPTIONS:
            raw_value = data.get(description.key)
            if not raw_value:
                continue
            value = date.fromisoformat(raw_value)
            if value >= start.date():
                event_name = (
                    f"{description.name.replace(' Date', '')} - "
                    f"{self.reg_number}"
                )
                events.append(
                    CalendarEvent(
                        start=value,
                        end=value,
                        summary=event_name,
                    )
                )
        return events

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within a datetime range."""
        events = self._events_from(start_date)
        return [event for event in events if event.start <= end_date.date()]
