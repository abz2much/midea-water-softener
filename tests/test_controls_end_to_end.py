"""Every control, used through Home Assistant, sends the right command.

The integration is set up for real on the cloud path. Each test calls a Home
Assistant service and decrypts the frame that reached transparent/send, so a
control wired to the wrong command, or given the wrong value, fails here.
test_set_commands.py checks the command bytes themselves against midea-local.
"""
from __future__ import annotations

import datetime
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant.common import MockConfigEntry

from custom_components.midea_water_softener import message
from custom_components.midea_water_softener.const import DOMAIN

from .conftest import LOGIN, SEND, login_ok, send_reply, sent_frames, status_packet

PKG = "custom_components.midea_water_softener"
# Status flags in body[51]: bit2 anti-leakage on, bit4 inlet on.
STATUS = status_packet({7: 80, 8: 50, 51: 0x14})


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Let Home Assistant find the integration in custom_components/."""


@pytest.fixture
async def session(hass, make_session):
    """The integration, set up on the cloud path; returns the fake cloud session."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="123456",
        title="Test softener",
        data={
            "account": "user@example.com",
            "password": "fake-password",
            "server": "MSmartHome (Global)",
            "device_id": 123456,
            "device_name": "Test softener",
            "scan_interval": 45,
        },
    )
    entry.add_to_hass(hass)
    fake = make_session({LOGIN: [login_ok()], SEND: [send_reply(STATUS)] * 10})
    with patch(f"{PKG}.async_get_clientsession", return_value=fake):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    fake.bodies.clear()
    return fake


@pytest.mark.parametrize(
    ("domain", "service", "entity_id", "data", "expected"),
    [
        pytest.param(
            "switch", "turn_on", "switch.test_softener_soft_water", {},
            message.build_set_soften(True), id="soft water on",
        ),
        pytest.param(
            "switch", "turn_off", "switch.test_softener_soft_water", {},
            message.build_set_soften(False), id="soft water off",
        ),
        pytest.param(
            "switch", "turn_on", "switch.test_softener_inlet", {},
            message.build_set_inlet(True), id="inlet on",
        ),
        pytest.param(
            "switch", "turn_off", "switch.test_softener_inlet", {},
            message.build_set_inlet(False), id="inlet off",
        ),
        pytest.param(
            "switch", "turn_on", "switch.test_softener_anti_leakage_reminder", {},
            message.build_set_anti_leakage(True), id="anti-leakage reminder on",
        ),
        pytest.param(
            "switch", "turn_off", "switch.test_softener_anti_leakage_reminder", {},
            message.build_set_anti_leakage(False), id="anti-leakage reminder off",
        ),
        pytest.param(
            "number", "set_value", "number.test_softener_hardness_setting", {"value": 300},
            message.build_set_hardness(300), id="hardness",
        ),
        pytest.param(
            "number", "set_value", "number.test_softener_regeneration_interval", {"value": 7},
            message.build_set_regen_interval(7), id="regeneration interval",
        ),
        pytest.param(
            # The status says protection is on, so the limit keeps it on.
            "number", "set_value", "number.test_softener_anti_leakage_limit", {"value": 500},
            message.build_set_leak_limit(True, 500), id="anti-leakage limit",
        ),
        pytest.param(
            "time", "set_value", "time.test_softener_regeneration_time",
            {"time": datetime.time(2, 30)},
            message.build_set_regen_time(2, 30), id="regeneration time",
        ),
        pytest.param(
            "button", "press", "button.test_softener_regenerate_now", {},
            message.build_regen_now(), id="regenerate now",
        ),
    ],
)
async def test_control_sends_its_command(
    hass, session, domain, service, entity_id, data, expected
):
    await hass.services.async_call(
        domain, service, {"entity_id": entity_id, **data}, blocking=True
    )
    await hass.async_block_till_done()

    frames = sent_frames(session)
    # The command first, then the status query of the refresh it asks for.
    assert frames[0].hex() == expected.hex()
    assert frames[1:] and frames[1].hex() == message.build_query().hex()
