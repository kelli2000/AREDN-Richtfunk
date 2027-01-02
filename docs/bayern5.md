# Feinere Höhendaten für Bayern

[Zurück zur Übersicht](../README.md)

Für Bayern gibt es ein kostenloses Oberflächenmodell mit Gebäuden und Bäumen (DOM20). Die Karte kann es im 5-m-Raster nutzen. Hausreihen und Waldränder sind damit deutlich besser zu erkennen als im 30-m-Raster.

Die Vermessungsverwaltung bietet die Daten nur mit 20 cm Auflösung an. Jede Datei wird deshalb ganz geladen, verkleinert und gleich wieder verworfen. **Der Download ist also viel größer als das, was auf der Platte bleibt:**

| Auswahl | Download | Platz auf der Platte |
|---|---|---|
| Eine Strecke von 20 km | etwa 2 GB | etwa 2 MB |
| Ein Landkreis | etwa 14 bis 90 GB | etwa 10 bis 70 MB |
| Ganz Bayern | 3,1 TB | etwa 2 bis 3 GB |

Ganz Bayern dauert selbst mit voll genutzten 100 Mbit/s rund drei Tage. Fang deshalb mit deinen Strecken oder Landkreisen an.

## Laden

Alle Linkstrecken, die du in der Karte gespeichert hast:

```sh
docker compose run --rm daten python bayern5.py strecken
```

Eine Strecke zwischen zwei Koordinaten:

```sh
docker compose run --rm daten python bayern5.py strecke 48.10,11.50 47.95,11.20
```

Die Namen und Größen aller Landkreise zeigen:

```sh
docker compose run --rm daten python bayern5.py liste
```

Einen davon laden:

```sh
docker compose run --rm daten python bayern5.py "Landkreis Miesbach"
```

Ganz Bayern im Hintergrund laden:

```sh
docker compose run -d --name bayern5 daten python bayern5.py alle
```

Den Fortschritt ansehen:

```sh
docker logs --tail 3 bayern5
```

Mit **Strg+C** oder `docker stop bayern5` hältst du das Laden an. Derselbe Befehl macht später weiter, vorher räumst du mit `docker rm bayern5` auf. Die Karte nutzt neue Daten sofort, du musst sie nicht neu starten.

## Gut zu wissen

- Das Ergebnis nennt unter „Höhenraster“, welcher Teil der Strecke im 5-m-Raster vorliegt.
- Beim Laden von Strecken sind 250 m Rand dabei. Verschiebst du einen Standort weiter, lade die Strecke noch einmal.
- Je 5-m-Feld zählt der höchste Punkt. Dächer und Baumkronen gehen so nicht verloren, an Steilhängen ist das Gelände dadurch etwas zu hoch.
- Dünne Masten und Bäume, die nach der Aufnahme gewachsen sind, fehlen trotzdem.
- Zum Löschen entfernst du den Ordner `daten/hoehen5`.

Datenquelle: Bayerische Vermessungsverwaltung – www.geodaten.bayern.de, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de), verändert.
