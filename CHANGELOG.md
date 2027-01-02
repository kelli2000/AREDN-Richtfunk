# Änderungen

## Version 5 (02.01.2027)

- Feinere Höhendaten für Bayern: Oberflächenmodell mit Gebäuden und Bäumen im 5-m-Raster. Geladen werden sie mit `docker compose run --rm daten python bayern5.py`, für eigene Strecken, einzelne Landkreise oder ganz Bayern.
- Das Ergebnis nennt das Höhenraster der Strecke. Wo feine Daten fehlen, gilt weiter das 30-m-Raster.

## Version 4 (01.01.2027)

- Standorte und Funkstrecken aus der HamnetDB als eigene, abschaltbare Ebene. Geladen werden sie mit `docker compose run --rm daten python hamnetdb.py`.
- Die Standortfelder nehmen auch Rufzeichen aus der HamnetDB und Namen fester Punkte an.

## Version 3 (01.01.2027)

- Feste Punkte mit Name, Lage, Antennenhöhe und Notiz eintragen, ändern und löschen.
- Linkstrecken zwischen festen Punkten speichern, mit Status „geplant“ oder „in Betrieb“.
- Punkte und Strecken liegen auf dem Server und sind für alle sichtbar, die die Karte öffnen.
- Neue Einstellung `PASSWORT`: Ändern nur mit Passwort, Ansehen bleibt frei.

## Version 2 (01.01.2027)

- Der Ordner `daten` ist im Paket enthalten. Docker auf der Synology legt ihn nicht selbst an und meldete deshalb „Bind mount failed“.
- Beim Bauen werden die Leserechte der Programmdateien gesetzt. Das behebt den Fehler `Permission denied: '/app/server.py'` auf der Synology.
- Nach dem Laden werden die Leserechte der Kartendaten gesetzt.

## Version 1 (01.01.2027)

- Erste Fassung: Offline-Karte von Deutschland, Geländeschnitt mit Sichtlinie und 1. Fresnelzone, Eingabe per Klick, Koordinaten oder Locator.
