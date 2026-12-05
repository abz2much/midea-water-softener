"""Error paths with no test before: a failed poll, a broken login or reply, and
a midea-local failure while the config flow tests the key pairs."""
from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.midea_water_softener.cloud import MSmartHomeCloud
from custom_components.midea_water_softener.coordinator import (
    WaterSoftenerCoordinator,
)
from custom_components.midea_water_softener.local import LocalUnavailable

from .conftest import LOGIN, SEND, login_ok, send_reply
from .test_config_flow_local import (
    HOST,
    KEY_1,
    KEY_2,
    TOKEN_1,
    TOKEN_2,
    TRANSPORT_PATCH,
    FakeTransport,
    _submit,
    _to_local_step,
    token_reply,
)

DEVICE = 123456
CLOUD_LOGGER = "custom_components.midea_water_softener.cloud"
COORDINATOR_LOGGER = "custom_components.midea_water_softener.coordinator"


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Let Home Assistant find the integration in custom_components/."""


# ---------------------------------------------------------------- coordinator


def _coordinator(refresh: AsyncMock) -> WaterSoftenerCoordinator:
    device = MagicMock()
    device.name = "Test softener"
    device._device_id = DEVICE
    device.refresh_status = refresh
    return WaterSoftenerCoordinator(MagicMock(), MagicMock(), device)


async def test_an_unexpected_error_fails_the_poll_and_logs_the_traceback(caplog):
    coordinator = _coordinator(AsyncMock(side_effect=KeyError("surprise")))

    with caplog.at_level(logging.ERROR, logger=COORDINATOR_LOGGER), pytest.raises(
        UpdateFailed, match="Unexpected error"
    ):
        await coordinator._async_update_data()

    [record] = [r for r in caplog.records if r.name == COORDINATOR_LOGGER]
    assert record.levelno == logging.ERROR
    assert "Test softener" in record.getMessage()
    assert "KeyError: 'surprise'" in record.getMessage()


async def test_no_reply_fails_the_poll_and_names_the_device(caplog):
    coordinator = _coordinator(AsyncMock(return_value=None))

    with caplog.at_level(logging.WARNING, logger=COORDINATOR_LOGGER), pytest.raises(
        UpdateFailed, match="'Test softener'.*did not respond"
    ):
        await coordinator._async_update_data()

    assert "did not respond" in caplog.text


# ---------------------------------------------------------------- login


def _login_with(**data) -> dict:
    """A good login reply with some fields replaced (None drops the field)."""
    reply = login_ok()
    for key, value in data.items():
        if value is None:
            reply["data"].pop(key)
        else:
            reply["data"][key] = value
    return reply


@pytest.mark.parametrize(
    ("change", "logged"),
    [
        pytest.param(
            {"accessToken": "00" * 16}, "Could not set session AES keys", id="key does not decrypt"
        ),
        pytest.param(
            {"randomData": None}, "missing 'accessToken' or 'randomData'", id="no randomData"
        ),
    ],
)
async def test_a_login_without_a_session_key_does_not_raise_but_sends_fail(
    make_session, make_cloud, caplog, change, logged
):
    session = make_session({LOGIN: [_login_with(**change)], SEND: [send_reply()]})
    cloud = make_cloud(session)

    with caplog.at_level(logging.WARNING, logger=CLOUD_LOGGER):
        await cloud.login()  # does not raise
        assert not cloud.is_logged_in
        assert logged in caplog.text

        assert await cloud.send_command(DEVICE, b"\x01") is None

    assert "Cannot send command" in caplog.text
    # Nothing reached the cloud: the frame could not be encrypted.
    assert session.count(SEND) == 0


# ---------------------------------------------------------------- replies


async def test_a_reply_without_a_reply_field_is_none(make_session, make_cloud, caplog):
    cloud = make_cloud(make_session({SEND: [{"code": 0, "data": {"other": 1}}]}))
    await cloud.login()

    with caplog.at_level(logging.WARNING, logger=CLOUD_LOGGER):
        assert await cloud.send_command(DEVICE, b"\x01") is None
    assert "no reply field" in caplog.text


async def test_a_reply_that_does_not_decrypt_is_none(make_session, make_cloud, caplog):
    cloud = make_cloud(make_session({SEND: [{"code": 0, "data": {"reply": "00" * 16}}]}))
    await cloud.login()

    with caplog.at_level(logging.WARNING, logger=CLOUD_LOGGER):
        assert await cloud.send_command(DEVICE, b"\x01") is None
    assert "Failed to decode reply" in caplog.text


# ---------------------------------------------------------------- config flow


async def test_midea_local_failing_on_a_pair_stops_the_test(hass, make_session):
    """LocalUnavailable means midea-local is broken, so no other pair is tried."""
    made = []

    class Broken(FakeTransport):
        def __init__(self, host, device_id, token, key, **kwargs) -> None:
            made.append(token)

        async def send(self, frame: bytes) -> bytes:
            raise LocalUnavailable("midea-local changed")

    with patch(TRANSPORT_PATCH, Broken):
        result, _, patcher = await _to_local_step(
            hass,
            make_session,
            [token_reply(1, TOKEN_1, KEY_1), token_reply(2, TOKEN_2, KEY_2)],
        )
        result = await _submit(hass, result, HOST)
        patcher.stop()

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "local_unavailable"}
    assert made == [TOKEN_1]


async def test_midea_local_failing_on_the_key_fetch_shows_an_error(hass, make_session):
    fetch = AsyncMock(side_effect=LocalUnavailable("midea-local changed"))
    with patch.object(MSmartHomeCloud, "get_keys", fetch), patch(TRANSPORT_PATCH, FakeTransport):
        result, _, patcher = await _to_local_step(hass, make_session, [])
        result = await _submit(hass, result, HOST)
        patcher.stop()

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "local_unavailable"}


async def test_the_cloud_failing_on_the_key_fetch_shows_an_error(hass, make_session):
    with patch(TRANSPORT_PATCH, FakeTransport):
        result, _, patcher = await _to_local_step(
            hass, make_session, [aiohttp.ClientConnectionError("down")]
        )
        result = await _submit(hass, result, HOST)
        patcher.stop()

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "token_failed"}
