# ![Logo](brand/icon.png "DVLA Logo") DVLA Vehicle Enquiry Service for Home Assistant

This integration adds DVLA vehicle data for a registration number to
[Home Assistant](https://www.home-assistant.io/), exposing sensors, binary
sensors and optional calendar events (MOT/tax due dates) that can be used in
your own automations.

Tested against Home Assistant 2026.12 (Python 3.14).

## How it works

- One `DataUpdateCoordinator` per configured vehicle polls the DVLA Vehicle
  Enquiry Service at the configured scan interval (default: every 6 hours).
- All platforms (sensors, binary sensors, calendar) share that single
  coordinator, so the rate-limited DVLA API is queried **once per cycle**.
- An invalid API key triggers Home Assistant's re-authentication flow.

## Installation

### Via HACS (recommended)

Search for **DVLA Vehicle Enquiry Service** in the HACS / Marketplace
integrations section of your HA instance.

### Manual installation

1. Copy the `custom_components/dvla` folder into your Home Assistant
   `custom_components` folder.
2. Restart Home Assistant and add the integration via
   Settings → Devices & Services → Add Integration → "DVLA Vehicle Enquiry
   Service".

## Configuration

Before you can configure this integration you must register for and obtain an
API key at [VES API Registration](https://register-for-ves.driver-vehicle-licensing.api.gov.uk/).

The API is rate limited; the limit is set when you register (the `Estimated
monthly enquiry volumes` value). The default scan interval of 6 hours
(21600 seconds) works out at roughly 62 enquiries per month per vehicle. Take
the rate limit into account when choosing a scan interval — you can change it
at any time via the integration's **Configure** options.

Make sure you select a calendar (or the "Do not create calendar events"
option) during setup; MOT and tax due dates are written to the selected
calendars, with de-duplication of events.

## Available data

The following fields are exposed as sensors where the DVLA API returns them,
and are also available as attributes on every entity:

- registrationNumber
- taxStatus, taxDueDate
- motStatus, motExpiryDate
- make, yearOfManufacture, engineCapacity, co2Emissions, fuelType
- markedForExport, colour, typeApproval
- dateOfLastV5CIssued, wheelplan, monthOfFirstRegistration
- artEndDate, revenueWeight, euroStatus, realDrivingEmissions

Some fields are only returned for vehicles they apply to.

## Development

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.test.txt
.venv/bin/pytest
```

## Contributing

Contributions are welcome! Please open an issue to discuss larger changes, or
submit a pull request from a feature branch.

---

Originally created by [jampez77](https://github.com/jampez77/DVLA-Vehicle-Enquiry-Service);
maintained by [@IainPHay](https://github.com/IainPHay).
