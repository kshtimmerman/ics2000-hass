"""Platform for cover (curtains/blinds) integration."""
from __future__ import annotations

import logging
import time
import threading

import voluptuous as vol

from typing import Any

import homeassistant.helpers.config_validation as cv
from homeassistant.components.cover import CoverEntity, CoverEntityFeature, PLATFORM_SCHEMA
from homeassistant.const import CONF_PASSWORD, CONF_MAC, CONF_EMAIL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from . import get_or_create_hub

_LOGGER = logging.getLogger(__name__)

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend({
    vol.Required(CONF_MAC): cv.string,
    vol.Required(CONF_EMAIL): cv.string,
    vol.Required(CONF_PASSWORD): cv.string,
    vol.Optional('tries'): cv.positive_int,
    vol.Optional('sleep'): cv.positive_int,
})


def repeat(tries: int, sleep: int, callable_function, **kwargs):
    _LOGGER.info(f'Function repeat called in thread {threading.current_thread().name}')
    qualname = getattr(callable_function, '__qualname__')
    for i in range(0, tries):
        _LOGGER.info(f'Try {i + 1} of {tries} on {qualname}')
        callable_function(**kwargs)
        time.sleep(sleep if i != tries - 1 else 0)


def setup_platform(
        hass: HomeAssistant,
        config: ConfigType,
        add_entities: AddEntitiesCallback,
        discovery_info: DiscoveryInfoType | None = None  # noqa
) -> None:
    """Set up the ICS2000 Cover platform."""
    hub = get_or_create_hub(
        hass,
        config[CONF_MAC],
        config[CONF_EMAIL],
        config[CONF_PASSWORD],
    )

    if not hub.connected:
        _LOGGER.error("Could not connect to ICS2000 hub")
        return

    add_entities(KlikAanKlikUitCover(
        device=device,
        tries=int(config.get('tries', 1)),
        sleep=int(config.get('sleep', 3)),
    ) for device in hub.covers)


class KlikAanKlikUitCover(CoverEntity):
    """Representation of a KlikAanKlikUit curtain/blind."""

    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE

    def __init__(self, device, tries: int, sleep: int) -> None:
        self.tries = tries
        self.sleep = sleep
        self._name = device.name
        self._id = device.id
        self._hub = device.hub
        self._is_closed: bool | None = None
        self.unique_id = f'kaku-cover-{device.id}'

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_closed(self) -> bool | None:
        return self._is_closed

    def update(self) -> None:
        status = self._hub.get_device_status(self._id)
        if status:
            self._is_closed = status[0] != 1

    def open_cover(self, **kwargs: Any) -> None:
        threading.Thread(
            name=f'kakuopen{self._id}',
            target=repeat,
            kwargs={
                'tries': self.tries,
                'sleep': self.sleep,
                'callable_function': self._hub.turn_on,
                'entity': self._id,
            },
        ).start()
        self._is_closed = False

    def close_cover(self, **kwargs: Any) -> None:
        threading.Thread(
            name=f'kakuclose{self._id}',
            target=repeat,
            kwargs={
                'tries': self.tries,
                'sleep': self.sleep,
                'callable_function': self._hub.turn_off,
                'entity': self._id,
            },
        ).start()
        self._is_closed = True
