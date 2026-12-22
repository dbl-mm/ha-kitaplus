# KitaPlus-Widget für iPhone und iPad (Scriptable)

[`kitaplus_widget.js`](kitaplus_widget.js) zeigt KitaPlus als Widget auf dem Home-Bildschirm: oben groß der nächste
Termin (Schließtage korallrot), darunter weitere Termine, das Schwarze Brett, offene Rückmeldungen und das Essen.
Antippen öffnet eine Lesansicht mit allen Texten. Das Widget liest nur, es ändert nichts.

Voraussetzungen: die Integration ab **0.7.0**, die App [Scriptable](https://apps.apple.com/app/scriptable/id1405459188)
und eine Adresse, unter der dein iPhone Home Assistant erreicht (für unterwegs zum Beispiel Nabu Casa).

## Einrichten

1. In Home Assistant ein Token erstellen: unten links auf deinen Namen → **Sicherheit** → **Langlebige
   Zugriffstokens** → **Token erstellen**. Es wird nur einmal angezeigt.
2. Scriptable öffnen, **+** antippen, den Inhalt von `kitaplus_widget.js` einfügen und als **KitaPlus** speichern.
3. Das Skript einmal in der App starten, Adresse und Token eintragen.
4. Auf dem Home-Bildschirm ein **Scriptable**-Widget hinzufügen (klein, mittel oder groß), lange darauf drücken →
   **Widget bearbeiten** → bei **Script** „KitaPlus“ wählen.

Für „In Home Assistant öffnen“ kannst du oben im Skript `DASHBOARD_PATH` auf dein Dashboard setzen.

## Sicherheit

- Das Token gibt Zugriff auf **alles, was dein Benutzer in Home Assistant darf**, nicht nur auf KitaPlus. Am besten
  legst du dafür einen eigenen Benutzer ohne Administratorrechte an. Bei Verlust des Geräts löschst du das Token
  an derselben Stelle, an der du es erstellt hast.
- Adresse und Token liegen im Schlüsselbund des Geräts, nicht im Skript. Gib sie nicht in den Code ein.
- Verwende eine `https://`-Adresse. Mit `http://` wird das Token unverschlüsselt übertragen; das ist höchstens im
  eigenen WLAN vertretbar.
- Beiträge und Termine stehen sichtbar auf dem Home-Bildschirm, auch Beiträge nur für den Elternbeirat.

## Grenzen

- Das Widget erkennt die Sensoren an ihren Attributen. Bei **mehreren KitaPlus-Konten** zeigt es nur eines.
- iOS bestimmt, wann ein Widget neu lädt (ungefähr alle 30 Minuten). Unten im großen Widget steht der Stand.
- Es zeigt, was Home Assistant zuletzt abgerufen hat.
