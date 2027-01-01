# Änderungen

## Version 2 (01.01.2027)

- Der Ordner `daten` ist im Paket enthalten. Docker auf der Synology legt ihn nicht selbst an und meldete deshalb „Bind mount failed“.
- Beim Bauen werden die Leserechte der Programmdateien gesetzt. Das soll den Fehler `Permission denied: '/app/server.py'` auf der Synology beheben.
- Nach dem Laden werden die Leserechte der Kartendaten gesetzt.

## Version 1 (01.01.2027)

- Erste Fassung: Offline-Karte von Deutschland, Geländeschnitt mit Sichtlinie und 1. Fresnelzone, Eingabe per Klick, Koordinaten oder Locator.
