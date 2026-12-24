"""Constants for the DVLA integration."""

DOMAIN = "dvla"

HOST = "https://driver-vehicle-licensing.api.gov.uk/vehicle-enquiry/v1/vehicles"

CONF_REG_NUMBER = "reg_number"
CONF_CALENDARS = "calendars"

# 6 hours: ~62 enquiries/month against the default DVLA API quota
DEFAULT_SCAN_INTERVAL = 21600
