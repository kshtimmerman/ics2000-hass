import json
import logging

import requests

from ics2000_python.Core import Hub
from ics2000_python.Cryptographer import decrypt

_LOGGER = logging.getLogger(__name__)

DOMAIN = "ics2000"
OPEN_CLOSE_DEVICE_TYPE = 3


class TypedHub(Hub):
    """Hub subclass that tracks which devices are covers vs lights."""

    def __init__(self, mac, email, password):
        super().__init__(mac, email, password)
        self._entity_types = self._fetch_types()

    def _fetch_types(self) -> dict:
        """One extra sync call to capture the device_type integer per entity."""
        types = {}
        params = {
            "action": "sync",
            "email": self._email,
            "mac": self.mac.replace(":", ""),
            "password_hash": self._password,
            "home_id": self._homeId,
        }
        try:
            resp = requests.get(f"{Hub.base_url}/gateway.php", params=params)
            for raw in resp.json():
                try:
                    data = json.loads(decrypt(raw["data"], self.aes))
                    if "module" in data and "info" in data["module"]:
                        types[data["module"]["id"]] = data["module"]["device"]
                except Exception:
                    pass
        except Exception as exc:
            _LOGGER.error("Failed to fetch device types: %s", exc)
        return types

    @property
    def lights(self):
        return [d for d in self.devices
                if self._entity_types.get(d.id) != OPEN_CLOSE_DEVICE_TYPE]

    @property
    def covers(self):
        return [d for d in self.devices
                if self._entity_types.get(d.id) == OPEN_CLOSE_DEVICE_TYPE]


def get_or_create_hub(hass, mac, email, password) -> TypedHub:
    """Return a cached TypedHub for this MAC, creating it if needed."""
    hass.data.setdefault(DOMAIN, {})
    key = mac.replace(":", "").upper()
    if key not in hass.data[DOMAIN]:
        hass.data[DOMAIN][key] = TypedHub(mac, email, password)
    return hass.data[DOMAIN][key]


def setup(hass, config):  # noqa
    return True
