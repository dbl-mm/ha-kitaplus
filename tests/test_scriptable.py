"""The Scriptable widget finds the sensors by their attributes. Renaming one would silently empty it."""

from contextlib import ExitStack

from homeassistant.core import HomeAssistant

from .common import setup_integration


async def test_the_attributes_the_scriptable_widget_relies_on_exist(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-10-29T10:00:00")
    event = {"id": 1, "name": "Elternabend", "startdatum": "2026-11-02T19:30:00"}
    with ExitStack() as stack:
        await setup_integration(hass, stack, async_get_events=[event])
        states = {state.entity_id: state.attributes for state in hass.states.async_all()}

    assert {"id", "datum", "titel", "text", "attachments", "nur_elternbeirat"} <= set(
        states["sensor.kitaplus_bulletin_board"]["posts"][0]
    )
    assert {"datum", "titel", "zeit", "beschreibung", "schliesstag"} <= set(
        states["sensor.kitaplus_upcoming_dates"]["entries"][0]
    )
    assert {"id", "datum", "titel", "text", "frist", "attachments"} <= set(
        states["sensor.kitaplus_mailbox"]["messages"][0]
    )
    assert any("offered" in attributes for attributes in states.values())
