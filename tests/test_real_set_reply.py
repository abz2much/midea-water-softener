"""A real reply to a set command from a QS2476-90, captured over the local network.

Captured on 5 Dec 2026 with v1.1.1's debug log, by setting the hardness to the
412 ppm it already had, so nothing changed on the softener. Like the status
reply, it holds no identifiers.

The softener answers a set command with its whole status: message type 0x02
(set) and body type 0x15, then the same status bytes a query reply has.
"""
from __future__ import annotations

from custom_components.midea_water_softener.device import WaterSoftenerDevice
from custom_components.midea_water_softener.message import (
    build_set_hardness,
    parse_response,
)

from .test_local_fallback import FakeLocal
from .test_real_status_reply import REPLY as STATUS_REPLY

SENT = bytes.fromhex("aa12ed000000000000021501010001009c014a")
REPLY = bytes.fromhex(
    "aa3fed00000000000002150100010229005f0000009c0102020000001700000102"
    "000057100000080c0000000000000000000000000000000000000001710089"
)


def test_our_hardness_command_is_the_one_the_softener_accepted():
    assert build_set_hardness(412) == SENT


def test_the_reply_is_the_status_under_the_set_body_type():
    assert REPLY[9] == 0x02  # message type: set
    assert REPLY[10] == 0x15  # body type: set
    # After the body type, the same bytes as the query reply, checksum aside.
    assert REPLY[11:-1] == STATUS_REPLY[11:-1]
    assert (sum(REPLY[1:]) & 0xFF) == 0


def test_the_status_decoder_leaves_a_set_reply_alone():
    """Its message type (set) and body type (0x15) both keep it from being read as
    status. The integration asks for the status again after a set instead."""
    assert parse_response(REPLY) is None


async def test_the_real_reply_counts_as_a_confirmed_command(make_session, make_cloud):
    local = FakeLocal(REPLY)
    device = WaterSoftenerDevice(
        make_cloud(make_session({})), 123456, "Test softener", local=local
    )

    await device.set_hardness(412)  # raises if the reply is taken as a failure

    assert local.sent == [SENT]
