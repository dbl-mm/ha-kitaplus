# Sicherheit

## Schwachstelle melden
Bitte nutze **GitHub → Security → „Report a vulnerability“** (privat). Eröffne dafür kein öffentliches Issue.

## Bitte niemals posten
In Issues, Logs oder Diagnostics-Dateien dürfen **nie** stehen: Passwörter, Tokens (`Authorization`, `refresh_token`),
Namen von Kindern oder Eltern, E-Mail-Adressen, IBAN, Telefonnummern oder echte Antworten der KitaPlus-API.
Die Diagnostics-Datei der Integration schwärzt diese Daten, prüfe sie trotzdem vor dem Hochladen.

## Scriptable-Widget
Das Widget braucht ein langlebiges Zugriffstoken von Home Assistant. Hinweise dazu stehen in
[dashboards/scriptable/README.md](dashboards/scriptable/README.md#sicherheit).

## Was die Integration speichert
- E-Mail-Adresse und das Refresh-Token von KitaPlus in den Home-Assistant-Konfigurationsdaten (`.storage`).
- Die **Ansprechpartner der Kita** (Name, Telefon, E-Mail) werden nur eingelesen, wenn du die Option dafür einschaltest. Sie werden nicht in der Datenbank aufgezeichnet und stehen nicht in der Diagnose-Datei.
- Das **Passwort wird nie gespeichert**. Es wird nur während der Anmeldung im Arbeitsspeicher gehalten.
- Es werden keine Daten an Dritte gesendet. Die einzige Gegenstelle ist `eappbroker.kitaplus.de` über HTTPS.
