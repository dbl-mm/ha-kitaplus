# Changelog

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [SemVer](https://semver.org/lang/de/).

## [0.7.0]
### Neu
- **Anhänge immer herunterladen.** Unter **Konfigurieren** kannst du Bilder und PDFs aus dem Schwarzen Brett und dem Postfach als Download ausliefern lassen. So kannst du sie auf Android in einer Galerie oder PDF-App öffnen. Die Option ist standardmäßig aus.
- **Termine mit Beschreibung.** KitaPlus schickt zu vielen Terminen einen Text (zum Beispiel „Ab 04.11. starten wir mit dem Riesenmorgen …“). Die Integration hat ihn bisher nicht übernommen. Jetzt steht er als Beschreibung im Kalender **Termine** und im Attribut `beschreibung` der Einträge von **Nächste Termine**. Die Dashboard-Karte „Als Nächstes“ zeigt eine Kurzfassung (nicht auf dem Wand-Display).
- **Postfach mit allen Details.** Das Attribut `messages` des Sensors **Postfach** enthält jetzt pro Nachricht zusätzlich `frist` (Rückmeldefrist), `bestaetigung_noetig`, `beantwortet` und bei Umfragen `umfrage` mit Frage, allen Optionen und deiner Auswahl (`gewaehlt`) sowie deinem Freitext. Die Postfach-Karte zeigt einen Textauszug und „Deine Antwort“. Wer sein Dashboard schon eingebaut hat, nimmt die neuen Karten aus `dashboards/cards/` oder erzeugt sie mit der Aktion `kitaplus.dashboard_yaml` neu.
- **Schwarzes Brett mit allen Details.** Jeder Beitrag im Attribut `posts` bringt jetzt `termin` (ein am Beitrag hängender Termin mit Name, Beginn, Ende und Beschreibung), `ende` (bis wann der Beitrag hängt), `projektgruppe` (der Beitrag gilt nur für eine Projektgruppe) und `nur_elternbeirat`. Die Brett-Karte zeigt „bis Fr 11.12.“ und eine Zeile „Termin: Mo 07.12., 08:45 Uhr · Name“.
- **Übersichtlichere Karten.** „Als Nächstes“, Postfach und Schwarzes Brett setzen Titel (fett), Datum (klein) und Text (als eingerückter Zitatblock) voneinander ab, Einträge sind durch eine Linie getrennt. Texte werden erst nach rund 320 Zeichen und nur noch nach einem ganzen Wort gekürzt („…“ mitten im Wort gibt es nicht mehr). Das Wand-Display bleibt kompakt. Wer die Karten schon eingebaut hat, ersetzt sie durch die neuen aus `dashboards/cards/`.
- **Widget für iPhone und iPad.** In `dashboards/scriptable/` liegt ein Widget für die App Scriptable: nächster Termin, Schwarzes Brett, offene Rückmeldungen und Essen auf dem Home-Bildschirm.
- **Sofort abrufen, besser erklärt.** Der Dialog unter **Konfigurieren** und das README sagen jetzt, wie du mit der Aktion **Entität aktualisieren** das ganze Konto außerhalb des Intervalls abfragst.

### Sicherheit
- **Neue Version von `pypdf` (7.3.1).** Die bisherige Version, mit der das Menüplan-PDF gelesen wird, hatte eine bekannte Schwachstelle: Ein präpariertes PDF konnte sehr viel Arbeitsspeicher belegen (CVE-2026-150312).

### Behoben
- Antwortet KitaPlus mit etwas anderem als JSON (zum Beispiel mit einer Fehlerseite), gilt das jetzt als normaler Abruffehler. Bisher konnte dabei das Öffnen eines Anhangs oder der Abruf mit Menüplan unerwartet abbrechen.

## [0.6.1]
### Neu
- **Abmeldungen nachvollziehbar machen.** Wird die Sitzung verloren, schreibt die Integration jetzt auf, **was** passiert ist: welche Abfrage abgelehnt wurde (Erneuerung oder normale Abfrage), die Meldung von KitaPlus, wann zuletzt alles funktioniert hat, bis wann das Token noch gültig war und welche Laufzeiten KitaPlus nennt. Das steht als Warnung im Protokoll (Filter `kitaplus`), im Text unter **Reparaturen** („Technischer Grund“), in der Diagnose-Datei und im (standardmäßig ausgeschalteten) Sensor **Sitzung gültig bis**. Es enthält keine Zugangsdaten und keine Token. Damit lässt sich die Ursache der Abmeldungen eingrenzen, statt zu raten.
- **Schwarzes Brett mit Verlauf.** Die Dashboard-Karte zeigt unter dem neuesten Beitrag jetzt die drei Beiträge davor (Datum und Titel). Wer sein Dashboard schon eingebaut hat, nimmt die neue Karte aus `dashboards/cards/` oder erzeugt sie mit der Aktion `kitaplus.dashboard_yaml` neu.
- **Speiseplan bleibt nach einem Neustart erhalten.** Der Plan kommt meist nur montags und verschwindet bald vom Schwarzen Brett. Bisher ging er mit jedem Neustart von Home Assistant (zum Beispiel nach einem Update) verloren. Jetzt wird der gelesene Plan gespeichert und gilt bis eine Woche nach dem letzten Tag. Ein unlesbares PDF (zum Beispiel eine Zeitung, in deren Text „Mittagessen“ vorkommt) verdeckt einen älteren, lesbaren Plan nicht mehr.
- **Speiseplan mit abgekürztem Monat.** Überschriften wie „07.-11. Dez“ (statt „November“) werden jetzt erkannt. Allergenzeilen, die im PDF abgeschnitten sind (sie enden mit einem Komma), werden für diesen Tag nicht angezeigt, statt unvollständig zu erscheinen.
- **Speiseplan: Warum fehlt er?** Die Diagnose-Datei hat jetzt den Abschnitt `menu` (Option an, Beiträge und PDF-Anhänge am Schwarzen Brett, gefundene Datei, Ergebnis wie „layout not recognised“ oder „no PDF with the keyword on the board“). Ein fehlgeschlagener Download steht jetzt als Warnung im Protokoll statt nur im Debug-Log.

## [0.6.0]
### Neu
- **Speiseplan aus dem PDF (Option, Standard aus, experimentell):** Veröffentlicht deine Kita den Speiseplan als PDF am Schwarzen Brett (Titel zum Beispiel „Mittagessen“), liest die Integration die Gerichte pro Tag und zeigt sie als Sensoren **Speiseplan heute** und **Speiseplan morgen**. Im Attribut stehen auch die **Alternative** („Alt: Geflügel“), vegetarische Kennzeichnung und die **Allergene** (nur, wenn der Plan genau eine „enthält“-Zeile pro Tag hat; immer mit dem Original vergleichen, Angaben ohne Gewähr). Das Dashboard bekommt eine Speiseplan-Karte. Das PDF wird nur einmal pro neuem Anhang geladen. Erkennt die Integration den Aufbau nicht, zeigt sie nichts an und rät nicht. Der Suchbegriff (Standard „Mittagessen“) steht in Titel, Text oder Anhangsname des Beitrags. Braucht die Bibliothek `pypdf` (wird von Home Assistant automatisch installiert).
- **Gruppe:** Neuer Sensor **Gruppe** pro Kind (Stammgruppe aus KitaPlus). Projektgruppen lassen sich unter **Konfigurieren** auswählen und stehen dann im Attribut `project_groups`.

## [0.5.0]
### Neu
- **Öffnungszeiten:** Neuer Sensor **Öffnungszeiten heute** pro Kind (zum Beispiel `07:00–16:00`; „Geschlossen“ an Schließtagen und Feiertagen, am Wochenende unbekannt, weil KitaPlus dafür keine Zeiten liefert). Die ganze Woche steht im Attribut `week`. Die Daten kommen aus der Kinderliste, die ohnehin einmal pro Tag abgerufen wird. Das Dashboard zeigt sie bei den Kita-Kacheln.
- **Ansprechpartner (Option, Standard aus):** Unter **Konfigurieren** lässt sich **Ansprechpartner der Kita anzeigen** einschalten. Dann gibt es pro Kind den Sensor **Ansprechpartner** (Name, Funktion, Telefon, E-Mail im Attribut `contacts`) und im Dashboard eine Karte mit Links zum Anrufen und Schreiben (Aktion „Dashboard erzeugen“). Es sind persönliche Daten der Mitarbeitenden: Ohne Option werden sie gar nicht eingelesen, mit Option nicht in der Datenbank aufgezeichnet und nicht in die Diagnose-Datei geschrieben. Beim Ausschalten der Option wird der Sensor wieder entfernt.

### Dokumentation
- **Empfehlung: ein eigener KitaPlus-Zugang für Home Assistant**, weil KitaPlus pro Konto nur eine Sitzung erlaubt. Neuer FAQ-Abschnitt (README und Wiki) zu Abmeldungen, Passkeys und dem zweiten Zugang.

### Geändert
- **Weniger unnötige Abmeldungen.** Wird das Token erneuert, warten gleichzeitige Abfragen aufeinander, damit nicht zwei dasselbe Refresh-Token benutzen (KitaPlus kann das alte danach ablehnen). Lehnt KitaPlus bei einer Abfrage das JWT ab, wird einmal erneuert und die Abfrage wiederholt, bevor die Sitzung als verloren gilt. Eine Erneuerung ist keine Anmeldung und zählt nicht als Fehlversuch. Meldest du dich in der KitaPlus-App an, bleibt es dabei: KitaPlus erlaubt nur eine Sitzung pro Konto.

## [0.4.2]
### Behoben
- **Anhänge wie .docx oder .xlsx hießen auf Android .bin** (Companion App). Office- und Textdokumente (Word, Excel, PowerPoint, OpenDocument, TXT, CSV) werden jetzt mit ihrem echten Typ ausgeliefert. Nennt KitaPlus keinen brauchbaren Typ, wird er aus dem Dateinamen abgeleitet. Sie bleiben ein Download (nie im Browser geöffnet), mit `nosniff` und Sandbox-Schutz. HTML, SVG und andere aktive Typen bleiben unverändert `application/octet-stream`. Danke an Tofi80 für Fund und Vorschlag (#18).

## [0.4.1]
### Behoben
- **Schwarzes Brett und Postfach zeigen den vollen Text.** Die Attribute `posts` und `messages` waren auf 500 Zeichen gekürzt. Sie werden nicht in der Datenbank aufgezeichnet, die Kürzung war also unnötig. Das Dashboard kürzt weiterhin selbst für die Anzeige.

### Geändert
- **Dokumentiert: KitaPlus erlaubt pro Konto nur eine aktive Sitzung.** Eine Anmeldung in der KitaPlus-App beendet die Sitzung der Integration und umgekehrt. README, Wiki und der Text beim erneuten Anmelden erklären das jetzt und empfehlen ein zweites Konto nur für Home Assistant.

## [0.4.0]
### Neu
- **Bestellfrist wird automatisch gelesen.** Die Integration holt die Frist der Kita (zum Beispiel „1 Tage vor Essenausgabe um 11:00 Uhr“) selbst aus KitaPlus (`/vpp/einrichtungen/index`), einmal pro Tag. Man muss sie nicht mehr eintragen. Was man unter **Konfigurieren** einträgt, hat weiter Vorrang. Versteht die Integration den Text nicht oder nennen mehrere Einrichtungen verschiedene Fristen, wird nichts geraten, und es gilt wie bisher die Angabe von KitaPlus je Mahlzeit. Aus der Antwort bleiben nur die beiden Fristtexte, Hilfetexte und Kontaktdaten werden sofort verworfen. Der Sensor **Nächste Bestellfrist** nennt im Attribut `rule_source`, woher die Frist stammt (`options` oder `kitaplus`).
- **Wochenende und Feiertage:** KitaPlus verschiebt eine Frist, die auf einen Samstag, Sonntag oder Feiertag fällt, auf den vorhergehenden Werktag. Die Integration rechnet das jetzt genauso (Feiertage aus den Terminen von KitaPlus, Schließtage der Kita zählen nicht).
- **Dashboard-Assistent:** Die Aktion **KitaPlus: Dashboard erzeugen** (`kitaplus.dashboard_yaml`) baut ein fertiges Dashboard für deine Kinder. Die Entity-IDs liest sie aus der Entity-Registry, sie stimmen also auch in der anderen Sprache oder nach dem Umbenennen, und es ist nichts mehr zu ersetzen. Die Antwort ist das Dashboard selbst und wird komplett in den Raw-Konfigurationseditor kopiert; wählbar sind Konto (bei mehreren) und Sprache (Standard: Sprache von Home Assistant). Die Aktion liest nur und sendet nichts an KitaPlus.
- **Wochenende als geschlossen zählen (Option, Standard aus):** „Heute geschlossen“ und „Morgen geschlossen“ melden normalerweise nur Schließtage und Feiertage aus KitaPlus. Wer samstags und sonntags „Geschlossen“ sehen will, schaltet die Option unter **Konfigurieren** ein; der Grund heißt dann „Wochenende“. Wer sie nicht einschaltet, merkt keinen Unterschied.
- **Hinweis nach der Einrichtung:** Ein neues Konto zeigt einmal eine Mitteilung, wie man das Dashboard erzeugt.
### Behoben
- Ein Vorname mit Leerzeichen am Ende (so liefert ihn KitaPlus manchmal) wird bereinigt: in Gerätenamen, im Ereignis `kitaplus_order_deadline` und im Dashboard.
### Geändert
- Der Dashboard-Generator liegt jetzt in der Integration (`custom_components/kitaplus/dashboard.py`), `scripts/build_dashboards.py` schreibt damit die Vorlagen. Die Dateien in `dashboards/` sind unverändert.
- Die Option „Nur Werktage zählen“ heißt jetzt „Frist von Wochenende und Feiertag auf den Werktag davor verschieben“. Sie zählt nicht mehr nur Werktage, sondern verschiebt wie KitaPlus. Für „1 Tag vorher“ kommt dasselbe heraus (Montag schließt am Freitag), bei mehr Tagen kann es sich unterscheiden. Steht die Regel im Hilfetext von KitaPlus, ist die Option schon eingestellt.

## [0.3.6]
### Geändert
- **Dashboard-Vorlage erklärt sich selbst:** Wer `KIND` und `kind` noch nicht ersetzt hat, sieht statt „Keine aktuellen Daten“ eine Anleitung („Noch nicht eingerichtet“, vier Schritte) und in der Kinderkarte „Noch keine Daten“ statt „Unbekannt“. Hat man den Namen eingetragen, verschwindet beides.
- **Korrektur Anhänge:** Das Öffnen einer angehängten Datei meldete „KitaPlus did not deliver the file“, weil der falsche Abruf benutzt wurde. Beiträge am Schwarzen Brett und Nachrichten holen ihre Dateien jetzt so wie die Eltern-App (`/orga_nachrichten/get_file` und `/nachrichten/get_file`). Die Adresse enthält nun die Quelle (`board` oder `message`), und eine Datei eines Beitrags kann nicht mehr mit der ID einer Nachricht abgerufen werden. Bei einem Fehler nennt die Meldung den Grund und das Protokoll enthält eine Warnung.
- README: Alle Tabellen sind Listen („Feld — Bedeutung“), weil HACS Tabellen mit ungleichen Spaltenbreiten und zentrierten Köpfen darstellt. In GitHub und im Wiki bleibt der Inhalt gleich.

## [0.3.5]
### Geändert
- Blueprints und Dashboard-Vorlagen nennen ihre **Version** und die **mindestens nötige Version der Integration** (Blueprints am Ende der Beschreibung, Dashboards im ersten Kommentar). `bump_version.py` schreibt die Angaben, Tests prüfen sie.
- README für die HACS-Ansicht angepasst: Logo und Vorschaubilder als einfache Markdown-Bilder (HACS zeigt weder `<picture>` noch relative Pfade), Import-Knöpfe der Blueprints als Textlinks.

## [0.3.4]
### Geändert
- README neu gegliedert: Schnellstart, Vorschaubilder gleich am Anfang, Funktionen als Liste, Blueprints als Liste mit Import-Knöpfen gleicher Größe; Logo und Bilder mit absoluten Adressen, damit sie auch in HACS erscheinen.
- Korrektur: Ein Beitrag oder eine Nachricht, die nach einer kurz verkürzten KitaPlus-Antwort wiederkam, löste die Ereignisse `kitaplus_new_board_post` und `kitaplus_new_message` ein zweites Mal aus.
- Intern verschlankt: gemeinsamer Anmeldeschritt im Einrichtungsablauf, gemeinsame Basis der Essens-Sensoren, Sensoren „Offene Rückmeldungen“ und „Nächste Bestellfrist“ rechnen nicht mehr doppelt.

## [0.3.3]
### Neu
- **Anhänge öffnen:** Dateien an Beiträgen und Nachrichten (zum Beispiel ein Menüplan als PDF) lassen sich in Home Assistant öffnen. Der Sensor nennt sie im Attribut `attachments` (Name und Adresse, höchstens 3), das Dashboard zeigt beim neuesten Beitrag „Anhang: …“ als Link, der in einem neuen Tab öffnet. Die Adresse wird von Home Assistant **signiert und läuft ab**; abrufbar sind nur Dateien, die gerade an einem Beitrag oder einer Nachricht hängen. PDF und Bilder werden angezeigt, alles andere nur als Download. Dateipfade und Einrichtungs-IDs aus der KitaPlus-Antwort werden nicht gespeichert.

## [0.3.2]
### Geändert
- GitHub Actions sind auf feste Commit-Versionen gesetzt und werden über Dependabot aktuell gehalten.
- Sicherheit: Der Diagnose-Export zeigt nur noch eine feste Liste harmloser Felder (statt unbekannte Felder durchzulassen) und schwärzt die Konto-ID. Meldungen des KitaPlus-Servers werden im Anmeldeformular und in den Reparaturen als reiner, gekürzter Text angezeigt. Dashboard-Texte können keine Links mehr enthalten.
- Dashboard: kleine Zeichen (✓ ○ ✕) statt großer Symbole, Abstand zwischen den Zeilen, „1 Nachricht“.
- Dashboard: Ist die Frist vorbei und nichts bestellt, meldet die Statuskarte neutral „Nicht bestellt. Die Frist ist vorbei.“ (gelb statt rot, ohne „Bitte bei der Kita nachfragen“), denn oft ist das Absicht. Die Statuskarte hat keinen doppelten Rahmen mehr.

## [0.3.1]
### Neu
- **Dashboard-Vorlagen nach Designvorlage neu aufgebaut:** Ansichten Heute (Handy), Wand (Tablet, drei Spalten) und Kalender; eine Statuskarte mit fester Rangfolge, Essen pro Kind, Brett, Postfach, „Als Nächstes“. Neuer Sensor **Nächste Termine** (die nächsten Termine und Schließtage in einer Liste).
- Der Datenschutz-Scan prüft auch neue, noch nicht hinzugefügte Dateien.

## [0.3.0]
### Neu
- **Bestellfrist deiner Kita** in den Optionen (Tage vor dem Essen, Uhrzeit, optional nur Werktage, Vorlaufzeit der Erinnerung). Beispiel: „1 Tag vor Essenausgabe um 11:00 Uhr“.
  - Der **Bestellstatus** springt **genau zur Frist** auf „Frist verpasst“, auch wenn der letzte Abruf älter ist.
  - Neuer Sensor **Nächste Bestellfrist** (Zeitstempel) pro Kind.
  - Das Ereignis `kitaplus_order_deadline` wird zur eingestellten Zeit vor der Frist ausgelöst, nur wenn der Tag noch nicht bestellt ist und nachdem frische Daten geholt wurden.
- Neuer Blueprint **„Erinnerung kurz vor der Bestellfrist“** (braucht keine Uhrzeit, der Zeitpunkt ergibt sich aus der Frist).
- Frühere Fassung: drei Ansichten (Heute, Mitteilungen, Kalender) statt vier. Hinweise erscheinen nur, wenn du etwas tun kannst, und der Bereich verschwindet sonst ganz. Pro Kind genügen zwei Kacheln („Bestellt · Mittagessen“). Entfallen sind Diagramm, Diagnose-Ansicht, doppelter Kalender und alle Wiederholungen. Formatierungszeichen in Titeln der Kita (zum Beispiel `**Gartenfest**`) erscheinen nicht mehr als Sternchen.
- Der Bestellstatus nennt das Gericht im Attribut `meal`.
- [Briefing für Designer](docs/designer-briefing.md): was an Daten verfügbar ist, wie aktuell es ist und was es nicht gibt.

## [0.2.0]
### Neu
- Konten werden an der stabilen KitaPlus-Konto-ID erkannt statt an der E-Mail; bestehende Einträge werden beim ersten Start einmal umgestellt.
- „Neu konfigurieren“ (E-Mail ändern, neu anmelden); es wird nur dasselbe Konto akzeptiert.
- Neue Kinder erscheinen ohne Neuladen, entfernte Kinder verschwinden als Gerät.
- Diagnose-Sensor „Sitzung gültig bis“ (standardmäßig aus), Geräte mit Modell und Link.
- Übersetzte Fehlermeldungen, Icons über `icons.json`, Beschreibungen zu allen Eingabefeldern.
- Dokumentation: Entfernen, Datenaktualisierung, Anwendungsfälle, Fehlerbehebung.
- **Bestellstatus** pro Kind für heute und morgen (Bestellt, Offen, Frist verpasst, Kein Essen). Er übernimmt die Angabe von KitaPlus, ob noch bestellt werden kann. Blueprint und Dashboard fordern nach verpasster Frist nicht mehr zum Bestellen auf.
- **7 Blueprints** (Essen-Erinnerung, Schließtag, Neue Mitteilung, Rückmeldung, Guthaben, Sitzung läuft ab, Tagesbriefing), per Knopf im README importierbar.
- **Dashboard-Vorlagen** (Heute, Kalender, Mitteilungen, Diagnose) auf Deutsch und Englisch, nur eingebaute Karten, plus Einzelkarten.
- Die Sensoren „Heute/Morgen geschlossen“ nennen den Grund im Attribut `reason`; Kacheln zeigen „Geschlossen/Geöffnet“ und „Nicht bestellt“ statt Ein/Aus.
- `quality_scale.yaml` (Selbsteinstufung Platinum), `mypy --strict`, 100 % Testabdeckung.
### Behoben
- Fehlerantworten werden auch bei komprimierten Antworten gelesen, damit Wartungs- und Serverhinweise nicht verloren gehen.
- Eine bestellte Mahlzeit ohne Namen zeigt „Bestellt“ statt eines Fehlers.

## [0.1.1]
### Behoben
- Absturz nach dem Neustart von Home Assistant (gespeicherte Sitzung ohne JWT).
- E-Mail wird exakt wie eingegeben gesendet (kein Kleinschreiben).
- Serverfehler (502/429) beim Login werden nicht mehr als falsches Passwort gewertet.
- Pause von 15 Minuten nach 2 Fehlversuchen, auch wenn der Dialog neu gestartet wird.
- Erneuertes Refresh-Token wird sofort gespeichert.
- Offene oder fehlerhafte Datumswerte lassen Entities nicht mehr abstürzen; Termine über zwei Monate erscheinen nicht doppelt.
- „Heute/Morgen“-Werte werden um Mitternacht neu berechnet.
### Neu
- Optionen: Abfrageintervall (15 bis 240 Minuten).
- Eigene Logos, GitHub-Release-Ablauf für Updates über HACS.

## [0.1.0]
- Erste Version (nur lesend): Schwarzes Brett, Postfach, Termine, Schließtage, Speiseplan, Bestellungen, Kontostand.
