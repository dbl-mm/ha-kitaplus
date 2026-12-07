"""Typed shapes of the KitaPlus answers. Only the fields the integration reads are listed.

These are static types: the client trusts the shape at the edge, and the coordinator turns any
surprise (a missing key, a different type) into a clear, translated error instead of a crash.
"""

from __future__ import annotations

from typing import Any, NotRequired, TypedDict


class ParentAccountRef(TypedDict):
    """The parent account (elternkonto) a child belongs to."""

    id: int | None


class Hours(TypedDict):
    """Opening hours of one weekday, as "HH:MM"."""

    von: str
    bis: str


class Contact(TypedDict):
    """A contact person of the facility. Only read when the user switched the option on."""

    name: str
    funktion: str
    telefon: str
    email: str


class Child(TypedDict):
    """A child, reduced to what the integration needs (no birth date, no parents' contacts)."""

    id: int
    vorname: str | None
    istVppAktiv: bool
    elternkonto: ParentAccountRef
    oeffnungszeiten: NotRequired[list[Hours | None]]  # Monday to Sunday, None = no hours given
    ansprechpartner: NotRequired[list[Contact]]  # only with the option "show contacts"
    gruppe: str | None  # main group ("Stammgruppe"), for example the name of the class
    projektgruppen: list[str]  # project groups the child belongs to


class Event(TypedDict, total=False):
    """An appointment, closure day or public holiday."""

    id: int
    name: str | None
    startdatum: str | None
    enddatum: str | None
    istSchliesstag: bool
    istFeiertag: bool
    beschreibung: str | None  # the text the Kita wrote to the appointment


class Order(TypedDict, total=False):
    istAbbestellt: bool


class Variant(TypedDict, total=False):
    name: str | None
    preis: str | None
    istBestellbar: bool
    istAbbestellbar: bool
    bestellung: Order | None


class MealType(TypedDict, total=False):
    name: str | None
    varianten: list[Variant]


class Day(TypedDict, total=False):
    """One day of the meal plan with its meals and the orders for them."""

    datum: str | None
    mahlzeitArten: list[MealType]


class Attachment(TypedDict, total=False):
    """A file attached to a post. Only the name is used; downloading needs the signed-in app."""

    id: int
    name: str | None
    istDateiVorhanden: bool


class BoardPost(TypedDict, total=False):
    id: int
    datum: str | None
    titel: str | None
    text: str | None
    anhaenge: list[Attachment]
    ende: str | None  # until when the post stays on the board
    termin: Event | None  # an appointment attached to the post
    projektgruppeId: int | None  # set when the post is meant for a project group only
    nurElternbeirat: bool


class SurveyOption(TypedDict, total=False):
    id: int
    text: str | None


class Survey(TypedDict, total=False):
    titel: str | None
    hatFreitext: bool
    umfrageAntwortoptionen: list[SurveyOption]


class SurveyAnswer(TypedDict, total=False):
    antworten: list[Any]  # ids of the chosen options, as text
    freitext: str | None


class Note(TypedDict, total=False):
    datum: str | None
    titel: str | None
    text: str | None
    istBestaetigungspflichtig: bool
    rueckmeldefrist: str | None
    anhaenge: list[Attachment]
    umfrage: Survey | None
    umfrageAntwort: SurveyAnswer | None  # only in a parent's own answer


class Message(TypedDict, total=False):
    id: int
    abrufDatum: str | None
    istBeantwortet: bool
    nachricht: Note | None
    unterNachrichtToEmpfaengerList: list[Message]  # the replies, the parent's own answers among them


class OrderRules(TypedDict, total=False):
    """What a Kita says about its order deadline. Only the two texts the integration reads."""

    bestellfristEinzelText: str | None  # "... 1 Tage vor Essenausgabe um 11:00 Uhr."
    fristSonstigesText: str | None  # e.g. the rule that a deadline on a weekend or holiday moves back


class Account(TypedDict, total=False):
    id: int
    istAktiv: bool
    kontostand: str | None


class UpcomingEntry(TypedDict):
    """One of the next appointments or closure days, flattened for dashboards."""

    datum: str  # YYYY-MM-DD; an ongoing multi-day entry shows today
    zeit: str | None  # HH:MM for timed entries, None for all-day entries
    titel: str
    schliesstag: bool  # closure day or public holiday
    beschreibung: str  # what the Kita wrote to it, "" when nothing


class MealEntry(TypedDict):
    """One meal variant of a day, flattened by helpers.meals_on."""

    art: str | None
    variante: str | None
    preis: str | None
    bestellt: bool
    bestellbar: bool
    abbestellbar: bool


class PendingReply(TypedDict):
    id: int | None
    titel: str | None
    frist: str | None
