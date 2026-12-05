"""One DeviceInfo for every entity of a config entry."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_MODEL, CONF_SERIAL_NUMBER, DOMAIN

# Used by entries made before the model was saved.
DEFAULT_MODEL = "QS2476-90"


def unique_id_prefix(entry: ConfigEntry) -> str:
    """The start of every entity unique ID: the device ID.

    This is the unique ID the config entry already has. Entities used the
    config entry ID before; async_migrate_entry rewrites those in place.
    """
    return entry.unique_id or str(entry.data["device_id"])


def build_device_info(entry: ConfigEntry) -> DeviceInfo:
    # Keyword fields only: Home Assistant 2026.12 made DeviceInfo a dataclass,
    # and setting it like a dict stops working in 2027.12.
    optional = {}
    if serial_number := entry.data.get(CONF_SERIAL_NUMBER):
        optional["serial_number"] = serial_number
    return DeviceInfo(
        identifiers={(DOMAIN, str(entry.data["device_id"]))},
        name=entry.data.get("device_name", "Water Softener"),
        manufacturer="Midea",
        model=entry.data.get(CONF_MODEL) or DEFAULT_MODEL,
        **optional,
    )
