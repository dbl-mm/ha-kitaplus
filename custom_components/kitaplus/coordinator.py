"""Data update coordinator for KitaPlus."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api.client import KitaPlusClient, Tokens
from .api.exceptions import KitaPlusApiError, KitaPlusAuthError, KitaPlusError, KitaPlusMaintenanceError
from .api.models import Account, BoardPost, Child, Day, Event, Message
from .const import (
    CONF_ACCOUNT_ID,
    CONF_DEADLINE_DAYS,
    CONF_DEADLINE_TIME,
    CONF_DEADLINE_WORKDAYS,
    CONF_EMAIL,
    CONF_LAST_AUTH_FAILURE,
    CONF_LEAD_MINUTES,
    CONF_MENU_KEYWORD,
    CONF_MENU_PDF,
    CONF_REFRESH_EXPIRES,
    CONF_REFRESH_TOKEN,
    CONF_SCAN_INTERVAL,
    CONF_SHOW_CONTACTS,
    DEFAULT_DEADLINE_TIME,
    DEFAULT_LEAD_MINUTES,
    DEFAULT_MENU_KEYWORD,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_NEW_BOARD_POST,
    EVENT_NEW_MESSAGE,
    EVENT_ORDER_DEADLINE,
)
from .helpers import DeadlineRule, OpenOrder, holiday_dates, open_orders, plain_text, rule_from_texts
from .menu import MenuDay, extract_text, parse_menu

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

TimerKey = tuple[str, int, date]  # ("deadline" or "remind", child id, day)

CHILDREN_REFRESH = timedelta(hours=24)
MENU_MAX_BYTES = 5 * 1024 * 1024
MEAL_DAYS_AHEAD = 14


@dataclass
class KitaPlusData:
    """Snapshot of everything we poll."""

    children: list[Child] = field(default_factory=list)
    board: list[BoardPost] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    accounts: list[Account] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    meals: dict[int, list[Day]] = field(default_factory=dict)  # child id -> days
    menu: dict[date, MenuDay] = field(default_factory=dict)  # dishes from the menu plan PDF (experimental)


class KitaPlusCoordinator(DataUpdateCoordinator[KitaPlusData]):
    """Poll KitaPlus. Auth errors suspend polling until the user reauthenticates."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: KitaPlusClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
        )
        self.client = client
        client.set_token_listener(self._save_tokens)
        self._entered_rule = self._read_deadline_rule()
        self._read_rule: DeadlineRule | None = None  # what KitaPlus itself says about the deadline
        self._read_rule_at: datetime | None = None
        self._lead = timedelta(minutes=entry.options.get(CONF_LEAD_MINUTES, DEFAULT_LEAD_MINUTES))
        self._timers: dict[TimerKey, CALLBACK_TYPE] = {}
        self._reminded: set[tuple[int, date]] = set()
        self._reminding: set[tuple[int, date]] = set()
        self._children: list[Child] = []
        self._children_at: datetime | None = None
        self._seen_board: set[int] | None = None
        self._seen_messages: set[int] | None = None
        self.last_success: datetime | None = None  # the last update that worked, since Home Assistant started
        self._menu: dict[date, MenuDay] = {}
        self._menu_files: set[int] = set()  # attachments that were read (or could not be), never read twice
        # The plan is posted once a week and leaves the board soon after: keep what was read over restarts.
        self._menu_store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.menu.{entry.entry_id}")
        self._menu_loaded = False
        self.menu_status: dict[str, Any] = {}  # what the last menu check saw, for the diagnostics file

    def _read_deadline_rule(self) -> DeadlineRule | None:
        """The Kita's order deadline from the options, or None while it is not set."""
        options = self.config_entry.options
        days = options.get(CONF_DEADLINE_DAYS)
        if days is None:
            return None
        at = dt_util.parse_time(options.get(CONF_DEADLINE_TIME, DEFAULT_DEADLINE_TIME)) or time(11, 0)
        return DeadlineRule(int(days), at, bool(options.get(CONF_DEADLINE_WORKDAYS, False)))

    @property
    def deadline_rule(self) -> DeadlineRule | None:
        """What the user entered, else what KitaPlus says, else None (only the meal flags count then)."""
        return self._entered_rule or self._read_rule

    @property
    def deadline_source(self) -> str | None:
        """Where the deadline comes from: "options", "kitaplus" or None."""
        if self._entered_rule is not None:
            return "options"
        return "kitaplus" if self._read_rule is not None else None

    def holidays(self, data: KitaPlusData | None = None) -> frozenset[date]:
        """Public holidays among the polled appointments, for deadlines that move off a holiday."""
        data = data or self.data
        return holiday_dates(data.events) if data else frozenset()

    def next_open_order(self, child_id: int) -> OpenOrder | None:
        """The next day that can still be ordered for this child, if the Kita's deadline is known."""
        days = self.data.meals.get(child_id, [])
        return next(
            (o for o in open_orders(days, self.deadline_rule, dt_util.now(), self.holidays()) if o.deadline),
            None,
        )

    @property
    def _issue_id(self) -> str:
        return f"auth_{self.config_entry.entry_id}"

    @property
    def last_auth_failure(self) -> dict[str, Any] | None:
        """Why and when the session was last lost, kept over restarts (no secrets)."""
        stored = self.config_entry.data.get(CONF_LAST_AUTH_FAILURE)
        return dict(stored) if isinstance(stored, dict) else None

    def _record_auth_failure(self, err: KitaPlusAuthError) -> dict[str, Any]:
        """Write down what is known about a lost session, log it, and keep it for the next report."""
        tokens = self.client.tokens
        now = dt_util.utcnow()
        failure: dict[str, Any] = {
            "at": now.isoformat(timespec="seconds"),
            "reason": str(err),
            "server_message": plain_text(err.server_message) or None,
            "last_success": self.last_success.isoformat(timespec="seconds") if self.last_success else None,
            "since_start": self.last_success is None,  # nothing worked yet in this run of Home Assistant
            "refresh_valid_until": (
                datetime.fromtimestamp(tokens.refresh_expires, UTC).isoformat(timespec="seconds")
                if tokens and tokens.refresh_expires
                else None
            ),
            "jwt_ttl": self.client.jwt_ttl,
            "refresh_ttl": self.client.refresh_ttl,
        }
        _LOGGER.warning(
            "KitaPlus session lost: %s (message from KitaPlus: %s). Last successful update: %s. "
            "The refresh token was valid until %s (lifetimes from KitaPlus: JWT %s s, refresh token %s s).",
            failure["reason"],
            failure["server_message"] or "-",
            failure["last_success"] or "none since Home Assistant started",
            failure["refresh_valid_until"] or "unknown",
            failure["jwt_ttl"] or "unknown",
            failure["refresh_ttl"] or "unknown",
        )
        self.hass.config_entries.async_update_entry(
            self.config_entry, data={**self.config_entry.data, CONF_LAST_AUTH_FAILURE: failure}
        )
        return failure

    def _report_auth_problem(self, err: KitaPlusAuthError) -> None:
        """Tell the user openly in Settings > Repairs what happened and what to do."""
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="account_locked" if err.locked else "auth_failed",
            translation_placeholders={
                "email": self.config_entry.data.get(CONF_EMAIL, ""),
                "server_message": plain_text(err.server_message) or "-",
                "reason": str(err),
            },
        )

    async def _async_ensure_session(self) -> None:
        """Use the stored refresh token. The password is never stored, so no silent re-login."""
        if self.client.tokens is not None:
            return
        data = self.config_entry.data
        if not data.get(CONF_REFRESH_TOKEN):
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="session_expired")
        self.client.set_tokens(Tokens("", data[CONF_REFRESH_TOKEN], float(data.get(CONF_REFRESH_EXPIRES, 0))))

    async def _async_ensure_account_id(self) -> None:
        """Entries made before 0.1.2 are recognised by e-mail. Switch them to the stable account id once."""
        if self.config_entry.data.get(CONF_ACCOUNT_ID) is not None:
            return
        account_id = await self.client.async_get_account_id()
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            unique_id=str(account_id),
            data={**self.config_entry.data, CONF_ACCOUNT_ID: account_id},
        )

    def _remove_stale_devices(self, data: KitaPlusData) -> None:
        """A child that KitaPlus no longer lists must not leave a dead device behind."""
        if not data.children:  # an empty answer is more likely a hiccup than "no more children"
            return
        entry_id = self.config_entry.entry_id
        active = {f"{entry_id}_{child['id']}" for child in data.children}
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(registry, entry_id):
            for domain, identifier in device.identifiers:
                if domain == DOMAIN and identifier != entry_id and identifier not in active:
                    registry.async_update_device(device.id, remove_config_entry_id=entry_id)

    async def _async_get_children(self) -> list[Child]:
        now = dt_util.utcnow()
        if not self._children or self._children_at is None or now - self._children_at > CHILDREN_REFRESH:
            self._children = await self.client.async_get_children(
                include_contacts=bool(self.config_entry.options.get(CONF_SHOW_CONTACTS, False))
            )
            self._children_at = now
        return self._children

    async def _async_refresh_read_rule(self) -> None:
        """Read the Kita's deadline from KitaPlus, like the list of children once a day.

        A failed or unreadable answer keeps what was read before. It never fails the update: the rule only
        makes the status exact to the minute, KitaPlus' per-meal answer works without it.
        """
        now = dt_util.utcnow()
        if self._read_rule_at is not None and now - self._read_rule_at <= CHILDREN_REFRESH:
            return
        try:
            rules = await self.client.async_get_order_rules()
        except (
            KitaPlusApiError
        ) as err:  # other errors (login, connection, maintenance) are handled by the caller
            _LOGGER.debug("Could not read the order deadline from KitaPlus: %s", err)
            return
        self._read_rule_at = now
        self._read_rule = rule_from_texts(rules)
        if self._read_rule is None:
            _LOGGER.debug("The order deadline text from KitaPlus has an unknown form, so it is not used")

    async def _async_update_data(self) -> KitaPlusData:
        today = dt_util.now().date()
        try:
            await self._async_ensure_session()
            await self._async_ensure_account_id()
            children = await self._async_get_children()
            await self._async_refresh_read_rule()
            events: list[Event] = []
            for offset in (0, 1):  # this and next month
                month = today.month + offset
                year = today.year + (month - 1) // 12
                events += await self.client.async_get_events(year, (month - 1) % 12 + 1)
            events = list({e.get("id", ("no-id", i)): e for i, e in enumerate(events)}.values())
            meals: dict[int, list[Day]] = {}
            for child in children:
                parent = (child.get("elternkonto") or {}).get("id")
                if child.get("istVppAktiv") and parent:
                    meals[child["id"]] = await self.client.async_get_meals(
                        child["id"],
                        parent,
                        today.isoformat(),
                        (today + timedelta(days=MEAL_DAYS_AHEAD)).isoformat(),
                    )
            data = KitaPlusData(
                children=children,
                board=await self.client.async_get_board(),
                messages=await self.client.async_get_messages(),
                accounts=await self.client.async_get_accounts(),
                events=events,
                meals=meals,
            )
        except KitaPlusAuthError as err:
            self._record_auth_failure(err)
            self._report_auth_problem(err)
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="auth_rejected",
                translation_placeholders={"server_message": plain_text(err.server_message) or "-"},
            ) from err
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as err:
            # KitaPlus changed its answers: say so instead of a bare "unexpected error".
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="unexpected_format",
                translation_placeholders={"error": type(err).__name__},
            ) from err
        except KitaPlusMaintenanceError as err:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="maintenance") from err
        except KitaPlusError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="api_error",
                translation_placeholders={"error": str(err)},
            ) from err

        self.last_success = dt_util.utcnow()
        data.menu = await self._async_update_menu(data.board)
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
        self._remove_stale_devices(data)
        self._schedule_deadlines(data)
        self._fire_events(data)
        return data

    def _menu_files_of(self, board: list[BoardPost]) -> list[tuple[int, int]]:
        """(attachment id, year) of every PDF that belongs to a menu plan post, newest first."""
        keyword = str(self.config_entry.options.get(CONF_MENU_KEYWORD) or DEFAULT_MENU_KEYWORD).casefold()
        found = []
        for post in board:
            for attachment in post.get("anhaenge") or []:
                if attachment.get("id") is None or str(attachment.get("endung", "")).lower() != "pdf":
                    continue
                if attachment.get("istDateiVorhanden") is False:
                    continue
                label = f"{attachment.get('name') or ''} {post.get('titel') or ''} {post.get('text') or ''}"
                if keyword in label.casefold():
                    year = int(str(post.get("datum") or "")[:4] or dt_util.now().year)
                    found.append((int(attachment["id"]), year))
        return found

    async def _async_load_menu(self) -> None:
        """Restore the plan that was read before the last restart."""
        self._menu_loaded = True
        saved = await self._menu_store.async_load() or {}
        self._menu_files = {int(file_id) for file_id in saved.get("files", [])}
        for item in saved.get("days", []):
            try:
                day = MenuDay(
                    date.fromisoformat(item["day"]),
                    item["dish"],
                    bool(item.get("vegetarian")),
                    bool(item.get("uncertain")),
                    item.get("alternative"),
                    tuple(item.get("allergens") or ()),
                )
            except (KeyError, TypeError, ValueError):
                continue  # a damaged entry is skipped, the rest is kept
            self._menu[day.day] = day

    def _save_menu(self) -> None:
        self._menu_store.async_delay_save(
            lambda: {
                "files": sorted(self._menu_files),
                "days": [
                    {
                        "day": entry.day.isoformat(),
                        "dish": entry.dish,
                        "vegetarian": entry.vegetarian,
                        "uncertain": entry.uncertain,
                        "alternative": entry.alternative,
                        "allergens": list(entry.allergens),
                    }
                    for entry in self._menu.values()
                ],
            },
            1,
        )

    async def _async_update_menu(self, board: list[BoardPost]) -> dict[date, MenuDay]:
        """Read the dishes when a new menu plan PDF appears. A problem never fails the update."""
        if not self.config_entry.options.get(CONF_MENU_PDF):
            if self._menu or self._menu_files:
                self._menu, self._menu_files = {}, set()
                await self._menu_store.async_remove()
            self.menu_status = {"enabled": False}
            return {}
        if not self._menu_loaded:
            await self._async_load_menu()
        files = self._menu_files_of(board)
        self.menu_status = {
            "enabled": True,
            "posts_on_board": len(board),
            "pdf_attachments_on_board": sum(
                str(a.get("endung", "")).lower() == "pdf"
                for post in board
                for a in post.get("anhaenge") or []
            ),
            "matching_files": len(files),
            "plan_days_kept": len(self._menu),
        }
        fresh = [item for item in files if item[0] not in self._menu_files]
        changed = False
        for file_id, year in reversed(fresh):  # oldest first, so the newest plan wins
            try:
                pdf, _, _ = await self.client.async_get_file("board", file_id, MENU_MAX_BYTES)
            except KitaPlusError as err:
                self.menu_status["result"] = f"download failed: {err}"
                _LOGGER.warning("Menu plan %s could not be fetched, trying again next time: %s", file_id, err)
                continue
            self._menu_files.add(file_id)  # read once; a PDF that fails to read is not tried again
            changed = True
            try:
                days = parse_menu(await self.hass.async_add_executor_job(extract_text, pdf), year)
            except ValueError:
                days = []
            if days:
                self._menu.update({entry.day: entry for entry in days})
                self.menu_status["result"] = f"read, {len(days)} days"
            else:
                self.menu_status["result"] = "layout not recognised"
                _LOGGER.warning("The menu plan PDF was not recognised, so no dishes are shown")
        if not fresh:
            self.menu_status["result"] = "already read" if files else "no PDF with the keyword on the board"
        cutoff = dt_util.now().date() - timedelta(days=7)
        kept = {day: entry for day, entry in self._menu.items() if day >= cutoff}
        if changed or len(kept) != len(self._menu):
            self._menu = kept
            self._save_menu()
        return dict(self._menu)

    def _save_tokens(self, tokens: Tokens) -> None:
        """Persist at once: a rotated refresh token must survive a failed poll or a restart."""
        if tokens.refresh_token != self.config_entry.data.get(
            CONF_REFRESH_TOKEN
        ) or tokens.refresh_expires != self.config_entry.data.get(CONF_REFRESH_EXPIRES):
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                data={
                    **self.config_entry.data,
                    CONF_REFRESH_TOKEN: tokens.refresh_token,
                    CONF_REFRESH_EXPIRES: tokens.refresh_expires,
                },
            )

    async def async_shutdown(self) -> None:
        """Stop the deadline timers together with the coordinator."""
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()
        await super().async_shutdown()

    def _schedule_deadlines(self, data: KitaPlusData) -> None:
        """Plan what has to happen at each deadline.

        At every deadline the entities are refreshed, so the order status turns to "missed" on the minute.
        Shortly before it, a reminder is prepared for every day that is still open.

        Timers are kept per child and day and stay as long as they are wanted. They are not thrown away and
        rebuilt on every update: an update that finishes at the very moment a timer is due would otherwise
        cancel that timer before its callback has run and the reminder would be lost.
        """
        now = dt_util.now()
        self._reminded = {key for key in self._reminded if key[1] >= now.date()}
        wanted: dict[TimerKey, datetime] = {}
        for child in data.children:
            child_id = child["id"]
            for order in open_orders(
                data.meals.get(child_id, []), self.deadline_rule, now, self.holidays(data)
            ):
                if order.deadline is None:
                    continue
                wanted[("deadline", child_id, order.day)] = order.deadline
                if (
                    self._lead > timedelta(0)
                    and (child_id, order.day) not in self._reminded | self._reminding
                ):
                    wanted[("remind", child_id, order.day)] = order.deadline - self._lead
        for key in [k for k in self._timers if k not in wanted]:
            self._timers.pop(key)()  # not wanted any more, for example because the day was ordered
        for key, when in wanted.items():
            if key not in self._timers:
                callback = self._deadline_reached if key[0] == "deadline" else self._reminder_due
                # a reminder whose time has passed while the deadline has not is made up for right away
                self._timers[key] = async_track_point_in_time(
                    self.hass, partial(callback, key), max(when, now)
                )

    @callback
    def _deadline_reached(self, key: TimerKey, _now: datetime) -> None:
        self._timers.pop(key, None)
        self.async_update_listeners()  # entities work out "open" or "missed" from the clock

    @callback
    def _reminder_due(self, key: TimerKey, _now: datetime) -> None:
        self._timers.pop(key, None)
        self.hass.async_create_task(self._async_remind(key[1], key[2]))

    async def _async_remind(self, child_id: int, day: date) -> None:
        """Ask KitaPlus for current data, then remind only if the day is still open."""
        key = (child_id, day)
        if key in self._reminded or key in self._reminding:
            return
        self._reminding.add(key)  # the refresh below plans timers again; it must not plan this reminder again
        try:
            await self.async_refresh()
            now = dt_util.now()
            orders = open_orders(self.data.meals.get(child_id, []), self.deadline_rule, now, self.holidays())
            order = next((o for o in orders if o.day == day), None)
            if order is None or order.deadline is None:
                return  # ordered in the meantime, or the deadline has passed
            self._reminded.add(key)
            name = next((c.get("vorname") for c in self.data.children if c["id"] == child_id), None)
            name = name.strip() if isinstance(name, str) else name
            self.hass.bus.async_fire(
                EVENT_ORDER_DEADLINE,
                {
                    "child": name,
                    "child_id": child_id,
                    "day": day.isoformat(),
                    "days_ahead": (day - now.date()).days,
                    "weekday": day.weekday(),
                    "deadline": order.deadline.isoformat(),
                    "minutes_left": int((order.deadline - now).total_seconds() // 60),
                    "fresh": self.last_update_success,
                },
            )
        finally:
            self._reminding.discard(key)

    def _fire_events(self, data: KitaPlusData) -> None:
        """Fire events for new items, but never on the first refresh."""
        self._seen_board = self._fire_new(
            EVENT_NEW_BOARD_POST,
            self._seen_board,
            [(post.get("id"), post.get("titel")) for post in data.board],
        )
        self._seen_messages = self._fire_new(
            EVENT_NEW_MESSAGE,
            self._seen_messages,
            [(msg.get("id"), (msg.get("nachricht") or {}).get("titel")) for msg in data.messages],
        )

    def _fire_new(
        self, event: str, seen: set[int] | None, items: Sequence[tuple[int | None, str | None]]
    ) -> set[int]:
        """Fire one event per item whose id was not seen before; return all ids seen so far.

        Ids stay known when an answer is shorter for a moment, so an item that comes back is not "new" again.
        """
        current = {item_id for item_id, _ in items if item_id is not None}
        if seen is not None:
            for item_id, title in items:
                if item_id is not None and item_id not in seen:
                    self.hass.bus.async_fire(event, {"id": item_id, "title": title})
        return current | (seen or set())
