"""Tests for the repair issue that warns about the Victor cloud shutdown."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

import custom_components.victorsmartkill as integration
from custom_components.victorsmartkill.const import DOMAIN

ISSUE_ID = "cloud_shutdown"
TRANSLATIONS = Path(integration.__file__).parent / "translations"

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    pytest.mark.xfail(strict=True, reason="The warning is not implemented yet"),
]


def _entry(hass: HomeAssistant, username: str) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=username,
        unique_id=username,
        data={CONF_USERNAME: username, CONF_PASSWORD: "secret"},
    )
    entry.add_to_hass(hass)
    return entry


def _issue(hass: HomeAssistant) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_ID)


async def test_issue_created_when_cloud_is_gone(hass: HomeAssistant) -> None:
    """The warning must show even when setup cannot reach the cloud."""
    entry = _entry(hass, "user@example.com")
    with patch(
        "victor_smart_kill.VictorApi.get_traps", side_effect=OSError("cloud gone")
    ) as get_traps:
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    get_traps.assert_called()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    issue = _issue(hass)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert not issue.is_fixable
    assert issue.translation_key == ISSUE_ID
    assert issue.learn_more_url.endswith("#end-of-life-victor-cloud-shutdown")


async def test_issue_created_when_cloud_works(hass: HomeAssistant) -> None:
    """The warning shows during normal operation."""
    entry = _entry(hass, "user@example.com")
    with patch("victor_smart_kill.VictorApi.get_traps", return_value=[]):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert _issue(hass) is not None


async def test_issue_removed_with_last_entry_only(hass: HomeAssistant) -> None:
    """One issue for the domain, removed when the last entry is removed."""
    first = _entry(hass, "first@example.com")
    second = _entry(hass, "second@example.com")
    with patch("victor_smart_kill.VictorApi.get_traps", return_value=[]):
        await hass.config_entries.async_setup(first.entry_id)
        await hass.async_block_till_done()

    assert second.state is ConfigEntryState.LOADED
    assert len(ir.async_get(hass).issues) == 1

    await hass.config_entries.async_remove(first.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass) is not None

    await hass.config_entries.async_remove(second.entry_id)
    await hass.async_block_till_done()
    assert _issue(hass) is None


async def test_ignored_issue_survives_reload_but_not_readding(
    hass: HomeAssistant,
) -> None:
    """Ignoring lasts through reloads; adding the integration again warns anew."""
    entry = _entry(hass, "user@example.com")
    with patch("victor_smart_kill.VictorApi.get_traps", return_value=[]):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        ir.async_ignore_issue(hass, DOMAIN, ISSUE_ID, ignore=True)

        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert _issue(hass).dismissed_version is not None

        await hass.config_entries.async_remove(entry.entry_id)
        await hass.async_block_till_done()
        assert _issue(hass) is None

        readded = _entry(hass, "user@example.com")
        await hass.config_entries.async_setup(readded.entry_id)
        await hass.async_block_till_done()

    issue = _issue(hass)
    assert issue is not None
    assert issue.dismissed_version is None


@pytest.mark.parametrize("language", ["en", "nb", "sv"])
def test_issue_translated(language: str) -> None:
    """Every language file has a title and description for the warning."""
    strings = json.loads((TRANSLATIONS / f"{language}.json").read_text("utf-8"))
    issue = strings["issues"][ISSUE_ID]
    assert issue["title"]
    assert issue["description"]
