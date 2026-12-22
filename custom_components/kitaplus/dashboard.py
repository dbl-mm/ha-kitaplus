"""Build the KitaPlus dashboard (German and English) from one source.

Two users of this module:
- the action `kitaplus.dashboard_yaml` builds a dashboard for the real children with the real entity ids
  (read from the entity registry, so renamed or language specific ids are correct),
- `scripts/build_dashboards.py` writes the committed templates in `dashboards/` (placeholders KIND and kind).

Why a generator: Home Assistant builds entity ids from the device name and the entity name in the language that
was active when the integration was set up, so the German and English ids differ
(`sensor.kitaplus_postfach` and `sensor.kitaplus_mailbox`). One source keeps both languages and both layouts
(phone and wall tablet) in step, and tests/test_dashboards.py checks every referenced entity id against the
running integration and renders every template with test states.

Design (see docs/dashboards.md): one glance, one statement. A status card says the single most important thing,
the rest follows in a fixed order. Colours and fonts come from the user's theme. The state is always written
in words next to an icon. Built-in cards only.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import yaml

PLACEHOLDER_ID = "kind"  # lower case: part of entity ids, replace with the child's first name in lower case
PLACEHOLDER_NAME = "KIND"  # shown text, replace with the child's first name

# Entity id slugs per language. Account entities are `<domain>.kitaplus_<slug>`, child entities
# `<domain>.<child>_<slug>`. tests/test_dashboards.py proves these against the real integration.
SLUGS: dict[str, dict[str, str]] = {
    "de": {
        "board": "schwarzes_brett",
        "messages": "postfach",
        "pending": "offene_ruckmeldungen",
        "balance": "kontostand_verpflegung",
        "meal_today": "essen_heute",
        "meal_tomorrow": "essen_morgen",
        "session": "sitzung_gultig_bis",
        "appointments": "termine",
        "closures": "schliesstage",
        "meals": "bestelltes_essen",
        "closed_today": "heute_geschlossen",
        "closed_tomorrow": "morgen_geschlossen",
        "no_order": "morgen_nicht_bestellt",
        "status_today": "bestellstatus_heute",
        "status_tomorrow": "bestellstatus_morgen",
        "next_deadline": "nachste_bestellfrist",
        "hours_today": "offnungszeiten_heute",
        "contacts": "ansprechpartner",
        "menu_today": "speiseplan_heute",
        "menu_tomorrow": "speiseplan_morgen",
        "upcoming": "nachste_termine",
    },
    "en": {
        "board": "bulletin_board",
        "messages": "mailbox",
        "pending": "pending_replies",
        "balance": "meal_account_balance",
        "meal_today": "meal_today",
        "meal_tomorrow": "meal_tomorrow",
        "session": "session_valid_until",
        "appointments": "appointments",
        "closures": "closures",
        "meals": "ordered_meals",
        "closed_today": "closed_today",
        "closed_tomorrow": "closed_tomorrow",
        "no_order": "nothing_ordered_tomorrow",
        "status_today": "order_status_today",
        "status_tomorrow": "order_status_tomorrow",
        "next_deadline": "next_order_deadline",
        "hours_today": "opening_hours_today",
        "contacts": "contacts",
        "menu_today": "menu_today",
        "menu_tomorrow": "menu_tomorrow",
        "upcoming": "upcoming_dates",
    },
}

# Everything a person reads. Jinja fragments (marked expr) may use the variables named in the templates below.
TEXT: dict[str, dict[str, Any]] = {
    "de": {
        "title": "Kita",
        "view_today": "Heute",
        "view_wall": "Wand",
        "view_calendar": "Kalender",
        "app": "KitaPlus",
        "kita_today": "Kita heute",
        "kita_tomorrow": "Kita morgen",
        "kita_hours": "Öffnungszeiten heute",
        "contacts_title": "Ansprechpartner",
        "menu_title": "Speiseplan",
        "menu_today": "Heute",
        "menu_tomorrow": "Morgen",
        "menu_alt": "Alternativ",
        "menu_none": "Kein Plan",
        "weekdays": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
        "weekdays_short": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
        "months": [
            "Januar",
            "Februar",
            "März",
            "April",
            "Mai",
            "Juni",
            "Juli",
            "August",
            "September",
            "Oktober",
            "November",
            "Dezember",
        ],
        "today": "heute",
        "tomorrow": "morgen",
        "state_words": {
            "ordered": "Bestellt",
            "open": "Offen",
            "missed": "Frist verpasst",
            "not_offered": "Kein Essen",
            "unavailable": "Nicht verfügbar",
            "unknown": "Unbekannt",
        },
        "missed_title": "Nicht bestellt",
        "missed_one": "'Essen für ' ~ ns.missed[0] ~ ' ist nicht bestellt.'",
        "missed_many": "'Nicht bestellt: ' ~ ns.missed | join(', ') ~ '.'",
        "ask_kita": "Die Frist ist vorbei.",
        "open_one": "Eine Sache ist offen",
        "open_many": "' Sachen sind offen'",
        "order_item": "'Essen für ' ~ first.n ~ ' ' ~ first.label ~ ' bestellen.'",
        "reply_item": "'Rückmeldung: ' ~ title",
        "more": "' Dazu ' ~ (total - 1) ~ ' weitere.'",
        "deadline_pill": "'Frist ' ~ dayl ~ ', ' ~ dl.strftime('%H:%M')",
        "left": "' · noch ' ~ left",
        "hours": "Std.",
        "minutes": "Min.",
        "reply_pill": "'Antwort bis ' ~ dlabel(msgs[0].frist)",
        "closed_title": "Kita heute geschlossen",
        "tomorrow_open": "Morgen ist wieder geöffnet.",
        "tomorrow_closed": "Morgen ist ebenfalls geschlossen.",
        "calm_title": "Heute ist nichts zu tun",
        "calm_ordered": "Essen für heute und morgen ist bestellt. Keine Rückmeldung offen.",
        "calm_nothing": "Es gibt nichts zu bestellen. Keine Rückmeldung offen.",
        "todo_title": "Noch nicht eingerichtet",
        "todo_sub": (
            "Das ist erst die Vorlage, deshalb siehst du hier noch keine echten Daten. So richtest du sie ein:"
            "<br>1. Dashboard bearbeiten (Stift), dann ⋮ → Raw-Konfigurationseditor."
            "<br>2. Mit Suchen und Ersetzen <b>{{ 'KI' ~ 'ND' }}</b> durch den Vornamen deines Kindes ersetzen, "
            "zum Beispiel Finn."
            "<br>3. <b>{{ 'ki' ~ 'nd' }}</b> durch denselben Namen in Kleinbuchstaben ersetzen, zum Beispiel finn."
            "<br>4. Speichern. Fertig."
        ),
        "todo_kid": "Noch keine Daten. Richte zuerst die Vorlage ein, die Anleitung steht oben.",
        "nodata_title": "Keine aktuellen Daten",
        "nodata_sub": "KitaPlus ist gerade nicht erreichbar, oder die Entitäten des Kindes fehlen (Namen prüfen unter Einstellungen → Entitäten).",
        "meal_for": "Essen für",
        "row_today": "Heute",
        "row_tomorrow": "Morgen",
        "next_deadline": "Nächste Bestellfrist",
        "board": "Schwarzes Brett",
        "no_post": "Kein Beitrag am Schwarzen Brett.",
        "attached": "Anhang",
        "untitled": "Ohne Titel",
        "earlier": "Davor",
        "your_answer": "Deine Antwort",
        "until": "bis",
        "event": "Termin",
        "mailbox": "Postfach",
        "messages": "Nachrichten",
        "message_one": "Nachricht",
        "no_reply_open": "keine Rückmeldung offen",
        "reply_until": "Rückmeldung bis",
        "next": "Als Nächstes",
        "no_dates": "Keine anstehenden Termine.",
        "closure": "Schließtag",
        "clock": "Uhr",
        "balance": "Guthaben Verpflegung",
        "date_expr": "wd[now().weekday()] ~ ', ' ~ now().day ~ '. ' ~ mo[now().month - 1]",
        "date_numeric": "'%02d' | format(d.day) ~ '.' ~ '%02d' | format(d.month) ~ '.'",
    },
    "en": {
        "title": "Kita",
        "view_today": "Today",
        "view_wall": "Wall",
        "view_calendar": "Calendar",
        "app": "KitaPlus",
        "kita_today": "Kita today",
        "kita_tomorrow": "Kita tomorrow",
        "kita_hours": "Opening hours today",
        "contacts_title": "Contacts",
        "menu_title": "Menu",
        "menu_today": "Today",
        "menu_tomorrow": "Tomorrow",
        "menu_alt": "Alternative",
        "menu_none": "No plan",
        "weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "weekdays_short": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "months": [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ],
        "today": "today",
        "tomorrow": "tomorrow",
        "state_words": {
            "ordered": "Ordered",
            "open": "Open",
            "missed": "Deadline missed",
            "not_offered": "No meal",
            "unavailable": "Unavailable",
            "unknown": "Unknown",
        },
        "missed_title": "Not ordered",
        "missed_one": "'The meal for ' ~ ns.missed[0] ~ ' is not ordered.'",
        "missed_many": "'Not ordered: ' ~ ns.missed | join(', ') ~ '.'",
        "ask_kita": "The deadline has passed.",
        "open_one": "One thing is open",
        "open_many": "' things are open'",
        "order_item": "'Order the meal for ' ~ first.n ~ ' ' ~ first.label ~ '.'",
        "reply_item": "'Reply needed: ' ~ title",
        "more": "' Plus ' ~ (total - 1) ~ ' more.'",
        "deadline_pill": "'Deadline ' ~ dayl ~ ', ' ~ dl.strftime('%H:%M')",
        "left": "' · ' ~ left ~ ' left'",
        "hours": "h",
        "minutes": "min",
        "reply_pill": "'Reply by ' ~ dlabel(msgs[0].frist)",
        "closed_title": "Kita closed today",
        "tomorrow_open": "Tomorrow it is open again.",
        "tomorrow_closed": "Tomorrow it is closed as well.",
        "calm_title": "Nothing to do today",
        "calm_ordered": "Meals for today and tomorrow are ordered. No reply needed.",
        "calm_nothing": "There is nothing to order. No reply needed.",
        "todo_title": "Not set up yet",
        "todo_sub": (
            "This is only the template, so there is no real data here yet. To set it up:"
            "<br>1. Edit the dashboard (pencil), then ⋮ → Raw configuration editor."
            "<br>2. With find and replace, change <b>{{ 'KI' ~ 'ND' }}</b> to your child's first name, "
            "for example Finn."
            "<br>3. Change <b>{{ 'ki' ~ 'nd' }}</b> to the same name in lower case, for example finn."
            "<br>4. Save. Done."
        ),
        "todo_kid": "No data yet. Set up the template first, the instructions are at the top.",
        "nodata_title": "No current data",
        "nodata_sub": "KitaPlus cannot be reached right now, or the child's entities are missing (check the names under Settings → Entities).",
        "meal_for": "Meals for",
        "row_today": "Today",
        "row_tomorrow": "Tomorrow",
        "next_deadline": "Next order deadline",
        "board": "Bulletin board",
        "no_post": "No post on the bulletin board.",
        "attached": "Attachment",
        "untitled": "Untitled",
        "earlier": "Earlier",
        "your_answer": "Your answer",
        "until": "until",
        "event": "Appointment",
        "mailbox": "Mailbox",
        "messages": "messages",
        "message_one": "message",
        "no_reply_open": "no reply needed",
        "reply_until": "Reply by",
        "next": "Coming up",
        "no_dates": "No upcoming dates.",
        "closure": "Closure day",
        "clock": "",
        "balance": "Meal account balance",
        "date_expr": "wd[now().weekday()] ~ ', ' ~ now().day ~ ' ' ~ mo[now().month - 1]",
        "date_numeric": "d.day ~ ' ' ~ mon[d.month - 1]",
    },
}

# Plain signs: an inline <ha-icon> grows to the size of the heading in Home Assistant, a sign stays text-sized.
ICON = {"ordered": "✓", "open": "○", "missed": "✕", "not_offered": "–"}
BOARD_EXCERPT = 100  # characters: about two lines on a phone (the wall display)
FULL_TEXT = 320  # characters of a description or message text on the full cards, cut after a whole word
TITLE_LENGTH = 80  # about two lines
WORD_LENGTH = 24  # longer words (web addresses) are cut so they cannot break the layout


class Ids:
    """Entity ids for one language and one child (or the placeholder), guessed from the usual names."""

    def __init__(self, language: str, child: str = PLACEHOLDER_ID) -> None:
        self.slug = SLUGS[language]
        self.child = child

    def account(self, domain: str, key: str) -> str:
        return f"{domain}.kitaplus_{self.slug[key]}"

    def of_child(self, domain: str, key: str) -> str:
        return f"{domain}.{self.child}_{self.slug[key]}"

    def available(self, domain: str, key: str) -> bool:
        """Does this child entity exist? The contact sensor only does when the user switched it on, so the
        ready-made files (which cannot know) leave its card out."""
        return key != "contacts"

    def account_available(self, domain: str, key: str) -> bool:
        """Does this account entity exist? The menu sensors only do with the option, so the ready-made files
        (which cannot know) leave the menu card out."""
        return key not in ("menu_today", "menu_tomorrow")


# The unique id suffix of each entity key (see sensor.py, binary_sensor.py, calendar.py). Unique ids start with
# the config entry id, child entities continue with the child id.
ACCOUNT_UNIQUE = {
    "board": "board",
    "messages": "messages",
    "pending": "pending_replies",
    "balance": "balance_",  # followed by the account id
    "closed_today": "closed_today",
    "closed_tomorrow": "closed_tomorrow",
    "appointments": "calendar_appointments",
    "closures": "calendar_closures",
    "upcoming": "upcoming",
    "menu_today": "menu_today",
    "menu_tomorrow": "menu_tomorrow",
}
CHILD_UNIQUE = {
    "status_today": "order_status_today",
    "status_tomorrow": "order_status_tomorrow",
    "next_deadline": "next_order_deadline",
    "meals": "calendar_meals",
    "hours_today": "opening_hours_today",
    "contacts": "contacts",
}

# Finds the entity id for a platform and a unique id (a prefix match when the unique id ends with "_").
Lookup = Callable[[str, str], str | None]


class RegistryIds(Ids):
    """Entity ids as they really are in this Home Assistant, whatever the language or the user renamed.

    Anything the registry does not know falls back to the usual name, so a card is never left without an id.
    """

    def __init__(self, language: str, entry_id: str, lookup: Lookup, child_id: int | None = None) -> None:
        super().__init__(language, PLACEHOLDER_ID)
        self._entry_id = entry_id
        self._lookup = lookup
        self._child_id = child_id

    def account(self, domain: str, key: str) -> str:
        unique = f"{self._entry_id}_{ACCOUNT_UNIQUE[key]}"
        return self._lookup(domain, unique) or super().account(domain, key)

    def of_child(self, domain: str, key: str) -> str:
        unique = f"{self._entry_id}_{self._child_id}_{CHILD_UNIQUE[key]}"
        return self._lookup(domain, unique) or super().of_child(domain, key)

    def available(self, domain: str, key: str) -> bool:
        return self._lookup(domain, f"{self._entry_id}_{self._child_id}_{CHILD_UNIQUE[key]}") is not None

    def account_available(self, domain: str, key: str) -> bool:
        return self._lookup(domain, f"{self._entry_id}_{ACCOUNT_UNIQUE[key]}") is not None


def slugify(name: str) -> str:
    """Like Home Assistant's slugify: sharp s becomes "ss", other accents are dropped (ü becomes u)."""
    ascii_name = unicodedata.normalize("NFKD", name.replace("ß", "ss")).encode("ascii", "ignore").decode()
    return "_".join("".join(c if c.isalnum() else " " for c in ascii_name.lower()).split())


def q(text: str) -> str:
    """A Jinja string literal (single quotes) for fixed text or a name."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def jlist(items: list[str]) -> str:
    return "[" + ", ".join(q(i) for i in items) + "]"


def fill(template: str, **values: str) -> str:
    """Replace @@NAME@@ markers. A marker may stand for text or for a Jinja expression."""
    for key, value in values.items():
        template = template.replace(f"@@{key}@@", value)
    assert "@@" not in template, "unfilled marker"
    return template.strip() + "\n"


# --------------------------------------------------------------------------------------------- templates

# Shared Jinja helpers. `clean` removes markup signs a Kita may type into titles and texts, collapses line breaks and
# cuts very long words (web addresses). Home Assistant has no bound on text lengths, so everything is shortened.
HELPERS = """
{%- set wd = @@WD@@ -%}
{%- set mon = @@MON@@ -%}
{%- macro clean(t) -%}
{%- set s = (t or '') | regex_replace('[<>&"`*_#\\\\[\\\\]]', '') | regex_replace('[\\n\\r\\t ]+', ' ') | trim -%}
{%- for w in s.split(' ') -%}{{ w | truncate(@@WORD@@, True, '…') }}{{ ' ' if not loop.last }}{%- endfor -%}
{%- endmacro -%}
{%- macro dlabel(iso) -%}
{%- set d = as_datetime(iso) -%}
{%- if d -%}{{ wd[d.weekday()] }} {{ @@DATE_NUMERIC@@ }}{%- endif -%}
{%- endmacro -%}
"""


def helpers(t: dict[str, Any]) -> str:
    return (
        fill(
            HELPERS,
            WD=jlist(t["weekdays_short"]),
            MON=jlist(t["months"][i][:3] for i in range(12))
            if False
            else jlist([m[:3] for m in t["months"]]),
            WORD=str(WORD_LENGTH),
            DATE_NUMERIC=t["date_numeric"],
        ).rstrip("\n")
        + "\n"
    )


HEADER = """
{%- set wd = @@WEEKDAYS@@ -%}
{%- set mo = @@MONTHS@@ -%}
<small>{{ @@DATE@@ }}</small>

# @@APP@@
"""

HEADER_WALL = """
{%- set wd = @@WEEKDAYS@@ -%}
{%- set mo = @@MONTHS@@ -%}
## {{ wd[now().weekday()] }}

# {{ now().day }}. {{ mo[now().month - 1] }}
"""

HERO = """
{%- set kids = @@KIDS@@ -%}
{%- set ns = namespace(missed=[], opens=[], ordered=0, nodata=0) -%}
{%- for k in kids -%}
{%- for key, label in [('t', @@TODAY@@), ('m', @@TOMORROW@@)] -%}
{%- set st = states(k[key]) -%}
{%- if st == 'missed' -%}{%- set ns.missed = ns.missed + [k.n ~ ' ' ~ label] -%}{%- endif -%}
{%- if st == 'open' -%}{%- set ns.opens = ns.opens + [{'n': k.n, 'label': label, 'dl': k.d}] -%}{%- endif -%}
{%- if st == 'ordered' -%}{%- set ns.ordered = ns.ordered + 1 -%}{%- endif -%}
{%- if st in ['unavailable', 'unknown'] -%}{%- set ns.nodata = ns.nodata + 1 -%}{%- endif -%}
{%- endfor -%}
{%- endfor -%}
{%- set pending = '@@PENDING@@' -%}
{%- set pend = states(pending) | int(0) -%}
{%- set msgs = state_attr(pending, 'messages') or [] -%}
{%- set title = clean(msgs[0].titel if msgs else '') | trim -%}
{%- set total = ns.opens | count + pend -%}
{%- if kids | selectattr('n', 'eq', 'KI' ~ 'ND') | list | count > 0 -%}
<ha-alert alert-type="info" title="@@TODO_TITLE@@">@@TODO_SUB@@</ha-alert>
{%- elif ns.missed | count > 0 -%}
<ha-alert alert-type="warning" title="@@MISSED_TITLE@@">{{ (@@MISSED_ONE@@ if ns.missed | count == 1 else @@MISSED_MANY@@) | truncate(@@TITLE@@, True, '…') }} @@ASK_KITA@@</ha-alert>
{%- elif total > 0 -%}
{%- set first = ns.opens[0] if ns.opens else none -%}
{%- set dlstate = states(first.dl) if first else 'unknown' -%}
{%- set dl = (as_datetime(dlstate) | as_local) if dlstate not in ['unknown', 'unavailable', 'none', ''] else none -%}
{%- set text = (@@ORDER_ITEM_O@@ if first else @@REPLY_ITEM@@) -%}
{%- set pill = '' -%}
{%- if dl and dl > now() -%}
{%- set mins = ((dl - now()).total_seconds() // 60) | int -%}
{%- set left = ((mins // 60) ~ ' @@HOURS@@' ~ (' ' ~ (mins % 60) ~ ' @@MINUTES@@' if mins % 60 else '')) if mins >= 60 else (mins ~ ' @@MINUTES@@') -%}
{%- set dayl = @@TODAY@@ if dl.date() == now().date() else (@@TOMORROW@@ if (dl.date() - now().date()).days == 1 else wd[dl.weekday()]) -%}
{%- set pill = @@DEADLINE_PILL@@ ~ @@LEFT@@ -%}
{%- elif not first and msgs and msgs[0].frist -%}
{%- set pill = @@REPLY_PILL@@ -%}
{%- endif -%}
<ha-alert alert-type="warning" title="{{ @@OPEN_ONE@@ if total == 1 else total ~ @@OPEN_MANY@@ }}">{{ text | truncate(@@TITLE@@, True, '…') }}{{ @@MORE@@ if total > 1 else '' }}{% if pill %}<br><b>{{ pill }}</b>{% endif %}</ha-alert>
{%- elif is_state('@@CLOSED_TODAY@@', 'on') -%}
{%- set reason = clean(state_attr('@@CLOSED_TODAY@@', 'reason')) | trim -%}
### <ha-icon icon="mdi:calendar-remove"></ha-icon> @@CLOSED_TITLE@@

{{ reason ~ '. ' if reason else '' }}{{ '@@TOMORROW_CLOSED@@' if is_state('@@CLOSED_TOMORROW@@', 'on') else '@@TOMORROW_OPEN@@' }}
{%- elif ns.nodata > 0 or states(pending) in ['unavailable', 'unknown'] -%}
<ha-alert alert-type="warning" title="@@NODATA_TITLE@@">@@NODATA_SUB@@</ha-alert>
{%- else -%}
<ha-alert alert-type="info" title="@@CALM_TITLE@@">{{ '@@CALM_ORDERED@@' if ns.ordered > 0 else '@@CALM_NOTHING@@' }}</ha-alert>
{%- endif -%}
"""

KID = """
@@HELPERS@@
{%- set words = @@WORDS@@ -%}
{%- set icons = @@ICONS@@ -%}
### <ha-icon icon="mdi:silverware-fork-knife"></ha-icon> @@MEAL_FOR@@ @@NAME@@
{% if '@@NAME@@' == 'KI' ~ 'ND' -%}
@@TODO_KID@@
{%- else -%}
{% for ent, label in [('@@TODAY_ENTITY@@', '@@ROW_TODAY@@'), ('@@TOMORROW_ENTITY@@', '@@ROW_TOMORROW@@')] %}
{%- set st = states(ent) -%}
{%- set meal = clean(state_attr(ent, 'meal')) | trim -%}

**{{ label }}** · {{ icons[st] if st in icons else '?' }} **{{ words[st] if st in words else st }}**
{% if st != 'not_offered' and meal -%}
{{ meal | truncate(@@TITLE@@, True, '…') }}
{% endif %}
{% endfor %}
{%- set dlstate = states('@@DEADLINE_ENTITY@@') -%}
{%- if dlstate not in ['unknown', 'unavailable', 'none', ''] -%}
{%- set dl = as_datetime(dlstate) | as_local -%}
{%- set dayl = @@TODAY@@ if dl.date() == now().date() else (@@TOMORROW@@ if (dl.date() - now().date()).days == 1 else wd[dl.weekday()] ~ ' ' ~ ('%02d' | format(dl.day)) ~ '.' ~ ('%02d' | format(dl.month)) ~ '.') %}

<small>@@NEXT_DEADLINE@@: <b>{{ dayl }}, {{ dl.strftime('%H:%M') }}</b></small>
{%- endif -%}
{%- endif -%}
"""

BOARD = """
@@HELPERS@@
### <ha-icon icon="mdi:bulletin-board"></ha-icon> @@BOARD@@
{% set posts = state_attr('@@ENTITY@@', 'posts') or [] -%}
{% if posts | count == 0 -%}
@@NO_POST@@
{%- else -%}
{%- set p = posts[0] -%}
{%- set head = clean(p.titel) | trim -%}

**{{ (head if head else '@@UNTITLED@@') | truncate(@@TITLE@@, True, '…') }}**
{% if p.datum %}
<small>{{ dlabel(p.datum) }}{% if p.ende %} · @@UNTIL@@ {{ dlabel(p.ende) }}{% endif %}</small>
{% endif -%}
@@EXCERPT@@
@@EVENT@@
{%- for o in posts[1:4] %}
{% if loop.first %}
---
<small>@@EARLIER@@</small>
{% endif %}
**{{ (clean(o.titel) | trim or '@@UNTITLED@@') | truncate(@@TITLE@@, True, '…') }}** · <small>{{ dlabel(o.datum) if o.datum else '' }}</small>
{% endfor -%}
{%- endif -%}
"""

BOARD_EVENT = """
{%- if p.termin -%}
{%- set begin = as_datetime(p.termin.beginn) | as_local -%}
{{ '\n' }}@@EVENT_LABEL@@: **{{ dlabel(p.termin.beginn) }}, {{ begin.strftime('%H:%M') }}@@CLOCK@@** · {{ clean(p.termin.name) | trim | truncate(@@TITLE@@, True, '…') }}
{% endif %}"""

EXCERPT = """
{%- set body = clean(p.text) | trim -%}
{% if body %}

> {{ body | truncate(@@LENGTH@@, False, ' …') }}
{% endif -%}
"""

# Attached files (a meal plan is often a PDF) open in a new tab through a signed, expiring Home Assistant address.
# Only addresses of this integration are linked; anything else is shown as plain text.
ATTACHMENTS = """
{%- set files = (p.attachments or [])[:2] -%}
{% if files %}
@@ATTACHED@@: {% for f in files %}{% set label = clean(f.name) | trim | truncate(@@TITLE@@, True, '…') %}{% if f.url and f.url.startswith('/api/kitaplus/') %}<a href="{{ f.url }}" target="_blank" rel="noopener">{{ label }}</a>{% else %}{{ label }}{% endif %}{{ ', ' if not loop.last }}{% endfor %}
{% endif -%}
"""


MAIL = """
@@HELPERS@@
{%- set count = states('@@ENTITY@@') | int(0) -%}
{%- set items = state_attr('@@ENTITY@@', 'messages') or [] -%}
{%- set replies = state_attr('@@PENDING@@', 'messages') or [] -%}
### <ha-icon icon="mdi:email-outline"></ha-icon> @@MAILBOX@@ · {{ count }} {{ '@@MESSAGE_ONE@@' if count == 1 else '@@MESSAGES@@' }}
{% for m in items[:@@LIMIT@@] %}
{%- set head = clean(m.titel) | trim -%}
{%- set due = namespace(value='') -%}
{%- for r in replies if r.id == m.id and r.frist -%}{%- set due.value = r.frist -%}{%- endfor %}

**{{ (head if head else '@@UNTITLED@@') | truncate(@@TITLE@@, True, '…') }}**
{{ dlabel(m.datum) if m.datum else '' }}{% if due.value %} · **@@REPLY_UNTIL@@ {{ dlabel(due.value) }}**{% elif @@WALL@@ %} · @@NO_REPLY_OPEN@@{% endif %}
{% endfor -%}
"""

MAIL_FULL = """
@@HELPERS@@
{%- set count = states('@@ENTITY@@') | int(0) -%}
{%- set items = state_attr('@@ENTITY@@', 'messages') or [] -%}
{%- set replies = state_attr('@@PENDING@@', 'messages') or [] -%}
### <ha-icon icon="mdi:email-outline"></ha-icon> @@MAILBOX@@ · {{ count }} {{ '@@MESSAGE_ONE@@' if count == 1 else '@@MESSAGES@@' }}
{% for m in items[:@@LIMIT@@] %}
{%- set head = clean(m.titel) | trim -%}
{%- set body = clean(m.text) | trim -%}
{%- set due = namespace(value='') -%}
{%- for r in replies if r.id == m.id and r.frist -%}{%- set due.value = r.frist -%}{%- endfor -%}
{%- set picked = namespace(items=[]) -%}
{%- for o in (m.umfrage.optionen if m.umfrage else []) if o.gewaehlt -%}{%- set picked.items = picked.items + [clean(o.text) | trim] -%}{%- endfor %}
{% if not loop.first %}
---
{% endif %}
**{{ (head if head else '@@UNTITLED@@') | truncate(@@TITLE@@, True, '…') }}**
<small>{{ dlabel(m.datum) if m.datum else '' }}{% if due.value %} · <b>@@REPLY_UNTIL@@ {{ dlabel(due.value) }}</b>{% endif %}</small>
{% if body %}

> {{ body | truncate(@@LENGTH@@, False, ' …') }}
{% endif %}
{% if picked.items %}

<small>✓ @@YOUR_ANSWER@@: <b>{{ picked.items | join(' · ') | truncate(@@LENGTH@@, False, ' …') }}</b></small>
{% endif %}
{% endfor -%}
"""

NEXT = """
@@HELPERS@@
### <ha-icon icon="mdi:calendar"></ha-icon> @@NEXT@@
{% set entries = state_attr('@@ENTITY@@', 'entries') or [] -%}
{% if entries | count == 0 -%}
@@NO_DATES@@
{%- endif %}
{% for e in entries[:@@LIMIT@@] %}
{%- set head = clean(e.titel) | trim %}
**{{ dlabel(e.datum) }}** · {{ (head if head else '@@UNTITLED@@') | truncate(@@TITLE@@, True, '…') }}{% if e.zeit %} · {{ e.zeit }}@@CLOCK@@{% endif %}{% if e.schliesstag %} · **@@CLOSURE@@**{% endif %}
{% endfor -%}
"""

NEXT_FULL = """
@@HELPERS@@
### <ha-icon icon="mdi:calendar"></ha-icon> @@NEXT@@
{% set entries = state_attr('@@ENTITY@@', 'entries') or [] -%}
{% if entries | count == 0 -%}
@@NO_DATES@@
{%- endif %}
{% for e in entries[:@@LIMIT@@] %}
{%- set head = clean(e.titel) | trim -%}
{%- set about = clean(e.beschreibung) | trim %}
{% if not loop.first %}
---
{% endif %}
**{{ (head if head else '@@UNTITLED@@') | truncate(@@TITLE@@, True, '…') }}**{% if e.schliesstag %} · **@@CLOSURE@@**{% endif %}
<small>{{ dlabel(e.datum) }}{% if e.zeit %} · {{ e.zeit }}@@CLOCK@@{% endif %}</small>
{% if about %}

> {{ about | truncate(@@LENGTH@@, False, ' …') }}
{% endif %}
{% endfor -%}
"""


# ----------------------------------------------------------------------------------------------- cards


def markdown(content: str, *, text_only: bool = False) -> dict[str, Any]:
    card: dict[str, Any] = {"type": "markdown", "content": content}
    if text_only:
        card["text_only"] = True
    return card


def tile(entity: str, name: str, icon: str, *, content: list[str] | None = None) -> dict[str, Any]:
    card: dict[str, Any] = {"type": "tile", "entity": entity, "name": name, "icon": icon}
    if content:
        card["state_content"] = content
    return card


def header_card(t: dict[str, Any], *, wall: bool = False) -> dict[str, Any]:
    if wall:
        return markdown(
            fill(HEADER_WALL, WEEKDAYS=jlist(t["weekdays"]), MONTHS=jlist(t["months"])), text_only=True
        )
    content = fill(
        HEADER, WEEKDAYS=jlist(t["weekdays"]), MONTHS=jlist(t["months"]), DATE=t["date_expr"], APP=t["app"]
    )
    return markdown(content, text_only=True)


def hero_card(t: dict[str, Any], account: Ids, kids: Sequence[tuple[Ids, str]]) -> dict[str, Any]:
    entries = ", ".join(
        "{{'n': {}, 't': {}, 'm': {}, 'd': {}}}".format(
            q(name),
            q(ids.of_child("sensor", "status_today")),
            q(ids.of_child("sensor", "status_tomorrow")),
            q(ids.of_child("sensor", "next_deadline")),
        )
        for ids, name in kids
    )
    weekdays_helpers = fill(
        "{%- set wd = @@WD@@ -%}\n{%- macro clean(t) -%}\n{%- set s = (t or '') | regex_replace('[<>&\"`*_#\\\\[\\\\]]', '') | regex_replace('[\\n\\r\\t ]+', ' ') | trim -%}\n"
        "{%- for w in s.split(' ') -%}{{ w | truncate(@@WORD@@, True, '…') }}{{ ' ' if not loop.last }}{%- endfor -%}\n{%- endmacro -%}\n"
        "{%- macro dlabel(iso) -%}\n{%- set d = as_datetime(iso) -%}\n{%- set mon = @@MON@@ -%}\n"
        "{%- if d -%}{{ wd[d.weekday()] }} {{ @@DATE_NUMERIC@@ }}{%- endif -%}\n{%- endmacro -%}\n",
        WD=jlist(t["weekdays_short"]),
        MON=jlist([m[:3] for m in t["months"]]),
        WORD=str(WORD_LENGTH),
        DATE_NUMERIC=t["date_numeric"],
    )
    body = fill(
        HERO,
        KIDS="[" + entries + "]",
        TODAY=q(t["today"]),
        TOMORROW=q(t["tomorrow"]),
        PENDING=account.account("sensor", "pending"),
        MISSED_TITLE=t["missed_title"],
        MISSED_ONE=t["missed_one"],
        MISSED_MANY=t["missed_many"],
        TITLE="110",
        ASK_KITA=t["ask_kita"],
        ORDER_ITEM_O=t["order_item"],
        REPLY_ITEM=t["reply_item"],
        HOURS=t["hours"],
        MINUTES=t["minutes"],
        DEADLINE_PILL=t["deadline_pill"],
        LEFT=t["left"],
        REPLY_PILL=t["reply_pill"],
        OPEN_ONE=q(t["open_one"]),
        OPEN_MANY=t["open_many"],
        MORE=t["more"],
        CLOSED_TODAY=account.account("binary_sensor", "closed_today"),
        CLOSED_TOMORROW=account.account("binary_sensor", "closed_tomorrow"),
        CLOSED_TITLE=t["closed_title"],
        TOMORROW_OPEN=t["tomorrow_open"],
        TOMORROW_CLOSED=t["tomorrow_closed"],
        TODO_TITLE=t["todo_title"],
        TODO_SUB=t["todo_sub"],
        NODATA_TITLE=t["nodata_title"],
        NODATA_SUB=t["nodata_sub"],
        CALM_TITLE=t["calm_title"],
        CALM_ORDERED=t["calm_ordered"],
        CALM_NOTHING=t["calm_nothing"],
    )
    return markdown(weekdays_helpers + body, text_only=True)  # the alert is the frame, no second card border


def kita_cards(t: dict[str, Any], account: Ids, kids: Sequence[tuple[Ids, str]] = ()) -> list[dict[str, Any]]:
    """Is the Kita open today and tomorrow? The state in words; the reason (for example a bridge day) follows.

    Then the opening hours of today, one tile per child (the children can be at different facilities).
    """
    hours = [
        tile(
            ids.of_child("sensor", "hours_today"),
            t["kita_hours"] if len(kids) == 1 else f"{name} · {t['kita_hours']}",
            "mdi:clock-time-eight-outline",
        )
        for ids, name in kids
        if ids.available("sensor", "hours_today")
    ]
    return [
        tile(
            account.account("binary_sensor", "closed_today"),
            t["kita_today"],
            "mdi:school-outline",
            content=["state", "reason"],
        ),
        tile(
            account.account("binary_sensor", "closed_tomorrow"),
            t["kita_tomorrow"],
            "mdi:school-outline",
            content=["state", "reason"],
        ),
        *hours,
    ]


CONTACTS = """
@@HELPERS@@
{%- set people = state_attr('@@ENTITY@@', 'contacts') or [] -%}
### <ha-icon icon="mdi:account-box-outline"></ha-icon> @@TITLE@@
{% for p in people %}
{%- set tel = (p.telefon or '') | regex_replace('[^0-9+]', '') -%}
{%- set mail = (p.email or '') | regex_replace('[^A-Za-z0-9@._+-]', '') %}
**{{ clean(p.name) }}**{% if p.funktion %} · {{ clean(p.funktion) }}{% endif %}
{% if tel %}[📞 {{ tel }}](tel:{{ tel }}){% endif %}{% if tel and mail %} · {% endif %}{% if mail %}[✉ {{ mail }}](mailto:{{ mail }}){% endif %}
{% endfor -%}
"""


def contacts_card(t: dict[str, Any], ids: Ids, name: str, *, several: bool) -> dict[str, Any]:
    """The facility's contact persons with links to call or write. Phone and address are cut down to the
    characters they may have, so nothing else can end up in a link."""
    title = f"{name} · {t['contacts_title']}" if several else t["contacts_title"]
    content = fill(
        CONTACTS,
        HELPERS=helpers(t),
        ENTITY=ids.of_child("sensor", "contacts"),
        TITLE=title.replace("{", "").replace("%", ""),
    )
    return markdown(content)


MENU = """
@@HELPERS@@
### <ha-icon icon="mdi:food"></ha-icon> @@TITLE@@
{% for entity, label in [('@@TODAY@@', '@@LABEL_TODAY@@'), ('@@TOMORROW@@', '@@LABEL_TOMORROW@@')] %}
{%- set dish = states(entity) -%}
{%- set alt = state_attr(entity, 'alternative') %}
**{{ label }}:** {{ clean(dish) if dish not in ['unknown', 'unavailable', 'none'] else '@@NONE@@' }}{% if alt %} · @@ALT@@: {{ clean(alt) }}{% endif %}

{% endfor -%}
"""


def menu_card(t: dict[str, Any], account: Ids) -> dict[str, Any]:
    """Today's and tomorrow's dish from the menu plan PDF. Allergens stay in the sensor attributes: a plan
    read from a PDF is never shown as a safe answer to an allergy."""
    content = fill(
        MENU,
        HELPERS=helpers(t),
        TITLE=t["menu_title"],
        TODAY=account.account("sensor", "menu_today"),
        TOMORROW=account.account("sensor", "menu_tomorrow"),
        LABEL_TODAY=t["menu_today"],
        LABEL_TOMORROW=t["menu_tomorrow"],
        NONE=t["menu_none"],
        ALT=t["menu_alt"],
    )
    return markdown(content)


def kid_card(t: dict[str, Any], ids: Ids, name: str) -> dict[str, Any]:
    content = fill(
        KID,
        HELPERS=helpers(t),
        WORDS="{" + ", ".join(f"{q(k)}: {q(v)}" for k, v in t["state_words"].items()) + "}",
        ICONS="{" + ", ".join(f"{q(k)}: {q(v)}" for k, v in ICON.items()) + "}",
        MEAL_FOR=t["meal_for"],
        NAME=name.replace("{", "").replace("%", ""),
        TODAY_ENTITY=ids.of_child("sensor", "status_today"),
        TOMORROW_ENTITY=ids.of_child("sensor", "status_tomorrow"),
        ROW_TODAY=t["row_today"],
        ROW_TOMORROW=t["row_tomorrow"],
        TITLE=str(TITLE_LENGTH),
        DEADLINE_ENTITY=ids.of_child("sensor", "next_deadline"),
        TODAY=q(t["today"]),
        TOMORROW=q(t["tomorrow"]),
        NEXT_DEADLINE=t["next_deadline"],
        TODO_KID=t["todo_kid"],
    )
    return markdown(content)


def board_card(t: dict[str, Any], account: Ids, *, wall: bool = False) -> dict[str, Any]:
    excerpt = "" if wall else fill(EXCERPT, LENGTH=str(FULL_TEXT)).strip("\n")
    excerpt += fill(ATTACHMENTS, ATTACHED=t["attached"], TITLE=str(TITLE_LENGTH)).strip("\n")
    content = fill(
        BOARD,
        HELPERS=helpers(t),
        BOARD=t["board"],
        ENTITY=account.account("sensor", "board"),
        NO_POST=t["no_post"],
        UNTITLED=t["untitled"],
        EARLIER=t["earlier"],
        UNTIL=t["until"],
        EVENT=fill(
            BOARD_EVENT,
            EVENT_LABEL=t["event"],
            CLOCK=f" {t['clock']}" if t["clock"] else "",
            TITLE=str(TITLE_LENGTH),
        ),
        TITLE=str(TITLE_LENGTH),
        EXCERPT=excerpt,
    )
    return markdown(content)


def mail_card(t: dict[str, Any], account: Ids, *, wall: bool = False) -> dict[str, Any]:
    content = fill(
        MAIL if wall else MAIL_FULL,
        HELPERS=helpers(t),
        ENTITY=account.account("sensor", "messages"),
        PENDING=account.account("sensor", "pending"),
        MAILBOX=t["mailbox"],
        MESSAGES=t["messages"],
        MESSAGE_ONE=t["message_one"],
        UNTITLED=t["untitled"],
        TITLE=str(TITLE_LENGTH),
        LIMIT="1" if wall else "2",
        REPLY_UNTIL=t["reply_until"],
        NO_REPLY_OPEN=t["no_reply_open"],
        WALL="true" if wall else "false",
        LENGTH=str(FULL_TEXT),
        YOUR_ANSWER=t["your_answer"],
    )
    return markdown(content)


def next_card(t: dict[str, Any], account: Ids, *, wall: bool = False) -> dict[str, Any]:
    content = fill(
        NEXT if wall else NEXT_FULL,
        HELPERS=helpers(t),
        NEXT=t["next"],
        ENTITY=account.account("sensor", "upcoming"),
        NO_DATES=t["no_dates"],
        LIMIT="2" if wall else "3",
        UNTITLED=t["untitled"],
        TITLE=str(TITLE_LENGTH),
        CLOCK=f" {t['clock']}" if t["clock"] else "",
        CLOSURE=t["closure"],
        LENGTH=str(FULL_TEXT),
    )
    return markdown(content)


def balance_card(t: dict[str, Any], account: Ids) -> dict[str, Any]:
    return tile(account.account("sensor", "balance"), t["balance"], "mdi:wallet-outline", content=["state"])


def calendar_card(account: Ids, ids_for: list[Ids]) -> dict[str, Any]:
    """One calendar card for the full picture: it brings its own switch between list, week and month."""
    entities = [account.account("calendar", "appointments"), account.account("calendar", "closures")]
    entities += [ids.of_child("calendar", "meals") for ids in ids_for]
    return {"type": "calendar", "entities": entities, "initial_view": "listWeek"}


# --------------------------------------------------------------------------------------------- dashboard


def _grid(cards: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "grid", "cards": cards}


def _view(
    title: str, path: str, icon: str, sections: list[dict[str, Any]], *, columns: int | None = None
) -> dict[str, Any]:
    view: dict[str, Any] = {"title": title, "path": path, "icon": icon, "type": "sections"}
    if columns:
        view["max_columns"] = columns
    view["sections"] = sections
    return view


def _kids(language: str, children: list[str] | None) -> list[tuple[Ids, str]]:
    if children:
        return [(Ids(language, slugify(name)), name) for name in children]
    return [(Ids(language), PLACEHOLDER_NAME)]


def build(language: str, children: list[str] | None = None) -> dict[str, Any]:
    """The complete dashboard. `children` are names as shown in Home Assistant; None keeps the placeholder."""
    return build_for(language, Ids(language), _kids(language, children))


def build_for(language: str, account: Ids, kids: Sequence[tuple[Ids, str]]) -> dict[str, Any]:
    """The dashboard for given entity ids: one (ids, display name) pair per child."""
    t = TEXT[language]
    ids_for = [ids for ids, _ in kids]
    contacts = [
        contacts_card(t, ids, name, several=len(kids) > 1)
        for ids, name in kids
        if ids.available("sensor", "contacts")
    ]

    if account.account_available("sensor", "menu_today"):
        contacts.append(menu_card(t, account))

    phone = [
        _grid([header_card(t), hero_card(t, account, kids), *kita_cards(t, account, kids), *contacts]),
        _grid([kid_card(t, ids, name) for ids, name in kids]),
        _grid(
            [board_card(t, account), mail_card(t, account), next_card(t, account), balance_card(t, account)]
        ),
    ]
    wall = [
        _grid(
            [header_card(t, wall=True), hero_card(t, account, kids), *kita_cards(t, account, kids), *contacts]
        ),
        _grid([kid_card(t, ids, name) for ids, name in kids]),
        _grid(
            [
                board_card(t, account, wall=True),
                mail_card(t, account, wall=True),
                next_card(t, account, wall=True),
                balance_card(t, account),
            ]
        ),
    ]
    return {
        "title": t["title"],
        "views": [
            _view(t["view_today"], "heute", "mdi:home-heart", phone, columns=1),
            _view(t["view_wall"], "wand", "mdi:television", wall, columns=3),
            _view(t["view_calendar"], "kalender", "mdi:calendar", [_grid([calendar_card(account, ids_for)])]),
        ],
    }


def single_cards(language: str) -> dict[str, dict[str, Any]]:
    """Stand-alone cards for people who already have a dashboard (one child, placeholders)."""
    t = TEXT[language]
    account = Ids(language)
    kids = _kids(language, None)
    ids = kids[0][0]
    de = language == "de"
    return {
        "status" if not de else "status": hero_card(t, account, kids),
        "kita": {"type": "grid", "columns": 2, "square": False, "cards": kita_cards(t, account, kids)},
        "essen" if de else "meals": kid_card(t, ids, PLACEHOLDER_NAME),
        "schwarzes_brett" if de else "bulletin_board": board_card(t, account),
        "postfach" if de else "mailbox": mail_card(t, account),
        "als_naechstes" if de else "coming_up": next_card(t, account),
        "guthaben" if de else "balance": balance_card(t, account),
        "kalender" if de else "calendar": calendar_card(account, [ids]),
    }


# ------------------------------------------------------------------------------------------------ output


class _Dumper(yaml.SafeDumper):
    """Multi-line strings (the markdown templates) are written as readable blocks."""


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str)


def _version() -> str:
    """The version from manifest.json. Reads a file, so the action passes the version in instead."""
    return str(json.loads((Path(__file__).resolve().parent / "manifest.json").read_text())["version"])


# The oldest integration the template works with: the status card needs the order status and deadline
# sensors, "Als Nächstes" needs the sensor "Nächste Termine" (0.3.1); attached files appear from 0.3.3.
MIN_INTEGRATION = "0.5.0"
HEADERS = {
    "de": (
        "# KitaPlus-Dashboard (Vorlage) · Version {version} · benötigt KitaPlus ab {minimum}\n"
        "# Einbau: Einstellungen → Dashboards → Dashboard hinzufügen → öffnen → ⋮ → Raw-Konfigurationseditor.\n"
        "# Ersetze KIND durch den Vornamen deines Kindes (Anzeige) und kind durch denselben Namen in Kleinbuchstaben\n"
        "# (so heißen die Entities, siehe Einstellungen → Entitäten). Mehrere Kinder: README in diesem Ordner.\n"
        "# Links zu angehängten Dateien (zum Beispiel Menüplan) brauchen KitaPlus ab 0.3.3.\n"
        "# Diese Datei wird erzeugt (scripts/build_dashboards.py), bitte nicht in der Vorlage selbst ändern.\n"
    ),
    "en": (
        "# KitaPlus dashboard (template) · version {version} · needs KitaPlus {minimum} or newer\n"
        "# Install: Settings → Dashboards → Add dashboard → open it → ⋮ → Raw configuration editor.\n"
        "# Replace KIND with your child's first name (display) and kind with the same name in lower case\n"
        "# (that is how the entities are named, see Settings → Entities). Several children: see the README here.\n"
        "# Links to attached files (for example the meal plan) need KitaPlus 0.3.3 or newer.\n"
        "# This file is generated (scripts/build_dashboards.py), please do not edit the template itself.\n"
    ),
}


def header(language: str, *, first_line_only: bool = False, version: str | None = None) -> str:
    text = HEADERS[language].format(version=version or _version(), minimum=MIN_INTEGRATION)
    return text.split("\n")[0] + "\n" if first_line_only else text


def ready_dashboard(
    language: str,
    entry_id: str,
    children: list[tuple[int, str]],
    lookup: Lookup,
) -> dict[str, Any]:
    """A dashboard for these children (id, name) with the entity ids found by `lookup`.

    It is the dashboard itself, so the whole answer of the action can be pasted into the raw configuration
    editor.
    """
    account = RegistryIds(language, entry_id, lookup)
    kids = [(RegistryIds(language, entry_id, lookup, child_id), name) for child_id, name in children]
    return build_for(language, account, kids)


def dump(data: Any, header: str = "") -> str:
    body = yaml.dump(
        data, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=110, default_flow_style=False
    )
    return str(header + body)


def write_all(root: Path) -> list[Path]:
    written: list[Path] = []
    root.mkdir(parents=True, exist_ok=True)
    for language in TEXT:
        target = root / f"kitaplus_{language}.yaml"
        target.write_text(dump(build(language), header(language)))
        written.append(target)
        cards_dir = root / "cards" / language
        cards_dir.mkdir(parents=True, exist_ok=True)
        for stale in cards_dir.glob("*.yaml"):
            stale.unlink()  # a card that no longer exists must not linger
        for name, card in single_cards(language).items():
            path = cards_dir / f"{name}.yaml"
            path.write_text(dump(card, header(language, first_line_only=True)))
            written.append(path)
    return written
