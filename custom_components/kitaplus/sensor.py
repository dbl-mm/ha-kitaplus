"""Sensors for KitaPlus."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import KitaPlusConfigEntry
from .api.models import Attachment, BoardPost, Child, Contact, Event, Hours, MealEntry, Message, UpcomingEntry
from .const import CONF_MENU_PDF, CONF_PROJECT_GROUPS, CONF_SHOW_CONTACTS
from .coordinator import KitaPlusCoordinator, KitaPlusData
from .entity import KitaPlusChildEntity, KitaPlusEntity, async_add_when_new
from .helpers import (
    ORDER_STATES,
    OpenOrder,
    closure_on,
    deadline_for,
    meals_on,
    order_status,
    pending_replies,
    survey_of,
    upcoming_entries,
)
from .menu import MenuDay

PARALLEL_UPDATES = 0  # data comes from the coordinator, entities never call the API

_MAX_ITEMS = 5
_NOTHING_ORDERED = {"de": "Nichts bestellt", "en": "Nothing ordered"}
_ORDERED = {"de": "Bestellt", "en": "Ordered"}
_CLOSED = {"de": "Geschlossen", "en": "Closed"}


Linker = Callable[[int], str | None]


def _attachments(items: list[Attachment] | None, link: Linker) -> list[dict[str, str | None]]:
    """Name and signed address of the attached files (at most 3). The address expires, see attachments.py."""
    out: list[dict[str, str | None]] = []
    for item in items or []:
        if not item.get("name") or not item.get("istDateiVorhanden", True):
            continue
        file_id = item.get("id")
        out.append(
            {
                "name": " ".join(str(item["name"]).split())[:80],
                "url": link(int(file_id)) if file_id is not None else None,
            }
        )
    return out[:3]


def _post_event(event: Event | None) -> dict[str, str | None] | None:
    """The appointment attached to a post, reduced to what a card shows."""
    if not event or not event.get("startdatum"):
        return None
    return {
        "name": " ".join(str(event.get("name") or "").split()),
        "beginn": event.get("startdatum"),
        "ende": event.get("enddatum"),
        "beschreibung": str(event.get("beschreibung") or "").strip()[:2000],
    }


def _board_short(posts: list[BoardPost], link: Linker) -> list[dict[str, Any]]:
    return [
        {
            "id": post.get("id"),
            "datum": post.get("datum"),
            "titel": post.get("titel"),
            "text": post.get("text") or "",
            "attachments": _attachments(post.get("anhaenge"), link),
            "ende": post.get("ende"),
            "termin": _post_event(post.get("termin")),
            "projektgruppe": post.get("projektgruppeId") is not None,
            "nur_elternbeirat": bool(post.get("nurElternbeirat")),
        }
        for post in posts[:_MAX_ITEMS]
    ]


def _messages_short(messages: list[Message], link: Linker) -> list[dict[str, Any]]:
    out = []
    for msg in messages[:_MAX_ITEMS]:
        note = msg.get("nachricht") or {}
        out.append(
            {
                "id": msg.get("id"),
                "datum": note.get("datum") or msg.get("abrufDatum"),
                "titel": note.get("titel"),
                "text": note.get("text") or "",
                "attachments": _attachments(note.get("anhaenge"), link),
                "frist": note.get("rueckmeldefrist"),
                "bestaetigung_noetig": bool(note.get("istBestaetigungspflichtig")),
                "beantwortet": bool(msg.get("istBeantwortet")),
                "umfrage": survey_of(msg),
            }
        )
    return out


async def async_setup_entry(
    hass: HomeAssistant, entry: KitaPlusConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    show_contacts = bool(entry.options.get(CONF_SHOW_CONTACTS, False))
    if (
        not show_contacts
    ):  # switching the option off also removes the contact sensors that were created before
        registry = er.async_get(hass)
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
            if entity.domain == "sensor" and entity.unique_id.endswith("_contacts"):
                registry.async_remove(entity.entity_id)

    def discover(coordinator: KitaPlusCoordinator) -> dict[str, Callable[[], KitaPlusEntity]]:
        found: dict[str, Callable[[], KitaPlusEntity]] = {
            "board": lambda: BoardSensor(coordinator),
            "messages": lambda: MessagesSensor(coordinator),
            "pending": lambda: PendingRepliesSensor(coordinator),
            "session": lambda: SessionSensor(coordinator),
            "upcoming": lambda: UpcomingSensor(coordinator),
        }
        if coordinator.config_entry.options.get(CONF_MENU_PDF):  # experimental, see menu.py
            found["menu-0"] = lambda: MenuSensor(coordinator, 0)
            found["menu-1"] = lambda: MenuSensor(coordinator, 1)
        for child in coordinator.data.children:
            found[f"group-{child['id']}"] = partial(GroupSensor, coordinator, child)
            if child["id"] in coordinator.data.meals:
                for offset in (0, 1):
                    found[f"meal-{child['id']}-{offset}"] = partial(MealSensor, coordinator, child, offset)
                    found[f"status-{child['id']}-{offset}"] = partial(
                        OrderStatusSensor, coordinator, child, offset
                    )
                found[f"deadline-{child['id']}"] = partial(NextOrderDeadlineSensor, coordinator, child)
            found[f"hours-{child['id']}"] = partial(OpeningHoursSensor, coordinator, child)
            if show_contacts and "ansprechpartner" in child:
                found[f"contacts-{child['id']}"] = partial(ContactsSensor, coordinator, child)
        for account in coordinator.data.accounts:
            if "id" in account and account.get("istAktiv", True):
                found[f"balance-{account['id']}"] = partial(BalanceSensor, coordinator, account["id"])
        return found

    async_add_when_new(entry, async_add_entities, discover)


class BoardSensor(KitaPlusEntity, SensorEntity):
    """Latest bulletin board post."""

    _attr_translation_key = "board"
    _unrecorded_attributes = frozenset({"posts"})  # long texts stay out of the database

    def __init__(self, coordinator: KitaPlusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._entry_id}_board"

    @property
    def native_value(self) -> str | None:
        board = self.coordinator.data.board
        return (board[0].get("titel") or "")[:255] if board else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"posts": _board_short(self.coordinator.data.board, partial(self._file_link, "board"))}


class MessagesSensor(KitaPlusEntity, SensorEntity):
    """Number of messages in the mailbox."""

    _attr_translation_key = "messages"
    _unrecorded_attributes = frozenset({"messages"})
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: KitaPlusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._entry_id}_messages"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.messages)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "messages": _messages_short(self.coordinator.data.messages, partial(self._file_link, "message"))
        }


class BalanceSensor(KitaPlusEntity, SensorEntity):
    """Meal account balance."""

    _attr_translation_key = "balance"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "EUR"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: KitaPlusCoordinator, account_id: int) -> None:
        super().__init__(coordinator)
        self._account_id = account_id
        self._attr_unique_id = f"{self._entry_id}_balance_{account_id}"

    @property
    def native_value(self) -> float | None:
        for acc in self.coordinator.data.accounts:
            if acc.get("id") == self._account_id:
                try:
                    return float(str(acc["kontostand"]).replace(",", "."))
                except (KeyError, TypeError, ValueError):
                    return None
        return None


class PendingRepliesSensor(KitaPlusEntity, SensorEntity):
    """Messages that still need a confirmation."""

    _attr_translation_key = "pending_replies"
    _unrecorded_attributes = frozenset({"messages"})
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: KitaPlusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._entry_id}_pending_replies"
        self._pending = pending_replies(coordinator.data.messages)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._pending = pending_replies(self.coordinator.data.messages)  # once per update, not per read
        super()._handle_coordinator_update()

    @property
    def native_value(self) -> int:
        return len(self._pending)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"messages": self._pending}


class _ChildDaySensor(KitaPlusChildEntity, SensorEntity):
    """A sensor about the meals of one child for today (offset 0) or tomorrow (offset 1)."""

    _follows_the_day = True
    _key = ""  # "meal" or "order_status"

    def __init__(self, coordinator: KitaPlusCoordinator, child: Child, offset: int) -> None:
        super().__init__(coordinator, child)
        self._offset = offset
        key = f"{self._key}_{'tomorrow' if offset else 'today'}"
        self._attr_translation_key = key
        self._attr_unique_id = f"{self._entry_id}_{self._child_id}_{key}"

    def _meals(self) -> list[MealEntry]:
        day = dt_util.now().date() + timedelta(days=self._offset)
        return meals_on(self.coordinator.data.meals.get(self._child_id, []), day)


class MealSensor(_ChildDaySensor):
    """Ordered meal for today or tomorrow."""

    _key = "meal"
    _unrecorded_attributes = frozenset({"offered"})

    @property
    def native_value(self) -> str | None:
        meals = self._meals()
        if not meals:
            return None
        language = self.hass.config.language[:2]
        ordered = [m for m in meals if m["bestellt"]]
        if not ordered:
            return _NOTHING_ORDERED.get(language, _NOTHING_ORDERED["en"])
        names = [name for m in ordered if (name := m["variante"] or m["art"])]
        return ", ".join(names)[:255] or _ORDERED.get(language, _ORDERED["en"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"offered": self._meals()}


class GroupSensor(KitaPlusChildEntity, SensorEntity):
    """The main group of a child (for example the class). Chosen project groups are an attribute."""

    _attr_translation_key = "group"

    def __init__(self, coordinator: KitaPlusCoordinator, child: Child) -> None:
        super().__init__(coordinator, child)
        self._attr_unique_id = f"{self._entry_id}_{self._child_id}_group"

    def _child(self) -> Child | None:
        return next((c for c in self.coordinator.data.children if c["id"] == self._child_id), None)

    @property
    def native_value(self) -> str | None:
        child = self._child()
        return child.get("gruppe") if child else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Only the project groups picked in the options (a Kita has many, for example phone lists)."""
        child = self._child()
        chosen = self.coordinator.config_entry.options.get(CONF_PROJECT_GROUPS) or []
        return {
            "project_groups": [g for g in (child.get("projektgruppen") if child else []) or [] if g in chosen]
        }


class MenuSensor(KitaPlusEntity, SensorEntity):
    """The dish of today or tomorrow, read from the weekly menu plan PDF (experimental, off by default)."""

    _follows_the_day = True

    def __init__(self, coordinator: KitaPlusCoordinator, offset: int) -> None:
        super().__init__(coordinator)
        self._offset = offset
        key = "menu_tomorrow" if offset else "menu_today"
        self._attr_translation_key = key
        self._attr_unique_id = f"{self._entry_id}_{key}"

    def _entry(self) -> MenuDay | None:
        return self.coordinator.data.menu.get(dt_util.now().date() + timedelta(days=self._offset))

    @property
    def native_value(self) -> str | None:
        entry = self._entry()
        return entry.dish if entry else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        entry = self._entry()
        return {
            "vegetarian": entry.vegetarian if entry else None,
            "uncertain": entry.uncertain if entry else None,  # a character could not be read with certainty
            "alternative": entry.alternative if entry else None,
            # in the order of the plan, never checked against the dish: always compare with the original
            "allergens": list(entry.allergens) if entry else [],
            "source": "menu_pdf",
        }


class SessionSensor(KitaPlusEntity, SensorEntity):
    """Until when the stored KitaPlus session works. Helps to see a pending sign-in in advance."""

    _attr_translation_key = "session_valid_until"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: KitaPlusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._entry_id}_session_valid_until"

    @property
    def native_value(self) -> datetime | None:
        tokens = self.coordinator.client.tokens
        return datetime.fromtimestamp(tokens.refresh_expires, UTC) if tokens else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """What helps to understand a lost session: lifetimes, last renewal, last success, last failure."""
        client = self.coordinator.client
        last = self.coordinator.last_success
        return {
            "jwt_lifetime_seconds": client.jwt_ttl,
            "refresh_lifetime_seconds": client.refresh_ttl,
            "last_renewal": datetime.fromtimestamp(client.refreshed_at, UTC).isoformat(timespec="seconds")
            if client.refreshed_at
            else None,
            "last_successful_update": last.isoformat(timespec="seconds") if last else None,
            "last_failure": self.coordinator.last_auth_failure,
        }


class OrderStatusSensor(_ChildDaySensor):
    """Ordered, open, deadline missed or no meal, for today or tomorrow.

    KitaPlus decides per meal whether it can still be ordered (each Kita sets its own deadline), and the
    integration only repeats that decision. So the status is as fresh as the last update.
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ORDER_STATES
    _key = "order_status"

    @property
    def native_value(self) -> str:
        now = dt_util.now()
        day = now.date() + timedelta(days=self._offset)
        rule = self.coordinator.deadline_rule
        deadline = deadline_for(day, rule, now.tzinfo or UTC, self.coordinator.holidays()) if rule else None
        return order_status(self._meals(), deadline, now)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The meal the status is about: what is ordered, else what is offered (for compact tiles)."""
        meals = self._meals()
        ordered = [m for m in meals if m["bestellt"]]
        names = [name for m in (ordered or meals) if (name := m["variante"] or m["art"])]
        return {"meal": ", ".join(dict.fromkeys(names)) or None}


class NextOrderDeadlineSensor(KitaPlusChildEntity, SensorEntity):
    """When ordering closes for the next day that can still be ordered.

    Needs the Kita's deadline in the options (days before the meal and time); otherwise the state is unknown.
    """

    _attr_translation_key = "next_order_deadline"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: KitaPlusCoordinator, child: Child) -> None:
        super().__init__(coordinator, child)
        self._attr_unique_id = f"{self._entry_id}_{self._child_id}_next_order_deadline"
        self._cached: tuple[KitaPlusData, datetime, OpenOrder | None] | None = None

    def _order(self) -> OpenOrder | None:
        """The next open order; state and attributes are read together, so it is worked out once a minute."""
        data = self.coordinator.data
        minute = dt_util.now().replace(second=0, microsecond=0)
        if self._cached is None or self._cached[0] is not data or self._cached[1] != minute:
            self._cached = (data, minute, self.coordinator.next_open_order(self._child_id))
        return self._cached[2]

    @property
    def native_value(self) -> datetime | None:
        order = self._order()
        return order.deadline if order else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        order = self._order()
        return {
            "day": order.day.isoformat() if order else None,
            "rule_set": self.coordinator.deadline_rule is not None,
            "rule_source": self.coordinator.deadline_source,
        }


def _hours_text(hours: Hours) -> str:
    return f"{hours['von']}–{hours['bis']}"


class _FacilitySensor(KitaPlusChildEntity, SensorEntity):
    """A sensor about the facility of one child. The data comes with the list of children (once a day)."""

    def _child(self) -> Child | None:
        return next((c for c in self.coordinator.data.children if c["id"] == self._child_id), None)


class OpeningHoursSensor(_FacilitySensor):
    """The Kita's opening hours today: unknown at weekends (no hours from KitaPlus), closed on closure days"""

    _attr_translation_key = "opening_hours_today"
    _follows_the_day = True

    def __init__(self, coordinator: KitaPlusCoordinator, child: Child) -> None:
        super().__init__(coordinator, child)
        self._attr_unique_id = f"{self._entry_id}_{self._child_id}_opening_hours_today"

    def _week(self) -> list[Hours | None]:
        child = self._child()
        return (child.get("oeffnungszeiten") if child else None) or []

    @property
    def native_value(self) -> str | None:
        today = dt_util.now().date()
        if closure_on(self.coordinator.data.events, today) is not None:
            return _CLOSED.get(self.hass.config.language[:2], _CLOSED["en"])
        week = self._week()
        hours = week[today.weekday()] if today.weekday() < len(week) else None
        return _hours_text(hours) if hours else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The whole week: weekday 0 is Monday. Days without hours are left out."""
        return {
            "week": [
                {"weekday": day, "from": hours["von"], "to": hours["bis"]}
                for day, hours in enumerate(self._week())
                if hours
            ]
        }


class ContactsSensor(_FacilitySensor):
    """The Kita's contact persons. Only created when the user switched on the option (personal data)."""

    _attr_translation_key = "contacts"
    _unrecorded_attributes = frozenset({"contacts"})  # names and numbers stay out of the database

    def __init__(self, coordinator: KitaPlusCoordinator, child: Child) -> None:
        super().__init__(coordinator, child)
        self._attr_unique_id = f"{self._entry_id}_{self._child_id}_contacts"

    def _contacts(self) -> list[Contact]:
        child = self._child()
        return (child.get("ansprechpartner") if child else None) or []

    @property
    def native_value(self) -> int:
        return len(self._contacts())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"contacts": self._contacts()}


class UpcomingSensor(KitaPlusEntity, SensorEntity):
    """The next appointments and closure days in one list (a calendar entity only knows its next entry)."""

    _attr_translation_key = "upcoming"
    _follows_the_day = True
    _unrecorded_attributes = frozenset({"entries"})

    def __init__(self, coordinator: KitaPlusCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._entry_id}_upcoming"

    def _entries(self) -> list[UpcomingEntry]:
        return upcoming_entries(self.coordinator.data.events, dt_util.now().date())

    @property
    def native_value(self) -> str | None:
        entries = self._entries()
        return (entries[0]["titel"] or None) if entries else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"entries": self._entries()}
