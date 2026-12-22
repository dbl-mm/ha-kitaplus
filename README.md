![KitaPlus Logo](https://raw.githubusercontent.com/dbl-mm/ha-kitaplus/main/docs/img/logo-112.png)

# KitaPlus für Home Assistant

🇬🇧 [English version](README.en.md)

Inoffizielle Home-Assistant-Integration für die **kitaplus Eltern-App** (eltern.kitaplus.de). Sie zeigt Schwarzes Brett, Postfach, Termine und Schließtage, Speiseplan und Bestellungen sowie den Verpflegungs-Kontostand in Home Assistant an.


> **Wichtig, bitte lesen**
> - Dieses Projekt ist **nicht** von kitaplus und steht in keiner Verbindung zu kitaplus oder deiner Kita.
> - Es gibt keine öffentliche API. Die Integration nutzt dieselben Schnittstellen wie die Eltern-App im Browser. Sie kann **jederzeit nach einem Update von kitaplus aufhören zu funktionieren**.
> - Die Nutzung geschieht **auf eigene Verantwortung**. Prüfe, ob die Nutzungsbedingungen deiner Kita bzw. von kitaplus eine solche Nutzung erlauben.
> - Die Integration ist **nur lesend**. Es wird nichts bestellt, gebucht, abbestellt oder gemeldet.

**Schnell zu:** [Installation](#installation) · [Einrichtung](#einrichtung-und-anmeldung) · [Bestellfristen](#bestellfristen) · [Blueprints](#blueprints) · [Dashboard](#dashboard-vorlagen) · [Hilfe](#fehlerbehebung) · [Wiki](https://github.com/dbl-mm/ha-kitaplus/wiki)

## Neu in 0.7.0

- **Termine mit Beschreibung:** Der Text, den die Kita zu einem Termin schreibt, steht jetzt im Kalender (Beschreibung) und im Attribut `entries` von **Nächste Termine**. Die Dashboard-Karte „Als Nächstes“ zeigt eine Kurzfassung.
- **Postfach mit allen Details:** Jede Nachricht bringt Text, Rückmeldefrist, „beantwortet“ und bei Umfragen die Optionen mit deiner Auswahl (Attribut `umfrage`). Die Postfach-Karte zeigt einen Textauszug und deine Antwort.
- **Übersichtlichere Karten:** Titel, Datum und Text sind voneinander abgesetzt, längere Texte werden erst später und nur nach ganzen Wörtern gekürzt.
- **Schwarzes Brett mit Termin und Ende:** Beiträge zeigen einen angehängten Termin und bis wann sie hängen (Attribut `posts`, Brett-Karte).
- Davor (0.6.1): **Abmeldungen nachvollziehbar** (Reparaturen, Protokoll, Diagnose-Datei), Speiseplan bleibt nach einem Neustart erhalten, Schwarzes Brett mit Verlauf.
- Davor (0.6.0): **Speiseplan aus dem PDF** (Option, experimentell) und der Sensor **Gruppe**.
- Davor (0.5.0): **Öffnungszeiten**, optional **Ansprechpartner**, stabilere Anmeldung. Alles Weitere im [Changelog](CHANGELOG.md).

## So sieht es aus

> Entwurf des Designs (Mockups mit erfundenen Daten). In deinem Home Assistant wirkt es etwas schlichter, weil Farben, Schriften und Rundungen von deinem Theme kommen. Echte Bildschirmfotos folgen.

![Heute: nichts zu tun](https://raw.githubusercontent.com/dbl-mm/ha-kitaplus/main/docs/img/heute-nichts-zu-tun-klein.png) ![Heute: Essen für ein Kind noch offen](https://raw.githubusercontent.com/dbl-mm/ha-kitaplus/main/docs/img/heute-essen-offen-klein.png) ![Heute: Frist verpasst, dunkles Theme](https://raw.githubusercontent.com/dbl-mm/ha-kitaplus/main/docs/img/heute-frist-verpasst-dunkel-klein.png) ![Heute: Kita geschlossen](https://raw.githubusercontent.com/dbl-mm/ha-kitaplus/main/docs/img/heute-kita-geschlossen-klein.png)

## Funktionen

- **Schwarzes Brett:** neuester Titel, die letzten 5 Beiträge als Attribut `posts` (mit Text, Anhängen, angehängtem Termin und `ende`, bis wann der Beitrag hängt)
- **Postfach:** Anzahl der Nachrichten, die letzten 5 als Attribut `messages` (mit Text, Rückmeldefrist, „beantwortet“ und bei Umfragen den Optionen mit deiner Auswahl); **Offene Rückmeldungen**: Nachrichten, die bestätigt werden müssen, mit Frist
- **Kalender:** **Termine**, **Schließtage** (inkl. Feiertage) und pro Kind **Bestelltes Essen**; **Nächste Termine**: die nächsten Termine und Schließtage in einer Liste (Attribut `entries`, mit der Beschreibung des Termins)
- **Kita:** **Heute geschlossen**, **Morgen geschlossen** (Attribut `reason` nennt den Grund, zum Beispiel „Brückentag“); pro Kind **Öffnungszeiten heute** (zum Beispiel `07:00–16:00`, „Geschlossen“ an Schließtagen, am Wochenende unbekannt; die ganze Woche im Attribut `week`)
- **Speiseplan** (optional, experimentell): Gerichte pro Tag aus dem Speiseplan-PDF am Schwarzen Brett als **Speiseplan heute** und **Speiseplan morgen**, mit Alternative und Allergenen im Attribut (ohne Gewähr)
- **Gruppe:** pro Kind die Stammgruppe, dazu wählbare Projektgruppen im Attribut
- **Ansprechpartner** (optional, Option unter **Konfigurieren**): pro Kind Name, Funktion, Telefon und E-Mail der Ansprechpartner deiner Kita im Attribut `contacts`; das Dashboard zeigt sie mit Links zum Anrufen und Schreiben
- **Verpflegung:** pro Kind **Essen heute**, **Essen morgen**, **Bestellstatus heute**, **Bestellstatus morgen** (Bestellt, Offen, Frist verpasst, Kein Essen), **Nächste Bestellfrist**, **Morgen nicht bestellt**; pro Konto **Kontostand Verpflegung** (EUR)
- **Diagnose:** **Sitzung gültig bis** (standardmäßig deaktiviert): bis wann die gespeicherte Anmeldung gilt
- **Aktion:** **KitaPlus: Dashboard erzeugen** (`kitaplus.dashboard_yaml`) baut ein fertiges Dashboard für deine Kinder
- **Ereignisse:** `kitaplus_new_board_post`, `kitaplus_new_message` (mit `id` und `title`; nicht beim ersten Abruf), `kitaplus_order_deadline` (vor der Bestellfrist, siehe unten)

Jedes Kind erscheint als eigenes Gerät, dazu ein Gerät „KitaPlus“ für das Konto. Neue Kinder erscheinen ohne Neustart (spätestens nach 24 Stunden), Kinder, die KitaPlus nicht mehr nennt, werden als Gerät entfernt.

**Unterstützt:** Eltern-Zugänge der kitaplus Eltern-App mit E-Mail und Passwort, auch mit Zwei-Faktor (Authenticator-App oder E-Mail-Code). Getestet wurde mit einem Konto, einer Einrichtung und einem Kind. **Nicht unterstützt:** Konten, die sich nur per Passkey anmelden, sowie jede schreibende Funktion.

## Schnellstart

1. Im **Marktplatz** von Home Assistant nach **KitaPlus** suchen und herunterladen, dann Home Assistant neu starten. (Erscheint es noch nicht in der Suche: [Installation](#installation).)
2. **Einstellungen → Geräte & Dienste → Integration hinzufügen → KitaPlus**, mit deinem KitaPlus-Zugang anmelden (E-Mail und Passwort, bei Bedarf Zwei-Faktor-Code).
3. Unter **Konfigurieren** die **Bestellfrist deiner Kita** eintragen, damit „Frist verpasst“ und Erinnerungen stimmen. [Wie das geht](#bestellfristen).
4. Ein [Blueprint](#blueprints) importieren und das [Dashboard](#dashboard-vorlagen) erzeugen lassen (Aktion „KitaPlus: Dashboard erzeugen“).

> **Empfehlung: ein eigener Zugang für Home Assistant.** KitaPlus erlaubt pro Konto nur **eine aktive Sitzung**. Meldest du dich in der KitaPlus-App an, wirft das die Integration raus, und umgekehrt. Bitte die **Kita-Leitung um einen zusätzlichen Eltern-Zugang** nur für Home Assistant (er muss dieselben Kinder sehen). Dann stören sich App und Integration nie. Mehr dazu in den [häufigen Fragen](#häufige-fragen-faq).

## Installation

### Marktplatz (empfohlen)
1. Im **Marktplatz** (ab Home Assistant 2026.11 fest eingebaut, früher HACS) nach **KitaPlus** suchen und herunterladen.
2. Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → KitaPlus**.

Findest du KitaPlus in der Suche noch nicht (neue Einträge erscheinen mit Verzögerung), füge es als **benutzerdefiniertes Repository** hinzu: Marktplatz (bzw. HACS) → ⋮ → **Benutzerdefinierte Repositories** → `https://github.com/dbl-mm/ha-kitaplus`, Kategorie **Integration**.

### Manuell
Den Ordner `custom_components/kitaplus` nach `<config>/custom_components/kitaplus` kopieren und neu starten.

## Updates

Über den Marktplatz (bzw. HACS) bekommst du Updates wie bei jeder anderen Integration: Er legt eine **Update-Entität** an, Home Assistant zeigt unter **Einstellungen → System → Updates** ein Update an, und du installierst es mit einem Klick. Danach ist ein **Neustart von Home Assistant** nötig. Die gespeicherte Anmeldung bleibt erhalten, es gibt **keine neue Anmeldung** bei KitaPlus.

> **Wichtig: nach jedem Update neu starten.** Erst nach dem Neustart läuft der neue Code, und neue Entitäten (zum Beispiel
> **Nächste Termine**) erscheinen erst dann. Solange nicht neu gestartet wurde, zeigt Home Assistant weiter die alte Version.
> Siehst du das Update nicht: im Marktplatz (bzw. HACS) bei KitaPlus **⋮ → Daten neu laden** bzw. **Neu herunterladen** wählen, die Version
> auswählen und danach Home Assistant neu starten. Welche Version läuft, steht unter *Einstellungen → Geräte & Dienste → KitaPlus*.
>
> **Warum, und was dabei erhalten bleibt:** Home Assistant lädt den Code einer Integration nur beim Start. „Integration neu laden“ reicht deshalb nicht, es nutzt den alten Code. Es genügt der Neustart von Home Assistant selbst (*Einstellungen → System → Ein/Aus-Symbol → Home Assistant neu starten*), das Gerät muss nicht neu starten. Anmeldung und ein gelesener Speiseplan bleiben erhalten. Dashboards, Blueprints und Anleitungen ändern sich ohne Neustart.

Was jede Version ändert, steht im [Changelog](CHANGELOG.md) und in den [GitHub-Releases](https://github.com/dbl-mm/ha-kitaplus/releases). Versionen folgen [SemVer](https://semver.org/lang/de/).

## Einrichtung und Anmeldung

Felder der Einrichtung:

- **E-Mail-Adresse** — Die E-Mail deines KitaPlus-Eltern-Zugangs. Sie wird genau so gesendet, wie du sie eingibst.
- **Passwort** — Dein KitaPlus-Passwort. Es wird nur für die Anmeldung verwendet und **nie gespeichert**.
- **Code** — Nur wenn dein Konto Zwei-Faktor nutzt: der Code aus der Authenticator-App oder der E-Mail.

**Passkeys funktionieren nicht.** Wer sich bisher nur per Passkey anmeldet, setzt in der KitaPlus-App zusätzlich ein Passwort.

**Zum Schutz deines Kontos gilt:**
- Jeder Klick auf „Absenden“ ist **genau ein** Anmeldeversuch. Es gibt keine automatischen Wiederholungen.
- Nach **2 Fehlversuchen** bricht die Einrichtung ab und **pausiert 15 Minuten**, auch wenn du den Dialog neu öffnest. Grund: KitaPlus kann Konten nach zu vielen Fehlversuchen sperren. Eine Sperre kann **nur die Kita-Leitung** aufheben.
- Die Meldung von KitaPlus wird dir unverändert angezeigt, dazu der Zählerstand („Fehlversuch 1 von 2“).
- Serverfehler oder Wartungsarbeiten bei KitaPlus werden erkannt und **nicht** als Passwortfehler gezählt.
- Läuft die Sitzung später ab oder wird sie abgelehnt, **stoppt die Integration die Abfragen** und zeigt unter **Einstellungen → Reparaturen** genau an, was passiert ist. Sie meldet sich nicht von selbst neu an.

### Optionen
**Einstellungen → Geräte & Dienste → KitaPlus → Konfigurieren:**

- **Abfrageintervall** (Standard: 30 Minuten) — Wie oft Home Assistant bei KitaPlus nachfragt (15 bis 240 Minuten). Weniger als 15 ist nicht erlaubt, um die Server zu schonen.
- **Wochenende als geschlossen zählen** (Standard: aus) — „Heute geschlossen“ und „Morgen geschlossen“ melden normalerweise nur Schließtage und Feiertage aus KitaPlus, am Wochenende also „Geöffnet“. Mit dieser Option melden sie samstags und sonntags „Geschlossen“ (Grund: „Wochenende“). Achtung: Automationen wie der Blueprint „Schließtag“ melden dann auch jedes Wochenende.

- **Speiseplan aus dem PDF lesen** (Standard: aus, experimentell) — Liest die Gerichte aus einem PDF am Schwarzen Brett, dessen Beitrag den **Suchbegriff** (Standard „Mittagessen“) in Titel, Text oder Anhangsname hat. Erwartet einen Plan mit Datum („23.-27. November“), dann „Mo.“, „Di.“ … mit dem Gericht. Wird der Aufbau nicht erkannt, bleibt der Sensor leer. Allergene stehen nur im Attribut `allergens` und nur, wenn der Plan eine Zeile pro Tag hat: **immer mit dem Original vergleichen**.
- **Projektgruppen anzeigen** — Welche Projektgruppen deines Kindes im Attribut des Sensors **Gruppe** erscheinen.
- **Ansprechpartner der Kita anzeigen** (Standard: aus) — Zeigt Name, Funktion, Telefon und E-Mail der Ansprechpartner deiner Kita als Sensor **Ansprechpartner** und als Karte im Dashboard (mit Links zum Anrufen und Schreiben). Standardmäßig aus, weil es persönliche Daten der Mitarbeitenden sind: Ohne die Option werden sie gar nicht erst eingelesen. Mit Option landen sie nicht in der Datenbank (nicht aufgezeichnet) und nicht in der Diagnose-Datei. Schaltest du die Option wieder aus, wird der Sensor entfernt. Das Dashboard bekommst du danach mit der Aktion „KitaPlus: Dashboard erzeugen“ neu.

### Neu konfigurieren
**⋮ → Neu konfigurieren** erlaubt, sich erneut anzumelden oder die E-Mail-Adresse zu ändern. Es wird nur **dasselbe KitaPlus-Konto** akzeptiert; ein anderes Konto wird abgelehnt und nichts verändert. Es gelten dieselben Schutzregeln wie bei der Einrichtung.

## Datenaktualisierung

Die Integration fragt KitaPlus im eingestellten Intervall ab (Standard alle 30 Minuten). Ein Durchlauf besteht aus wenigen Lese-Abfragen: Termine für diesen und den nächsten Monat, der Speiseplan der nächsten 14 Tage je Kind, Schwarzes Brett, Postfach und Konten. Die Kinderliste wird nur einmal pro Tag neu geladen. Vor dem ersten Abruf nach einem Neustart wird das Zugriffstoken mit dem gespeicherten Refresh-Token erneuert. Dabei ist **kein Passwort** nötig.

Für einen Abruf außerhalb des Intervalls führe **Entwicklerwerkzeuge → Aktionen → Entität aktualisieren** (`homeassistant.update_entity`) aus und wähle **einen beliebigen** KitaPlus-Sensor des gewünschten Kontos, zum Beispiel **Postfach**. In den Aktionen findest du sie nicht unter „KitaPlus“, weil sie zu Home Assistant selbst gehört. Es wird immer das ganze Konto abgefragt: Schwarzes Brett, Postfach, Termine, Essen und Kontostand. Die Stammdaten der Kinder und die Bestellfrist werden nur einmal am Tag neu gelesen; willst du auch die sofort, lade die Integration neu. Die Aktion lässt sich auch in Automationen verwenden.

„Heute“- und „Morgen“-Werte werden um Mitternacht neu berechnet, ohne dass eine neue Abfrage nötig ist.

## Bestellfristen

Jede Kita legt selbst fest, **bis wann** Essen bestellt oder abbestellt werden kann. Bei manchen gilt „1 Tag vor Essenausgabe um 11:00 Uhr“, bei anderen „bis 9:00 Uhr am selben Tag“. KitaPlus verrät die Uhrzeit nur im Hilfetext der App, nicht als Zahl. Die Integration arbeitet deshalb mit **zwei Angaben**:

1. **Was KitaPlus meldet:** Pro Mahlzeit sagt der Server, ob sie **noch bestellbar** ist.
2. **Die Frist deiner Kita:** Die Integration liest sie selbst aus KitaPlus, einmal am Tag. Dann wird alles auf die Minute genau. Du kannst sie auch selbst eintragen, das hat Vorrang.

Die vier Zustände des Bestellstatus:

- **Bestellt** — Es ist etwas bestellt.
- **Offen** — Es gibt Essen, nichts ist bestellt, und es kann **noch** bestellt werden.
- **Frist verpasst** — Es gibt Essen, nichts ist bestellt, und die Frist ist **vorbei**. Daran lässt sich nichts mehr ändern.
- **Kein Essen** — An diesem Tag wird kein Essen angeboten.

### Die Frist deiner Kita
Normalerweise musst du nichts tun: Die Integration liest den Satz aus der KitaPlus-App („… 1 Tage vor Essenausgabe um 11:00 Uhr“) selbst. Ob das geklappt hat, zeigt der Sensor **Nächste Bestellfrist** im Attribut `rule_source` (`kitaplus`). Versteht sie den Satz nicht, steht dort `null`, und du trägst die Frist selbst ein. Sie steht in der KitaPlus-App unter *Verpflegung → Hilfe → Bestellfristen*, zum Beispiel:

> Bestellfrist (Einzelbestellungen): **1 Tage vor Essenausgabe um 11:00 Uhr**. Einzelbestellungen für den heutigen Tag (Donnerstag) müssen bis spätestens Mittwoch, 28.10.2026 um 11:00 Uhr vorgenommen worden sein.

Zum Überschreiben oder Eintragen: *Einstellungen → Geräte & Dienste → KitaPlus → Konfigurieren*.

- **Bestellfrist: Tage vor dem Essen** (Beispiel: `1`) — `0` heißt am Tag selbst. Leer lassen, wenn du sie nicht kennst.
- **Bestellfrist: Uhrzeit** (Beispiel: `11:00`) — Zeitpunkt, zu dem die Bestellung schließt.
- **Frist von Wochenende und Feiertag auf den Werktag davor verschieben** (Beispiel: an) — Einschalten, wenn die Kita eine Frist, die auf Samstag, Sonntag oder einen Feiertag fällt, auf den vorhergehenden Werktag verschiebt (Montag schließt dann am Freitag). Steht das im Hilfetext von KitaPlus („… auf den vorhergehenden Werktag verschoben …“), ist es bei dir schon eingestellt.
- **Erinnerung vor der Frist (Minuten)** (Beispiel: `120`) — Wie lange vor der Frist erinnert wird. `0` schaltet die Erinnerung aus.

Mit der Frist passiert Folgendes:
- Der **Bestellstatus** springt **genau zur Frist** auf „Frist verpasst“, auch wenn der letzte Abruf älter ist.
- Der Sensor **Nächste Bestellfrist** zeigt, wann die nächste Bestellung schließt.
- Die Integration löst **vor der Frist** das Ereignis `kitaplus_order_deadline` aus, aber nur, wenn der Tag noch nicht bestellt ist. Sie holt dafür **vorher frische Daten**. Der Blueprint „Erinnerung kurz vor der Bestellfrist“ macht daraus eine Mitteilung.
- Feiertage kennt die Integration aus den Terminen von KitaPlus (Schließtage der Kita zählen nicht). Verschiebt deine Kita die Frist vom Wochenende oder Feiertag auf den Werktag davor, rechnet die Integration das genauso.

**Ohne bekannte Frist** (nichts eingetragen und der Satz bei KitaPlus nicht lesbar) gilt nur die Angabe von KitaPlus. Sie ist so aktuell wie der letzte Abruf (Standard alle 30 Minuten). Der Blueprint „Erinnerung zu festen Uhrzeiten“ holt deshalb vor jeder Erinnerung frische Daten, und du stellst seine Uhrzeit **deutlich vor** deiner Frist ein.

Nach verpasster Frist fordern Blueprint und Dashboard **nicht** zum Bestellen auf. Die Integration **bestellt oder storniert nie selbst**. Auch künftige Bestell-Funktionen dürfen nur handeln, solange KitaPlus die Mahlzeit als bestellbar meldet, und müssen Erfolg oder Fehler eindeutig zurückmelden.

**Ereignis `kitaplus_order_deadline`:** `child`, `child_id`, `day`, `days_ahead`, `weekday` (0 = Montag), `deadline`, `minutes_left` und `fresh` (`false`, wenn KitaPlus gerade nicht erreichbar war und der letzte Stand verwendet wurde).

## Anwendungsfälle

- **Nicht vergessen, Essen zu bestellen:** Abends erinnern, wenn **Morgen nicht bestellt** an ist.
- **Schließtage:** Morgens nicht wecken oder das Betreuungs-Backup einplanen, wenn **Heute geschlossen** oder **Morgen geschlossen** an ist.
- **Neues vom Schwarzen Brett oder aus dem Postfach:** per Ereignis eine Mitteilung aufs Handy schicken.
- **Guthaben im Blick:** Hinweis, wenn der **Kontostand** unter einen Wert fällt.
- **Familienkalender:** **Termine**, **Schließtage** und **Bestelltes Essen** erscheinen als Kalender und lassen sich im Dashboard anzeigen.

## Beispiele

Erinnerung, wenn morgen nichts bestellt ist:
```yaml
automation:
  - alias: "Kita: Essen bestellen"
    triggers:
      - trigger: time
        at: "18:00:00"
    conditions:
      - condition: state
        entity_id: sensor.kind_bestellstatus_morgen
        state: "open"
    actions:
      - action: notify.notify
        data:
          message: "Für morgen ist kein Essen bestellt."
```

Mitteilung bei neuem Beitrag am Schwarzen Brett:
```yaml
automation:
  - alias: "Kita: neuer Beitrag"
    triggers:
      - trigger: event
        event_type: kitaplus_new_board_post
    actions:
      - action: notify.notify
        data:
          message: "Kita: {{ trigger.event.data.title }}"
```

Die Entity-IDs hängen vom Namen deines Kindes ab. Prüfe sie unter Einstellungen → Entitäten.

## Blueprints

Fertige Automationen: Du wählst nur aus, **was** du wissen willst und **wie** du benachrichtigt werden möchtest (Mitteilung aufs
Handy, Sprachausgabe …). Ein Klick auf den Knopf öffnet **deine** Home-Assistant-Instanz und importiert den Blueprint; vorher
wird nichts angelegt. Die Entities suchst du aus einer Liste aus. In Home Assistant heißen sie **„KitaPlus: …“**, genau wie unten.

**Welchen brauche ich?** Für die meisten Familien genügt **„Erinnerung kurz vor der Bestellfrist“**. Alles andere ist optional.

### Essen bestellen

- **Erinnerung kurz vor der Bestellfrist** *(empfohlen)* — Eine Nachricht kurz bevor die Bestellung schließt, aber nur, wenn noch nichts bestellt ist. Du stellst ein, wie viel früher (zum Beispiel 2 Stunden). Dafür trägst du einmal die Frist deiner Kita ein (siehe [Bestellfristen](#bestellfristen)).
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Fbestellfrist_erinnerung.yaml)**

- **Erinnerung zu festen Uhrzeiten** — Dasselbe mit festen Uhrzeiten, zum Beispiel jeden Abend um 18:00 für morgen. Nur nötig, wenn du keine Frist eintragen möchtest.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Fessen_erinnerung.yaml)**

### Mitteilungen

- **Neue Mitteilung** — Eine Nachricht bei jedem neuen Beitrag am Schwarzen Brett oder jeder neuen Nachricht im Postfach, auf Wunsch nur bei bestimmten Stichwörtern.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Fneue_mitteilung.yaml)**

- **Offene Rückmeldungen** — Erinnert an Nachrichten, die du bestätigen oder beantworten musst, mit Titel und Frist.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Frueckmeldung_erinnerung.yaml)**

### Kita und Konto

- **Schließtag** — Am Vorabend ein Hinweis, dass die Kita morgen geschlossen ist (mit Grund). Am Morgen kann zusätzlich etwas passieren, zum Beispiel der Wecker ausgehen.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Fschliesstag.yaml)**

- **Niedriges Guthaben** — Eine Warnung, wenn das Verpflegungs-Guthaben unter einen Betrag fällt.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Fguthaben_niedrig.yaml)**

- **Tagesbriefing** — Eine einzige Nachricht am Morgen mit dem Wichtigsten: Schließtage, Essen, offene Rückmeldungen, Guthaben.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Ftagesbriefing.yaml)**

- **Anmeldung läuft ab** — Ein Hinweis einige Tage, bevor du dich bei KitaPlus neu anmelden musst.
  **[In Home Assistant importieren](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdbl-mm%2Fha-kitaplus%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkitaplus%2Fsitzung_laeuft_ab.yaml)**

Mehr dazu, die verfügbaren Variablen und ein Beispiel: [docs/blueprints.md](docs/blueprints.md). Funktioniert der Knopf bei dir nicht
(zum Beispiel ohne [My Home Assistant](https://my.home-assistant.io/)): *Einstellungen → Automatisierungen & Szenen → Blueprints →
Blueprint importieren* und die Adresse der Datei aus [`blueprints/automation/kitaplus/`](blueprints/automation/kitaplus) einfügen.

## Dashboard-Vorlagen

Ein bewusst ruhiges Dashboard im neuen Sections-Layout, nur mit eingebauten Karten, auf Deutsch und Englisch.

**Am einfachsten: Lass dir das Dashboard erzeugen.** Die Integration kennt deine Kinder und die echten Entity-IDs und baut das Dashboard fertig, ohne dass du etwas ersetzen musst:
1. *Entwicklerwerkzeuge → Aktionen → „KitaPlus: Dashboard erzeugen“* (`kitaplus.dashboard_yaml`) und **Aktion ausführen**.
2. Die **ganze Antwort** kopieren (alles, was rechts erscheint). Sie ist das Dashboard selbst, du musst nichts herauslösen.
3. *Einstellungen → Dashboards → Dashboard hinzufügen → öffnen → ⋮ → Bearbeiten → ⋮ → Raw-Konfigurationseditor*, alles löschen, einfügen, speichern.

Die Aktion gibt es nur lesend, sie legt nichts an und sendet nichts an KitaPlus. Die Sprache der Texte ist die von Home Assistant, im Feld *Sprache* kannst du Deutsch oder Englisch wählen. Kommt später ein Kind dazu, führst du sie einfach noch einmal aus. Nach der Einrichtung zeigt Home Assistant dir einmal einen Hinweis darauf.

Ohne die Aktion gibt es die Vorlagen zum Selbst-Anpassen:
**Heute** (eine Statuskarte, die das Wichtigste sagt; Kita; Essen pro Kind; Brett, Postfach, Termine, Guthaben), **Wand** (Tablet, drei Spalten) und
**Kalender**. Dazu einzelne Karten zum Einfügen in dein eigenes Dashboard. Einbau in zwei Minuten:
[dashboards/README.md](dashboards/README.md). Die Gestaltungsregeln stehen in [docs/dashboards.md](docs/dashboards.md). Wenn du es
von einem Designer gestalten lassen möchtest: [Briefing für Designer](docs/designer-briefing.md).

**iPhone und iPad:** Für den Home-Bildschirm gibt es außerdem ein [Widget für die App Scriptable](dashboards/scriptable/README.md).

## Anhänge (zum Beispiel der Menüplan)

Ist an einem Beitrag am Schwarzen Brett oder an einer Nachricht eine Datei angehängt (oft der Menüplan als PDF), zeigt das Dashboard beim neuesten Beitrag „Anhang: …“ als Link. Er öffnet die Datei in einem neuen Tab, die Integration holt sie dafür mit deiner Anmeldung bei KitaPlus. Die Links sind von Home Assistant **signiert und laufen ab**, sie sind keine dauerhaften öffentlichen Adressen. Angezeigt werden PDF und Bilder, andere Dateitypen werden nur zum Download angeboten. Die Namen stehen auch im Attribut `attachments` der Sensoren **Schwarzes Brett** und **Postfach**.

Mit **Anhänge immer herunterladen** unter **Konfigurieren** liefert KitaPlus auch Bilder und PDFs als Download aus. Damit kannst du sie z. B. auf Android in der Galerie oder einer PDF-App öffnen und zoomen.

## Häufige Fragen (FAQ)

### Anmeldung

**Warum werde ich in Home Assistant immer wieder abgemeldet („Anmeldung abgelaufen oder abgelehnt“)?**
KitaPlus erlaubt pro Konto nur **eine aktive Sitzung**. Jede neue Anmeldung beendet die vorherige, egal von welchem Gerät. Meldest du dich also in der KitaPlus-App an, ist die Sitzung der Integration ungültig. Das ist eine Regel von KitaPlus und lässt sich in der Integration nicht umgehen.

**Und umgekehrt: Warum fliegt die App raus, wenn ich mich in Home Assistant anmelde?**
Aus demselben Grund. Die Anmeldung in Home Assistant beendet die Sitzung der App.

**Was ist die beste Lösung?**
Ein **zweiter Eltern-Zugang nur für Home Assistant**. Bitte die Kita-Leitung darum. Er muss dieselben Kinder sehen (zum Beispiel der Zugang des Partners oder der Partnerin). Melde die Integration mit diesem Zugang an, und nutze die App weiter mit deinem eigenen. Dann stören sich beide nie.

**Muss ich mich nach jedem Rauswurf neu anmelden?**
Ja, über **Einstellungen → Geräte & Dienste → KitaPlus → „Erneut anmelden“**. Die Integration meldet sich nie von selbst neu an, damit dein Konto nicht gesperrt wird. Jeder Klick ist genau **ein** Anmeldeversuch.

**Kann ich mit mehreren Passkeys arbeiten (einer für die App, einer für Home Assistant)?**
Das hilft vermutlich nicht, weil sich die Regel auf das Konto bezieht, nicht auf die Anmeldeart. Passkeys werden von der Integration außerdem nicht unterstützt. Der zweite Zugang ist der sichere Weg.

**Ich werde abgemeldet, obwohl ich die App nicht benutzt habe.**
Dann schau unter **Einstellungen → Reparaturen** nach der Meldung von KitaPlus, und öffne ein [Issue](https://github.com/dbl-mm/ha-kitaplus/issues) mit dem Text und dem Protokoll (Filter `kitaplus`). Ohne Passwörter und Namen.

### Daten, Dashboard und Widget

**Wie frage ich sofort neue Daten ab?**
Führe unter **Entwicklerwerkzeuge → Aktionen** die Aktion **Entität aktualisieren** (`homeassistant.update_entity`) aus und wähle eine KitaPlus-Entität, zum Beispiel **Postfach**. Die Aktion gehört zu Home Assistant selbst, deshalb findest du sie nicht, wenn du nach „KitaPlus“ suchst. Sie funktioniert auch in Automationen.

**Wird dabei nur die gewählte Entität aktualisiert?**
Nein, immer das ganze Konto: Schwarzes Brett, Postfach, Termine, Essen und Kontostand. Gruppe, Öffnungszeiten, Ansprechpartner und Bestellfrist werden nur einmal am Tag neu gelesen. Brauchst du sie sofort, lade die Integration neu.

**Wie oft fragt Home Assistant von selbst bei KitaPlus nach?**
Alle 30 Minuten. Unter **Einstellungen → Geräte & Dienste → KitaPlus → Konfigurieren** kannst du 15 bis 240 Minuten einstellen.

**Kann ich Essen bestellen oder mein Kind krankmelden?**
Nein. Die Integration liest nur und ändert bei KitaPlus nichts. Dafür nutzt du weiter die KitaPlus-App.

**Wie bekomme ich eine Benachrichtigung, zum Beispiel bei neuen Beiträgen oder vor der Bestellfrist?**
Mit den fertigen [Blueprints](docs/blueprints.md): neue Mitteilung, Rückmeldung, Bestellfrist, Essen, Schließtag, Tagesbriefing, niedriges Guthaben und ablaufende Sitzung.

**Die Sensoren „Speiseplan heute“ und „Speiseplan morgen“ fehlen oder sind leer.**
Sie gibt es nur, wenn du unter **Konfigurieren** die experimentelle Option zum Menüplan-PDF einschaltest. Das PDF muss am Schwarzen Brett hängen und das eingestellte Suchwort im Titel, Text oder Anhangsnamen stehen (Standard: „Mittagessen“). Erkennt die Integration den Aufbau nicht, zeigt sie nichts an. Den Grund nennt die Diagnose-Datei im Abschnitt `menu`.

**Wie bekomme ich ein fertiges Dashboard, und wie aktualisiere ich es?**
Führe die Aktion **KitaPlus: Dashboard erzeugen** aus und füge die Antwort im Raw-Konfigurationseditor eines neuen Dashboards ein. Ein eingefügtes Dashboard ändert sich bei einem Update nicht von selbst. Willst du neue Karten, erzeuge es erneut; eigene Anpassungen darin gehen dabei verloren. Siehe [Dashboard-Vorlagen](dashboards/README.md).

**Auf Android kann ich in Anhängen nicht zoomen.**
Schalte unter **Konfigurieren** die Option **Anhänge immer herunterladen** ein (ab 0.7.0). Öffne die Datei dann aus den Downloads in deiner Galerie oder PDF-App.

**Gibt es ein Widget für den Home-Bildschirm?**
Für iPhone und iPad ja, mit der App Scriptable: [Anleitung](dashboards/scriptable/README.md).

## Fehlerbehebung

Was du siehst und was es bedeutet:

- **Reparatur „Anmeldung abgelehnt“** — KitaPlus hat die gespeicherte Sitzung abgelehnt. Häufigste Ursache: Du hast dich in der KitaPlus-App angemeldet, denn pro Konto gilt nur eine Sitzung (siehe [Bekannte Einschränkungen](#bekannte-einschränkungen)). Prüfe dein Passwort in der KitaPlus-App und melde dich über **⋮ → Neu konfigurieren** einmal neu an. Nicht mehrfach probieren.
- **Reparatur „Zugang gesperrt“** — KitaPlus hat das Konto gesperrt. Nur die **Kita-Leitung** kann entsperren. Home Assistant fragt nichts mehr ab.
- **„Pausiert für 15 Minuten“** — Zu viele Fehlversuche. Das schützt dein Konto. Prüfe die Zugangsdaten in der KitaPlus-App und versuche es danach.
- **Meldung über Wartungsarbeiten** — Kein Passwortproblem. Home Assistant versucht es später automatisch erneut.
- **„Unerwartetes Antwortformat“** — KitaPlus hat sich vermutlich geändert. Teile die Diagnose-Datei in einem [Issue](https://github.com/dbl-mm/ha-kitaplus/issues).
- **Entities „nicht verfügbar“** — Der letzte Abruf ist fehlgeschlagen (Internet, Wartung). Schau ins Protokoll; beim nächsten erfolgreichen Abruf sind sie wieder da.
- **Neues Kind fehlt** — Die Kinderliste wird täglich aktualisiert. Zum sofortigen Aktualisieren die Integration neu laden.
- **Anmeldung mit Passkey nicht möglich** — Setze in der KitaPlus-App ein Passwort.

**Diagnose-Datei teilen:** Einstellungen → Geräte & Dienste → KitaPlus → ⋮ → **Diagnose herunterladen**. Namen, Texte, IDs, Token und Bankdaten sind geschwärzt. Prüfe die Datei trotzdem, bevor du sie hochlädst.

## Entfernen

1. **Einstellungen → Geräte & Dienste → KitaPlus → ⋮ → Löschen.** Damit werden alle Geräte und Entities entfernt.
2. Im Marktplatz (bzw. HACS): KitaPlus → ⋮ → **Entfernen**, danach Home Assistant neu starten (oder bei manueller Installation den Ordner `custom_components/kitaplus` löschen).
3. Die gespeicherte Anmeldung wird mit dem Eintrag gelöscht. Falls die KitaPlus-App eine Geräteliste zu deinem Konto anzeigt, kannst du dort den Eintrag „Home Assistant“ entfernen (nicht geprüft).

## Datenschutz und Sicherheit

- Gespeichert werden in Home Assistant nur deine **E-Mail-Adresse**, die **Konto-Nummer** und das **Refresh-Token**. Das **Passwort wird nie gespeichert**.
- Es werden keine Daten an Dritte gesendet. Die Integration spricht ausschließlich mit `eappbroker.kitaplus.de` über HTTPS.
- Daten, die nicht gebraucht werden (Kontakte, Adressen, Geburtsdaten, Dokumente), werden sofort nach dem Abruf verworfen und weder gespeichert noch angezeigt.
- Die **Diagnostics-Datei** schwärzt Namen, Texte, IDs, Token und Bankdaten.
- Schwachstellen bitte privat melden, siehe [SECURITY.md](SECURITY.md).

## Bekannte Einschränkungen
- Nur lesend. Geplant: Krankmeldung sowie Essen bestellen und abbestellen, jeweils mit eindeutiger Rückmeldung über Erfolg oder Fehler.
- „Postfach“ zählt alle Nachrichten, nicht nur ungelesene.
- Gastkinder und mehrere Einrichtungen sind nicht getestet.
- Die Schnittstelle ist nicht dokumentiert und kann sich ohne Vorwarnung ändern.
- Neue Kinder erscheinen spätestens nach 24 Stunden von selbst.
- **Pro KitaPlus-Konto gibt es nur eine aktive Sitzung.** Meldest du dich in der KitaPlus-App an, wirft das die Integration raus (Reparatur „Anmeldung abgelehnt“), und eine Anmeldung in Home Assistant wirft die App raus. Abhilfe: ein **zweites Konto** nur für Home Assistant. Die Kita-Leitung kann einen weiteren Elternzugang anlegen, er muss dieselben Kinder sehen.

Was als Nächstes denkbar ist, steht in der [Roadmap](https://github.com/dbl-mm/ha-kitaplus/blob/main/ROADMAP.md).

## Qualitätsstufe

Die Integration erfüllt nach eigener Prüfung alle Regeln der [Home Assistant Quality Scale](https://www.home-assistant.io/docs/quality_scale/) bis **Platinum**. Das ist eine **Selbsteinstufung**: Home Assistant vergibt die Stufen nur für Integrationen im Core, diese hier wird nur über den Marktplatz (früher HACS) verteilt. Jede Regel steht mit Status und Begründung in [`quality_scale.yaml`](custom_components/kitaplus/quality_scale.yaml). Die CI prüft `mypy --strict`, 95 % Abdeckung je Modul (aktuell 100 %), hassfest und die HACS-Validierung (Prüfung der Marktplatz-Metadaten) bei jeder Änderung.

## Entwicklung

```bash
uv venv --python 3.13
uv pip install pytest-homeassistant-custom-component aioresponses pytest-cov mypy ruff
.venv/bin/python -m pytest
.venv/bin/mypy --strict custom_components/kitaplus
```

Die Tests laufen ausschließlich mit **anonymisierten** Beispieldaten (`tests/fixtures`) und machen **keine Netzwerkzugriffe**. Rohdaten gehören nie ins Repository; `docs/_raw/` ist per `.gitignore` ausgeschlossen. `scripts/anonymize_fixtures.py` erzeugt die Fixtures, `scripts/privacy_scan.py` prüft vor jedem Commit, dass keine echten Daten enthalten sind. API-Notizen stehen in [docs/api.md](docs/api.md).

### Neue Version veröffentlichen
```bash
python3 scripts/bump_version.py 0.2.0        # setzt die Version in manifest.json, in den Blueprints und Dashboards
# CHANGELOG.md ergänzen, committen und pushen, dann:
git tag v0.2.0 && git push origin v0.2.0     # startet .github/workflows/release.yml
```
Der Workflow prüft, dass Tag und `manifest.json` übereinstimmen, lässt die Tests laufen, baut `kitaplus.zip` und erstellt das GitHub-Release. Erst damit erscheint das Update im Marktplatz (bzw. HACS).

### Versionen in Blueprints und Dashboards
Jeder Blueprint endet in seiner Beschreibung mit „Version X · benötigt KitaPlus ab Y · Home Assistant ab Z“, und jede Dashboard-Datei beginnt mit einem Kommentar „Version X · benötigt KitaPlus ab Y“. X ist die Version des Releases, aus dem die Datei stammt. Y ist die älteste Version der Integration, mit der die Datei funktioniert. Prüfe nach einem Update der Integration, ob du auch die Blueprints und das Dashboard neu importieren solltest: Steht dort eine neuere Version als bei dir, hilft ein erneuter Import. `bump_version.py` schreibt die Angaben, und die Tests schlagen fehl, wenn eine veraltet ist.

## Lizenz
[MIT](LICENSE)

---

*English:* see the [English README](README.en.md). In short: unofficial, read-only Home Assistant integration for the kitaplus parent app. It uses the app's own endpoints, which can change at any time. Sign-in is one attempt per submit, pauses for 15 minutes after two failures, shows KitaPlus' own message, and never stores your password. Use at your own risk.
