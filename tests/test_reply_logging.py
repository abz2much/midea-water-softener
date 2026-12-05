"""At debug level, each reply from the softener is logged as hex.

The decoded values alone cannot become a test fixture; the raw reply can. Both
paths log it, with the path and the frame it answers.
"""
from __future__ import annotations

import logging

from custom_components.midea_water_softener.device import WaterSoftenerDevice
from custom_components.midea_water_softener.message import build_query, build_set_inlet

from .conftest import SEND, send_reply, status_packet
from .test_local_fallback import FakeLocal

DEVICE_LOGGER = "custom_components.midea_water_softener.device"
STATUS = status_packet({7: 80})


async def test_a_local_reply_is_logged_as_hex(make_session, make_cloud, caplog):
    cloud = make_cloud(make_session({}))
    device = WaterSoftenerDevice(cloud, 123456, "Test softener", local=FakeLocal(STATUS))

    with caplog.at_level(logging.DEBUG, logger=DEVICE_LOGGER):
        await device.refresh_status()

    lines = [r.getMessage() for r in caplog.records if r.name == DEVICE_LOGGER]
    assert any(
        "local" in line and build_query().hex() in line and bytes(STATUS).hex() in line
        for line in lines
    ), lines


async def test_a_cloud_reply_is_logged_as_hex(make_session, make_cloud, caplog):
    cloud = make_cloud(make_session({SEND: [send_reply(STATUS)]}))
    await cloud.login()
    device = WaterSoftenerDevice(cloud, 123456, "Test softener")

    with caplog.at_level(logging.DEBUG, logger=DEVICE_LOGGER):
        await device.refresh_status()

    lines = [r.getMessage() for r in caplog.records if r.name == DEVICE_LOGGER]
    assert any(
        "cloud" in line and build_query().hex() in line and bytes(STATUS).hex() in line
        for line in lines
    ), lines


async def test_a_write_reply_is_logged_too(make_session, make_cloud, caplog):
    cloud = make_cloud(make_session({}))
    ack = b"\xaa\x0b\xed\x00\x00\x00\x00\x00\x00\x02\x15\x00"
    device = WaterSoftenerDevice(cloud, 123456, "Test softener", local=FakeLocal(ack))

    with caplog.at_level(logging.DEBUG, logger=DEVICE_LOGGER):
        await device._request(build_set_inlet(True), write=True)

    lines = [r.getMessage() for r in caplog.records if r.name == DEVICE_LOGGER]
    assert any(build_set_inlet(True).hex() in line and ack.hex() in line for line in lines), lines
