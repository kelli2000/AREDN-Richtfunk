# Technik

[Zurück zur Übersicht](../README.md)

## Zwei Dienste

| Dienst | Aufgabe | Internet |
|---|---|---|
| `karte` | Webseite, Karte und Höhenprofil. Läuft dauerhaft, ohne root und mit schreibgeschütztem Dateisystem. | nein |
| `daten` | Lädt Karte und Höhendaten nach `daten/` und beendet sich. | ja |

`daten` holt die Karte von `build.protomaps.com` und die Höhendaten von `copernicus-dem-30m.s3.amazonaws.com`.

## Berechnung

Der Server verteilt Punkte im Abstand von höchstens 30 m auf dem Großkreis zwischen beiden Standorten und interpoliert die Höhen. Bei Strecken über 150 km wird der Abstand größer, weil es höchstens 5000 Abschnitte gibt. Liegen auf der Strecke Daten im 5-m-Raster, tastet er sie alle 5 m ab und behält bei Strecken über 25 km je Abschnitt den höchsten Wert. Den Rest rechnet der Browser.

Für einen Punkt im Abstand `d` von A, bei der Streckenlänge `D`, der Wellenlänge `λ` und dem Erdradius `R` gilt:

| Größe | Formel |
|---|---|
| Überhöhung durch die Erdkrümmung | `d · (D − d) / (2 · k · R)` |
| Radius der 1. Fresnelzone | `√(λ · d · (D − d) / D)` |
| Freiraumdämpfung in dB | `20 · log10(D in km) + 20 · log10(f in MHz) + 32,45` |

Als frei gilt die Strecke, wenn überall mindestens 60 % des Fresnelradius frei sind. Die ersten und letzten 30 m zählen nicht mit, weil sie zum Standort selbst gehören.

## Schnittstelle

`GET /api/status` zeigt, ob Daten vorhanden sind:

```json
{"karte": true, "hoehenkacheln": 2, "raster_5m": false}
```

`GET /api/profil?a=50.2320,8.4580&b=50.1109,8.6821` liefert das Höhenprofil, mit Koordinaten als Breite,Länge:

```json
{"entfernung_m": 20880.0, "hoehen_m": [880.0, 879.0], "anteil_5m": 0.0}
```

Die Zahlen sind Beispiele, die Liste ist gekürzt. Bei einem Fehler enthält die Antwort `{"fehler": "…"}`.

`GET /api/netz` liefert alle festen Punkte und Linkstrecken. Zum Ändern gibt es `POST /api/netz/punkte`, `PUT` und `DELETE /api/netz/punkte/<id>`, für Strecken ebenso mit `strecken`. Jede Änderung braucht die Kopfzeile `X-Passwort` mit dem Passwort in URL-Kodierung, ohne Passwort leer.

Gespeichert wird in `/netz/netz.json` im Volume `aredn-karte-netz`. Ein Docker-Volume statt eines Ordners umgeht die Dateirechte der Synology.

## HamnetDB

`app/hamnetdb.py` liest die Tabellen `site`, `subnet`, `host` und `edge` aus dem CSV-Export der HamnetDB und schreibt `daten/hamnetdb.json`. Übernommen werden nur Standorte innerhalb von `REGION`. Kommentare und Betreuer werden nicht übernommen, private Standorte ohne Hamnet nur, wenn dort eine Funkstrecke endet.

Eine Funkstrecke entsteht wie auf der Karte der HamnetDB: wenn in einem Backbone-Netz genau zwei Router vom Typ `Routing-Radio` oder `Routing-ISM` stehen, oder wenn die Strecke von Hand als Funk eingetragen ist. Tunnel und Kabel fehlen. `HAMNETDB_URL` in `.env` stellt eine andere Adresse ein, etwa einen Spiegel. `GET /api/hamnet` liefert die Daten.

## Strecke in der Adresse

Die Weboberfläche liest die Strecke aus dem Teil hinter `#`:

```
http://<Adresse>:8080/#a=50.23200,8.45800&b=50.11090,8.68210&ha=15&hb=20&mhz=5800&k=1.33
```

`ha` und `hb` sind die Antennenhöhen in Metern.
