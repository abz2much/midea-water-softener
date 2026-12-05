"""Every set command's bytes, checked against midea-local's own 0xED encoder.

midea-local builds the same EDNewSetParamPack commands, copied from the Lua
protocol file's setbytes calls. It is a second source, so these tests catch a
wrong parameter code, a swapped byte or a value in the wrong slot, which tests
built from message.py itself would copy.
"""
from __future__ import annotations

import pytest
from midealocal.devices.ed.message import MessageNewSet

from custom_components.midea_water_softener import message
from custom_components.midea_water_softener.const import DEVICE_TYPE

HEADER_LENGTH = 10


def _reference(**fields) -> bytes:
    """midea-local's set body (body type 0x15, then the packs) for these fields."""
    reference = MessageNewSet(protocol_version=0)
    for name, value in fields.items():
        setattr(reference, name, value)
    return bytes(reference.body)


def _body(frame: bytes) -> bytes:
    """The body of one of our frames: after the 10-byte header, before the checksum."""
    return frame[HEADER_LENGTH:-1]


@pytest.mark.parametrize(
    ("frame", "reference"),
    [
        pytest.param(message.build_set_soften(True), {"soften": True}, id="soften on"),
        pytest.param(message.build_set_soften(False), {"soften": False}, id="soften off"),
        pytest.param(message.build_set_inlet(True), {"water_way": True}, id="inlet on"),
        pytest.param(message.build_set_inlet(False), {"water_way": False}, id="inlet off"),
        pytest.param(
            message.build_set_anti_leakage(True),
            {"leak_water_protection": True},
            id="anti-leakage on",
        ),
        pytest.param(
            message.build_set_anti_leakage(False),
            {"leak_water_protection": False},
            id="anti-leakage off",
        ),
        pytest.param(
            message.build_set_leak_limit(True, 500),
            {"leak_water_protection": True, "leak_water_protection_value": 500},
            id="leak limit, protection on",
        ),
        pytest.param(
            message.build_set_leak_limit(False, 2550),
            {"leak_water_protection": False, "leak_water_protection_value": 2550},
            id="leak limit, protection off",
        ),
        # 300 ppm needs both addition bytes.
        pytest.param(message.build_set_hardness(300), {"water_hardness": 300}, id="hardness"),
        pytest.param(
            message.build_set_regen_interval(7), {"flushing_days": 7}, id="regeneration interval"
        ),
        # Different hour and minute, so a swap shows.
        pytest.param(
            message.build_set_regen_time(2, 30),
            {"timing_regeneration_hour": 2, "timing_regeneration_min": 30},
            id="regeneration time",
        ),
        pytest.param(message.build_regen_now(), {"regeneration": True}, id="regenerate now"),
    ],
)
def test_set_command_matches_midea_local(frame: bytes, reference: dict) -> None:
    assert _body(frame).hex() == _reference(**reference).hex()


@pytest.mark.parametrize(
    "frame",
    [
        message.build_set_soften(True),
        message.build_set_hardness(300),
        message.build_set_regen_time(23, 59),
        message.build_regen_now(),
    ],
)
def test_set_frame_has_a_valid_header_and_checksum(frame: bytes) -> None:
    assert frame[0] == 0xAA
    assert frame[1] == len(frame) - 1
    assert frame[2] == DEVICE_TYPE
    assert frame[9] == 0x02  # message type: set
    assert (sum(frame[1:]) & 0xFF) == 0
