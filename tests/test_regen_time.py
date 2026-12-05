"""The Regeneration Time entity's value, read from the status."""
from __future__ import annotations

import datetime
from unittest.mock import MagicMock

import pytest

from custom_components.midea_water_softener.const import ATTR_REGEN_HOUR, ATTR_REGEN_MIN
from custom_components.midea_water_softener.time import RegenTimeEntity


def _entity(data: dict) -> RegenTimeEntity:
    coordinator = MagicMock()
    coordinator.data = data
    entry = MagicMock(entry_id="entry1", data={"device_id": 123456})
    entry.unique_id = "123456"
    return RegenTimeEntity(coordinator, entry)


def test_the_value_is_the_hour_and_minute_from_the_status():
    entity = _entity({ATTR_REGEN_HOUR: 2, ATTR_REGEN_MIN: 30})
    assert entity.native_value == datetime.time(2, 30)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({ATTR_REGEN_MIN: 30}, id="no hour"),
        pytest.param({ATTR_REGEN_HOUR: 2}, id="no minute"),
        pytest.param({ATTR_REGEN_HOUR: None, ATTR_REGEN_MIN: 30}, id="hour unknown"),
    ],
)
def test_the_value_is_unknown_without_both_hour_and_minute(data):
    assert _entity(data).native_value is None
