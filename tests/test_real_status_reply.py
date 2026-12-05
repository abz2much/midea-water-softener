"""A real status reply from a QS2476-90, captured over the local network.

Captured on 5 Dec 2026 with v1.1.1's debug log ("Reply via local to ...").
It holds no identifiers: the header's ID bytes are zero and the body is status
values. The other status tests use made-up packets; this one checks the decoder
against bytes the softener really sends, and against two independent readings
of them: what the live integration showed for that poll, and midea-local.
"""
from __future__ import annotations

from midealocal.devices.ed.message import MessageEDResponse

from custom_components.midea_water_softener.device import WaterSoftenerDevice
from custom_components.midea_water_softener.message import build_query

from .test_local_fallback import FakeLocal

QUERY = bytes.fromhex("aa0ded0000000000000301010100")
REPLY = bytes.fromhex(
    "aa3fed00000000000003090100010229005f0000009c0102020000001700000102"
    "000057100000080c0000000000000000000000000000000000000001710094"
)

# Logged by the live coordinator for the same poll ("refresh_status returned").
LIVE_VALUES = {
    "soft_water_remaining": 513,
    "flow_rate": 0,
    "salt_remaining": 95,
    "device_status": "standby",
    "water_consumption_total": 4183,
    "use_days": 23,
    "regen_seconds_remaining": 0,
    "soften": True,
    "inlet": True,
    "anti_leakage": False,
    "leak_threshold": 0,
    "leak_detected": False,
    "hardness": 412,
    "regen_interval": 2,
    "regen_hour": 2,
    "regen_min": 0,
    "regenerating": False,
    "standby": True,
    "error": 0,
}


def test_the_reply_answers_our_status_query():
    assert build_query() == QUERY


async def test_the_real_reply_decodes_to_what_the_live_softener_showed(
    make_session, make_cloud
):
    device = WaterSoftenerDevice(
        make_cloud(make_session({})), 123456, "Test softener", local=FakeLocal(REPLY)
    )
    values = await device.refresh_status()
    assert {key: values[key] for key in LIVE_VALUES} == LIVE_VALUES


async def test_the_real_reply_decodes_as_midea_local_reads_it(make_session, make_cloud):
    device = WaterSoftenerDevice(
        make_cloud(make_session({})), 123456, "Test softener", local=FakeLocal(REPLY)
    )
    ours = await device.refresh_status()
    theirs = MessageEDResponse(bytearray(REPLY))

    assert ours["soft_water_remaining"] == theirs.soft_available
    assert ours["flow_rate"] == theirs.velocity
    assert ours["salt_remaining"] == theirs.left_salt
    # midea-local scales the total to cubic metres; we keep the raw count.
    assert ours["water_consumption_total"] == round(theirs.water_consumption_big * 100)
    assert ours["use_days"] == theirs.use_days
    assert ours["regen_seconds_remaining"] == theirs.regeneration_left_seconds
    assert ours["soften"] == theirs.soften
    assert ours["inlet"] == theirs.water_way
    assert ours["anti_leakage"] == theirs.leak_water_protection
    assert ours["leak_threshold"] == theirs.leak_water_protection_value
    assert ours["leak_detected"] == theirs.leak_water
    assert ours["hardness"] == theirs.water_hardness
    assert ours["regen_interval"] == theirs.flushing_days
    assert ours["regen_hour"] == theirs.timing_regeneration_hour
    assert ours["regen_min"] == theirs.timing_regeneration_min
    assert ours["regenerating"] == theirs.regeneration
    assert ours["standby"] == theirs.rsj_stand_by
    assert ours["error"] == theirs.error
