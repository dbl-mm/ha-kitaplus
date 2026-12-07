"""Entity states, attributes, calendars and the midnight refresh, at fixed times."""

from contextlib import ExitStack
from datetime import datetime, timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.kitaplus.calendar import _parse, _to_event
from custom_components.kitaplus.helpers import pending_replies

from .common import make_entry, meal_day, setup_integration
from .conftest import load


@pytest.fixture
def stack():
    with ExitStack() as s:
        yield s


def at(freezer, text: str) -> None:
    """Freeze at a local time of the Home Assistant test time zone."""
    freezer.move_to(dt_util.parse_datetime(text).replace(tzinfo=dt_util.get_default_time_zone()))


async def test_meals_today_and_tomorrow_are_ordered(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    await setup_integration(hass, stack)
    today = hass.states.get("sensor.vorname_1_meal_today")
    tomorrow = hass.states.get("sensor.vorname_1_meal_tomorrow")
    assert today.state not in ("unknown", "Nothing ordered")
    assert tomorrow.state not in ("unknown", "Nothing ordered")
    assert today.attributes["offered"][0]["bestellt"] is True
    assert hass.states.get("binary_sensor.vorname_1_nothing_ordered_tomorrow").state == "off"


async def test_nothing_ordered_tomorrow_is_reported_as_problem(hass, stack, freezer) -> None:
    at(freezer, "2026-06-14T10:00:00")  # tomorrow = 2026-06-15: offered, but not ordered
    await setup_integration(hass, stack)
    assert hass.states.get("sensor.vorname_1_meal_tomorrow").state == "Nothing ordered"
    problem = hass.states.get("binary_sensor.vorname_1_nothing_ordered_tomorrow")
    assert problem.state == "on"
    assert "can_still_order" in problem.attributes


async def test_day_without_meals_is_unknown_not_a_problem(hass, stack, freezer) -> None:
    at(freezer, "2026-06-15T10:00:00")  # tomorrow = 2026-06-16: nothing offered
    await setup_integration(hass, stack)
    assert hass.states.get("sensor.vorname_1_meal_tomorrow").state == "unknown"
    assert hass.states.get("binary_sensor.vorname_1_nothing_ordered_tomorrow").state == "off"


async def test_closure_days_drive_the_closed_sensors(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    closure = {
        "id": 1,
        "name": "Schließtag",
        "istSchliesstag": True,
        "istFeiertag": False,
        "startdatum": "2026-06-14T00:00:00",
        "enddatum": "2026-06-14T23:59:00",
    }
    await setup_integration(hass, stack, async_get_events=[closure])
    assert hass.states.get("binary_sensor.kitaplus_closed_today").state == "off"
    assert hass.states.get("binary_sensor.kitaplus_closed_tomorrow").state == "on"


async def test_midnight_moves_today_and_tomorrow_without_a_new_poll(hass, stack, freezer) -> None:
    at(freezer, "2026-06-14T23:59:00")
    closure = {
        "id": 1,
        "istSchliesstag": True,
        "startdatum": "2026-06-15T00:00:00",
        "enddatum": "2026-06-15T23:59:00",
    }
    await setup_integration(hass, stack, async_get_events=[closure])
    assert hass.states.get("binary_sensor.kitaplus_closed_today").state == "off"
    assert hass.states.get("binary_sensor.kitaplus_closed_tomorrow").state == "on"

    freezer.tick(timedelta(minutes=2))  # 00:01 on the 15th, no coordinator refresh happened
    async_fire_time_changed(hass, dt_util.now() + timedelta(seconds=10))
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.kitaplus_closed_today").state == "on"


async def test_balance_board_mailbox_and_pending_replies(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    pending = [
        {
            "id": 7,
            "istBeantwortet": False,
            "abrufDatum": "2026-06-12T08:00:00",
            "nachricht": {
                "titel": "Bitte bestätigen",
                "istBestaetigungspflichtig": True,
                "rueckmeldefrist": "2026-06-20T00:00:00",
            },
        }
    ]
    await setup_integration(hass, stack, async_get_messages=pending)
    assert float(hass.states.get("sensor.kitaplus_meal_account_balance").state) == 25.0
    assert hass.states.get("sensor.kitaplus_mailbox").state == "1"
    assert hass.states.get("sensor.kitaplus_pending_replies").state == "1"
    assert hass.states.get("sensor.kitaplus_pending_replies").attributes["messages"][0]["frist"]
    board = hass.states.get("sensor.kitaplus_bulletin_board")
    assert board.state and len(board.attributes["posts"]) == 5


async def test_long_texts_are_not_cut_off(hass, stack) -> None:
    long_text = "Wort " * 1000  # far beyond the old 500 character limit
    posts = [{"id": 1, "datum": "2026-06-12T08:00:00", "titel": "Lang", "text": long_text}]
    messages = [
        {"id": 2, "abrufDatum": "2026-06-12T08:00:00", "nachricht": {"titel": "Lang", "text": long_text}}
    ]
    await setup_integration(hass, stack, async_get_board=posts, async_get_messages=messages)
    assert hass.states.get("sensor.kitaplus_bulletin_board").attributes["posts"][0]["text"] == long_text
    assert hass.states.get("sensor.kitaplus_mailbox").attributes["messages"][0]["text"] == long_text


async def test_balance_accepts_decimal_comma_and_skips_inactive_accounts(hass, stack) -> None:
    accounts = [
        {"id": 1, "istAktiv": True, "kontostand": "12,50"},
        {"id": 2, "istAktiv": False, "kontostand": "99.00"},
        {"id": 3, "istAktiv": True, "kontostand": "kaputt"},
    ]
    await setup_integration(hass, stack, async_get_accounts=accounts)
    balances = [s for s in hass.states.async_all("sensor") if "balance" in s.entity_id]
    assert sorted(s.state for s in balances) == ["12.5", "unknown"]


async def test_calendars_show_appointments_closures_and_ordered_meals(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    closure = {
        "id": 99,
        "name": "Brückentag",
        "istSchliesstag": True,
        "istFeiertag": False,
        "startdatum": "2026-06-19T00:00:00",
        "enddatum": None,  # open ended: shown for its first day, must not crash
    }
    await setup_integration(hass, stack, async_get_events=load("termine")["data"] + [closure])
    start = dt_util.now()
    window = {"start_date_time": start.isoformat(), "end_date_time": (start + timedelta(days=10)).isoformat()}

    async def events(entity_id):
        result = await hass.services.async_call(
            "calendar", "get_events", {"entity_id": entity_id, **window}, blocking=True, return_response=True
        )
        return result[entity_id]["events"]

    assert len(await events("calendar.kitaplus_appointments")) >= 1
    assert [e["summary"] for e in await events("calendar.kitaplus_closures")] == ["Brückentag"]
    assert len(await events("calendar.vorname_1_ordered_meals")) >= 2
    assert hass.states.get("calendar.kitaplus_appointments").state in ("on", "off")


def test_all_day_and_timed_events_are_told_apart() -> None:
    tz = dt_util.get_default_time_zone()
    day = datetime(2026, 6, 14, tzinfo=tz)
    all_day = _to_event("x", day, day.replace(hour=23, minute=59))
    assert (all_day.start, all_day.end) == (day.date(), (day + timedelta(days=1)).date())
    same_midnight = _to_event("x", day, day)  # 00:00 to 00:00 on the same day
    assert same_midnight.end == (day + timedelta(days=1)).date()
    next_midnight = _to_event("x", day, day + timedelta(days=2))
    assert next_midnight.end == (day + timedelta(days=2)).date()
    timed = _to_event("x", day.replace(hour=16), day.replace(hour=18))
    assert isinstance(timed.start, datetime) and timed.description is None
    zero_length = _to_event("x", day.replace(hour=16), day.replace(hour=16))
    assert zero_length.end > zero_length.start


def test_parse_handles_missing_dates_offsets_and_garbage() -> None:
    assert _parse(None) is None
    assert _parse("") is None
    assert _parse("garbage") is None
    assert _parse("2026-06-14").date().isoformat() == "2026-06-14"  # date only
    assert _parse("2026-06-14T10:00:00").tzinfo is not None
    assert _parse("2026-06-14T10:00:00+00:00").utcoffset() == timedelta(0)  # a given offset is kept


def test_entry_helper_has_no_password() -> None:
    assert "password" not in make_entry().data


async def test_an_ordered_meal_without_any_name_does_not_break_the_sensor(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    day = {
        "datum": "2026-06-13T00:00:00",
        "mahlzeitArten": [
            {"name": None, "varianten": [{"name": None, "bestellung": {"istAbbestellt": False}}]}
        ],
    }
    await setup_integration(hass, stack, async_get_meals=[day])
    assert (
        hass.states.get("sensor.vorname_1_meal_today").state == "Ordered"  # ordered, only the name is missing
    )  # nothing to show by name


async def test_closed_sensor_tells_the_reason_for_notifications(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    closure = {
        "id": 1,
        "name": "Brückentag",
        "istSchliesstag": True,
        "startdatum": "2026-06-14T00:00:00",
        "enddatum": "2026-06-14T23:59:00",
    }
    await setup_integration(hass, stack, async_get_events=[closure])
    assert hass.states.get("binary_sensor.kitaplus_closed_tomorrow").attributes["reason"] == "Brückentag"
    assert hass.states.get("binary_sensor.kitaplus_closed_today").attributes["reason"] is None


STATUS_TODAY = "sensor.vorname_1_order_status_today"
STATUS_TOMORROW = "sensor.vorname_1_order_status_tomorrow"


async def test_order_status_has_four_clear_states(hass, stack, freezer) -> None:
    at(freezer, "2026-06-14T10:00:00")
    meals = [
        meal_day("2026-06-14", ordered=True, orderable=False),  # today: ordered
        meal_day("2026-06-15", ordered=False, orderable=True),  # tomorrow: nothing ordered, still possible
    ]
    await setup_integration(hass, stack, async_get_meals=meals)
    assert hass.states.get(STATUS_TODAY).state == "ordered"
    assert hass.states.get(STATUS_TOMORROW).state == "open"
    assert hass.states.get(STATUS_TOMORROW).attributes["options"] == [
        "ordered",
        "open",
        "missed",
        "not_offered",
    ]


async def test_order_status_tells_a_missed_deadline_from_an_open_order(hass, stack, freezer) -> None:
    at(freezer, "2026-06-14T10:00:00")
    meals = [meal_day("2026-06-14", ordered=False, orderable=False)]  # KitaPlus no longer accepts an order
    await setup_integration(hass, stack, async_get_meals=meals)
    assert hass.states.get(STATUS_TODAY).state == "missed"
    assert hass.states.get(STATUS_TOMORROW).state == "not_offered"  # nothing offered on the 15th


async def test_order_status_follows_the_deadline_of_the_next_poll(hass, stack, freezer) -> None:
    """KitaPlus flips `istBestellbar` when the deadline passes; the status follows with the next update."""
    at(freezer, "2026-06-14T08:00:00")
    entry = await setup_integration(
        hass, stack, async_get_meals=[meal_day("2026-06-14", ordered=False, orderable=True)]
    )
    assert hass.states.get(STATUS_TODAY).state == "open"
    from unittest.mock import patch

    from .common import CLIENT

    stack.enter_context(
        patch(
            f"{CLIENT}.async_get_meals", return_value=[meal_day("2026-06-14", ordered=False, orderable=False)]
        )
    )
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(STATUS_TODAY).state == "missed"


async def test_order_status_moves_to_the_next_day_at_midnight(hass, stack, freezer) -> None:
    at(freezer, "2026-06-14T23:59:00")
    meals = [
        meal_day("2026-06-14", ordered=True, orderable=False),
        meal_day("2026-06-15", ordered=False, orderable=True),
    ]
    await setup_integration(hass, stack, async_get_meals=meals)
    assert (hass.states.get(STATUS_TODAY).state, hass.states.get(STATUS_TOMORROW).state) == (
        "ordered",
        "open",
    )
    freezer.tick(timedelta(minutes=2))
    async_fire_time_changed(hass, dt_util.now() + timedelta(seconds=10))
    await hass.async_block_till_done()
    assert hass.states.get(STATUS_TODAY).state == "open"  # the 15th is "today" now, still not ordered


async def test_order_status_names_the_meal_for_compact_tiles(hass, stack, freezer) -> None:
    from unittest.mock import patch

    from .common import CLIENT

    at(freezer, "2026-06-14T10:00:00")
    ordered = meal_day("2026-06-14", ordered=True, orderable=False)
    open_day = meal_day("2026-06-15", ordered=False, orderable=True)
    open_day["mahlzeitArten"][0]["varianten"][0]["name"] = "Pasta"
    entry = await setup_integration(hass, stack, async_get_meals=[ordered, open_day])
    assert hass.states.get(STATUS_TODAY).attributes["meal"] == "Menü"
    assert hass.states.get(STATUS_TOMORROW).attributes["meal"] == "Pasta", "an open day names what is offered"

    stack.enter_context(patch(f"{CLIENT}.async_get_meals", return_value=[]))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(STATUS_TODAY).attributes["meal"] is None, "no meal, no name"


async def test_upcoming_sensor_lists_the_next_entries_and_names_the_first(hass, stack, freezer) -> None:
    at(freezer, "2026-10-29T10:00:00")
    events = [
        {
            "id": 1,
            "name": "Elternabend",
            "startdatum": "2026-11-02T19:30:00",
            "enddatum": "2026-11-02T21:00:00",
        },
        {
            "id": 2,
            "name": "Teamtag",
            "istSchliesstag": True,
            "startdatum": "2026-11-16T00:00:00",
            "enddatum": "2026-11-16T23:59:00",
        },
    ]
    await setup_integration(hass, stack, async_get_events=events)
    state = hass.states.get("sensor.kitaplus_upcoming_dates")
    assert state.state == "Elternabend"
    assert [(e["datum"], e["zeit"], e["schliesstag"]) for e in state.attributes["entries"]] == [
        ("2026-11-02", "19:30", False),
        ("2026-11-16", None, True),
    ]

    from unittest.mock import patch

    from .common import CLIENT

    entry = hass.config_entries.async_entries("kitaplus")[0]
    stack.enter_context(patch(f"{CLIENT}.async_get_events", return_value=[]))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get("sensor.kitaplus_upcoming_dates")
    assert state.state == "unknown" and state.attributes["entries"] == [], (
        "nothing coming up: no state, empty list"
    )


def test_attached_files_are_listed_with_name_and_link_only() -> None:
    from custom_components.kitaplus.sensor import _attachments, _board_short

    files = [
        {"id": 7, "name": "Menüplan  02.11.", "istDateiVorhanden": True, "pfad": "folder/secret.pdf"},
        {"id": 8, "name": "Gelöscht", "istDateiVorhanden": False},
        {"id": 9, "name": None},
        {"id": 10, "name": "x" * 200},
        {"name": "Ohne Id"},
        {"id": 11, "name": "Vierte"},
    ]
    result = _attachments(files, lambda i: f"/api/kitaplus/attachment/e/{i}")
    assert result[0] == {"name": "Menüplan 02.11.", "url": "/api/kitaplus/attachment/e/7"}
    assert len(result) == 3 and len(result[1]["name"]) == 80 and result[2] == {"name": "Ohne Id", "url": None}
    assert _attachments(None, str) == [] and _attachments([], str) == []
    short = _board_short([{"id": 1, "titel": "t", "anhaenge": files}], lambda i: None)
    assert "secret" not in str(short) and short[0]["attachments"][0]["url"] is None


async def test_pending_replies_follow_each_update_and_are_worked_out_once(hass, stack) -> None:
    from unittest.mock import patch

    answered = [
        {"id": 7, "istBeantwortet": True, "nachricht": {"titel": "x", "istBestaetigungspflichtig": True}}
    ]
    open_one = [
        {"id": 8, "istBeantwortet": False, "nachricht": {"titel": "y", "istBestaetigungspflichtig": True}}
    ]
    entry = await setup_integration(hass, stack, async_get_messages=answered)
    assert hass.states.get("sensor.kitaplus_pending_replies").state == "0"
    stack.enter_context(
        patch(
            "custom_components.kitaplus.api.client.KitaPlusClient.async_get_messages", return_value=open_one
        )
    )
    with patch("custom_components.kitaplus.sensor.pending_replies", wraps=pending_replies) as spy:
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert spy.call_count == 1
    state = hass.states.get("sensor.kitaplus_pending_replies")
    assert state.state == "1" and state.attributes["messages"][0]["id"] == 8


# -------------------------------------------------------------------------------- weekends as closed (option)


def _at(freezer, day: str) -> None:
    freezer.move_to(dt_util.parse_datetime(f"{day}T10:00:00").replace(tzinfo=dt_util.get_default_time_zone()))


async def _closed(hass, stack, freezer, day: str, options: dict, language: str = "en", **answers):
    _at(freezer, day)
    hass.config.language = language
    await setup_integration(hass, stack, entry=make_entry(options), **answers)
    entity = "heute_geschlossen" if language == "de" else "closed_today"
    return hass.states.get(f"binary_sensor.kitaplus_{entity}")


async def test_a_weekend_is_not_closed_unless_the_user_says_so(hass, stack, freezer) -> None:
    state = await _closed(hass, stack, freezer, "2026-11-07", {})  # a Saturday
    assert state.state == "off" and state.attributes["reason"] is None


async def test_with_the_option_a_weekend_counts_as_closed_and_says_why(hass, stack, freezer) -> None:
    state = await _closed(hass, stack, freezer, "2026-11-08", {"weekend_closed": True})  # a Sunday
    assert state.state == "on" and state.attributes["reason"] == "Weekend"


async def test_the_weekend_reason_follows_the_language(hass, stack, freezer) -> None:
    state = await _closed(hass, stack, freezer, "2026-11-07", {"weekend_closed": True}, "de")
    assert state.attributes["reason"] == "Wochenende"


async def test_weekdays_stay_open_with_the_option(hass, stack, freezer) -> None:
    state = await _closed(hass, stack, freezer, "2026-11-06", {"weekend_closed": True})  # a Friday
    assert state.state == "off" and state.attributes["reason"] is None


async def test_a_closure_on_a_weekend_names_the_closure_not_the_weekend(hass, stack, freezer) -> None:
    closure = {"id": 1, "name": "Tag der Einheit", "startdatum": "2026-11-07T00:00:00",
               "enddatum": "2026-11-07T00:00:00", "istFeiertag": True}  # fmt: skip
    state = await _closed(
        hass, stack, freezer, "2026-11-07", {"weekend_closed": True}, async_get_events=[closure]
    )
    assert state.state == "on" and state.attributes["reason"] == "Tag der Einheit"


def _kid_with_facility(**extra):
    """The fixture child plus the data the client adds: opening hours Monday to Sunday and maybe contacts."""
    child = dict(load("get_einrichtungen_kinder")["kinder"][0])
    child["oeffnungszeiten"] = [{"von": "07:00", "bis": "16:00"}] * 4 + [
        {"von": "07:00", "bis": "15:00"},
        None,
        None,
    ]
    child.update(extra)
    return [child]


async def test_opening_hours_today_follow_the_weekday(hass, stack, freezer) -> None:
    at(freezer, "2026-11-27T10:00:00")  # a Friday
    await setup_integration(hass, stack, async_get_children=_kid_with_facility())
    friday = hass.states.get("sensor.vorname_1_opening_hours_today")
    assert friday.state == "07:00–15:00"
    assert [d["weekday"] for d in friday.attributes["week"]] == [0, 1, 2, 3, 4]  # the weekend has no hours
    assert friday.attributes["week"][4] == {"weekday": 4, "from": "07:00", "to": "15:00"}


async def test_opening_hours_are_unknown_at_the_weekend_and_closed_on_a_closure_day(
    hass, stack, freezer
) -> None:
    at(freezer, "2026-11-28T10:00:00")  # a Saturday
    await setup_integration(hass, stack, async_get_children=_kid_with_facility())
    assert hass.states.get("sensor.vorname_1_opening_hours_today").state == "unknown"


async def test_a_closure_day_overrides_the_opening_hours(hass, stack, freezer) -> None:
    at(freezer, "2026-11-27T10:00:00")
    closure = {
        "id": 1,
        "istSchliesstag": True,
        "startdatum": "2026-11-27T00:00:00",
        "enddatum": "2026-11-27T00:00:00",
    }
    await setup_integration(hass, stack, async_get_children=_kid_with_facility(), async_get_events=[closure])
    assert hass.states.get("sensor.vorname_1_opening_hours_today").state == "Closed"


async def test_a_child_without_opening_hours_has_an_unknown_state(hass, stack, freezer) -> None:
    at(freezer, "2026-11-27T10:00:00")
    await setup_integration(hass, stack)  # the plain fixture child carries no hours
    state = hass.states.get("sensor.vorname_1_opening_hours_today")
    assert state.state == "unknown" and state.attributes["week"] == []


CONTACTS = [{"name": "Frau Muster", "funktion": "Leitung", "telefon": "01", "email": "a@example.org"}]


async def test_contacts_exist_only_with_the_option_and_are_not_recorded(hass, stack, freezer) -> None:
    at(freezer, "2026-11-27T10:00:00")
    kids = _kid_with_facility(ansprechpartner=CONTACTS)
    await setup_integration(
        hass, stack, entry=make_entry(options={"show_contacts": True}), async_get_children=kids
    )
    state = hass.states.get("sensor.vorname_1_contacts")
    assert state.state == "1" and state.attributes["contacts"] == CONTACTS
    entity = hass.data["sensor"].get_entity("sensor.vorname_1_contacts")
    assert "contacts" in entity._unrecorded_attributes


async def test_without_the_option_there_is_no_contact_sensor(hass, stack, freezer) -> None:
    at(freezer, "2026-11-27T10:00:00")
    await setup_integration(hass, stack, async_get_children=_kid_with_facility())
    assert hass.states.get("sensor.vorname_1_contacts") is None


async def test_switching_the_option_off_removes_the_contact_sensor_again(hass, stack, freezer) -> None:
    from homeassistant.helpers import entity_registry as er

    at(freezer, "2026-11-27T10:00:00")
    kids = _kid_with_facility(ansprechpartner=CONTACTS)
    entry = await setup_integration(
        hass, stack, entry=make_entry(options={"show_contacts": True}), async_get_children=kids
    )
    registry = er.async_get(hass)
    assert registry.async_get("sensor.vorname_1_contacts") is not None
    hass.config_entries.async_update_entry(entry, options={})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get("sensor.vorname_1_contacts") is None
    assert hass.states.get("sensor.vorname_1_contacts") is None


def _children_with_groups() -> list[dict]:
    kids = load("get_einrichtungen_kinder")["kinder"]
    return [{**kids[0], "gruppe": "Sterne", "projektgruppen": ["Liste Rot", "Gruppe Blau"]}]


async def test_the_group_sensor_shows_the_main_group_and_only_the_chosen_project_groups(
    hass, stack, freezer
) -> None:
    at(freezer, "2026-06-13T10:00:00")
    await setup_integration(
        hass,
        stack,
        make_entry({"project_groups": ["Gruppe Blau"]}),
        async_get_children=_children_with_groups(),
    )
    state = hass.states.get("sensor.vorname_1_group")
    assert state.state == "Sterne"
    assert state.attributes["project_groups"] == ["Gruppe Blau"]


async def test_the_group_sensor_without_any_group_is_unknown(hass, stack, freezer) -> None:
    at(freezer, "2026-06-13T10:00:00")
    await setup_integration(hass, stack)
    state = hass.states.get("sensor.vorname_1_group")
    assert state.state == "unknown" and state.attributes["project_groups"] == []


async def test_a_public_holiday_switches_the_closed_sensor_on_with_its_name(hass, stack, freezer) -> None:
    at(freezer, "2026-10-02T10:00:00")
    holiday = {
        "id": 3,
        "name": "Tag der Deutschen Einheit",
        "istSchliesstag": False,
        "istFeiertag": True,
        "startdatum": "2026-10-03T00:00:00",
        "enddatum": "2026-10-03T23:59:00",
    }
    await setup_integration(hass, stack, async_get_events=[holiday])
    tomorrow = hass.states.get("binary_sensor.kitaplus_closed_tomorrow")
    assert tomorrow.state == "on"
    assert tomorrow.attributes["reason"] == "Tag der Deutschen Einheit"
    assert hass.states.get("binary_sensor.kitaplus_closed_today").state == "off"


async def test_odd_calendar_entries_do_not_break_the_closed_sensors(hass, stack, freezer) -> None:
    at(freezer, "2026-06-15T10:00:00")
    odd = [
        {"id": 1, "istSchliesstag": True},  # no dates at all
        {"id": 2, "istSchliesstag": True, "startdatum": "not a date", "enddatum": None},
        {"id": 3, "istFeiertag": True, "startdatum": "2026-06-15T00:00:00"},  # open ended: first day only
    ]
    await setup_integration(hass, stack, async_get_events=odd)
    assert hass.states.get("binary_sensor.kitaplus_closed_today").state == "on"
    assert hass.states.get("binary_sensor.kitaplus_closed_tomorrow").state == "off"


async def test_a_child_without_meal_service_still_gets_a_group_and_no_meal_entities(
    hass, stack, freezer
) -> None:
    at(freezer, "2026-06-15T10:00:00")
    kids = [{**load("get_einrichtungen_kinder")["kinder"][0], "istVppAktiv": False, "gruppe": "Sterne"}]
    await setup_integration(hass, stack, async_get_children=kids, async_get_meals=[])
    assert hass.states.get("sensor.vorname_1_group").state == "Sterne"
    assert hass.states.get("sensor.vorname_1_meal_today") is None


SURVEY_MESSAGE = {
    "id": 5,
    "abrufDatum": "2026-11-30T15:30:00",
    "istBeantwortet": True,
    "nachricht": {
        "titel": "Bedarfsgruppe",
        "text": "Am Montag, 08.02. wird eine Bedarfsgruppe angeboten.",
        "rueckmeldefrist": "2026-12-18T00:00:00",
        "istBestaetigungspflichtig": False,
        "umfrage": {
            "titel": "Bedarfsgruppe Rosenmontag",
            "umfrageAntwortoptionen": [
                {"id": 11, "text": "Mein Kind kommt am 08.02.2027"},
                {"id": 12, "text": "Ich benötige keine Betreuung am 08.02.2027"},
                {"id": 13, "text": "Mein Kind kommt am 09.02.2027"},
            ],
        },
    },
    "unterNachrichtToEmpfaengerList": [
        {"nachricht": {"umfrageAntwort": {"antworten": ["11", "13"], "freitext": "  mit  Oma "}}}
    ],
}


async def test_a_message_brings_its_deadline_its_answer_and_the_survey_with_the_chosen_options(
    hass, stack
) -> None:
    plain = {"id": 6, "nachricht": {"titel": "Nur Text", "umfrage": {"umfrageAntwortoptionen": []}}}
    await setup_integration(hass, stack, async_get_messages=[SURVEY_MESSAGE, plain])
    first, second = hass.states.get("sensor.kitaplus_mailbox").attributes["messages"]
    assert first["frist"] == "2026-12-18T00:00:00" and first["beantwortet"] is True
    assert first["bestaetigung_noetig"] is False
    survey = first["umfrage"]
    assert survey["frage"] == "Bedarfsgruppe Rosenmontag" and survey["freitext"] == "mit Oma"
    assert [(o["text"], o["gewaehlt"]) for o in survey["optionen"]] == [
        ("Mein Kind kommt am 08.02.2027", True),
        ("Ich benötige keine Betreuung am 08.02.2027", False),
        ("Mein Kind kommt am 09.02.2027", True),
    ]
    assert second["umfrage"] is None and second["beantwortet"] is False


async def test_the_description_of_an_appointment_is_in_the_calendar_and_the_next_dates(
    hass, stack, freezer
) -> None:
    at(freezer, "2026-06-13T10:00:00")
    events = [
        {
            "id": 1,
            "name": "Riesenmorgen",
            "beschreibung": "  Ab 04.11. starten wir.\nJeden Mittwoch.  ",
            "startdatum": "2026-06-17T09:00:00",
            "enddatum": "2026-06-17T10:00:00",
        },
        {
            "id": 2,
            "name": "Ohne Text",
            "startdatum": "2026-06-18T09:00:00",
            "enddatum": "2026-06-18T10:00:00",
        },
    ]
    await setup_integration(hass, stack, async_get_events=events)
    start = dt_util.now()
    window = {"start_date_time": start.isoformat(), "end_date_time": (start + timedelta(days=10)).isoformat()}
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": "calendar.kitaplus_appointments", **window},
        blocking=True,
        return_response=True,
    )
    by_name = {e["summary"]: e for e in result["calendar.kitaplus_appointments"]["events"]}
    assert by_name["Riesenmorgen"]["description"] == "Ab 04.11. starten wir.\nJeden Mittwoch."
    assert "description" not in by_name["Ohne Text"] or not by_name["Ohne Text"]["description"]
    entries = hass.states.get("sensor.kitaplus_upcoming_dates").attributes["entries"]
    assert [e["beschreibung"] for e in entries[:2]] == ["Ab 04.11. starten wir.\nJeden Mittwoch.", ""]


async def test_a_board_post_brings_its_appointment_its_end_and_who_it_is_for(hass, stack) -> None:
    posts = [
        {
            "id": 1,
            "datum": "2026-12-04T08:00:00",
            "titel": "Überraschung",
            "text": "Liebe Eltern",
            "ende": "2026-12-07T12:00:00",
            "projektgruppeId": 7,
            "nurElternbeirat": True,
            "termin": {
                "name": " Nikolaus  ",
                "startdatum": "2026-12-07T08:45:00",
                "enddatum": "2026-12-07T09:45:00",
                "beschreibung": " Kein Frühstück ",
            },
        },
        {"id": 2, "datum": "2026-12-03T08:00:00", "titel": "Ohne", "termin": {"name": "ohne Datum"}},
    ]
    await setup_integration(hass, stack, async_get_board=posts)
    first, second = hass.states.get("sensor.kitaplus_bulletin_board").attributes["posts"][:2]
    assert first["ende"] == "2026-12-07T12:00:00" and first["projektgruppe"] and first["nur_elternbeirat"]
    assert first["termin"] == {
        "name": "Nikolaus",
        "beginn": "2026-12-07T08:45:00",
        "ende": "2026-12-07T09:45:00",
        "beschreibung": "Kein Frühstück",
    }
    assert second["termin"] is None and not second["projektgruppe"] and not second["nur_elternbeirat"]
    assert second["ende"] is None
