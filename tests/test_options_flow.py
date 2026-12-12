"""Tests for the options flow."""

from unittest.mock import patch

import pytest
from homeassistant.const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.victorsmartkill.const import DOMAIN

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_options_flow_shows_and_saves_options(hass: HomeAssistant) -> None:
    """The options dialog shows the saved values and keeps options not in the form."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="user@example.com",
        unique_id="user@example.com",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
        options={Platform.SENSOR: False, CONF_SCAN_INTERVAL: 5, "kept": "yes"},
    )
    entry.add_to_hass(hass)

    with patch("victor_smart_kill.VictorApi.get_traps", return_value=[]):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["type"] is FlowResultType.FORM
        defaults = {str(key): key.default() for key in result["data_schema"].schema}
        assert defaults == {
            Platform.BINARY_SENSOR: True,
            Platform.SENSOR: False,
            CONF_SCAN_INTERVAL: 5,
        }

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={Platform.BINARY_SENSOR: False, Platform.SENSOR: True},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        Platform.BINARY_SENSOR: False,
        Platform.SENSOR: True,
        CONF_SCAN_INTERVAL: 5,
        "kept": "yes",
    }
