# AREDN-Richtfunk

Eine Karte für das AREDN-Netz, mit der du Richtfunkstrecken planst: zwei Standorte anklicken und den Geländeschnitt dazwischen sehen, mit Sichtlinie, 1. Fresnelzone, Entfernung, Antennenrichtung und Neigung.

Die Karte läuft als Docker-Container und braucht im Betrieb **kein Internet**. Nur beim Einrichten werden die Karten- und Höhendaten einmal geladen.

![Karte mit der Strecke Großer Feldberg – Frankfurt und dem Geländeschnitt darunter](docs/bilder/bildschirmfoto.png)

> **Stand:** Version 5, siehe [Änderungen](CHANGELOG.md). Version 4 läuft auf einer Synology, samt Abruf aus der HamnetDB. Noch nicht bestätigt sind Version 5 auf einer Synology, der vollständige Download für Deutschland und der Raspberry Pi.

## Inhalt

- [Funktionen](#funktionen)
- [Voraussetzungen](#voraussetzungen)
- [Schnellstart](#schnellstart)
- [Einstellungen](#einstellungen)
- [Aktualisieren](#aktualisieren)
- [Grenzen](#grenzen)
- [Aufbau](#aufbau)
- [Quellen und Lizenzen](#quellen-und-lizenzen)

Ausführliche Anleitungen:

- [Bedienung und Bedeutung der Ergebnisse](docs/bedienung.md)
- [Einrichten auf einer Synology](docs/synology.md)
- [Feinere Höhendaten für Bayern](docs/bayern5.md)
- [Einrichten ohne Internet am Docker-Rechner](docs/offline.md)
- [Fehlersuche](docs/fehlersuche.md)
- [Technik: Berechnung und Schnittstelle](docs/technik.md)

## Funktionen

- **Standorte setzen:** per Klick auf die Karte, mit Koordinaten oder mit dem Locator (zum Beispiel `JO40FF`). Beide Punkte lassen sich verschieben.
- **Geländeschnitt:** Gelände mit Erdkrümmung, Sichtlinie und 1. Fresnelzone. Fährst du über den Schnitt, zeigt die Karte die passende Stelle.
- **Bewertung:** frei, eingeengt oder keine Sichtverbindung, dazu die engste Stelle und wie viel höher die Antennen stehen müssten.
- **Werte für den Aufbau:** Entfernung, Richtung und Neigung beider Antennen, Freiraumdämpfung und Locator.
- **Funkband:** 2,4 GHz, 3,4 GHz, 5,8 GHz oder eine eigene Frequenz. Der k-Faktor ist einstellbar.
- **Feste Punkte und Linkstrecken:** Standorte und Strecken eintragen, ändern und löschen. Sie bleiben gespeichert und erscheinen bei allen auf der Karte.
- **Feinere Höhendaten für Bayern:** auf Wunsch im 5-m-Raster mit Gebäuden und Bäumen.
- **HamnetDB:** Standorte und Funkstrecken der [HamnetDB](https://hamnetdb.net) auf der Karte zeigen und als A oder B übernehmen.
- **Strecke teilen:** Die Adresse im Browser enthält die ganze Strecke. Kopiere sie, um sie weiterzugeben oder zu speichern.

## Voraussetzungen

- Docker mit Compose auf einem 64-Bit-Rechner (PC oder NAS, Raspberry Pi mit 64-Bit-System)
- Freier Speicher für die Daten:

| Region | Karte | Höhendaten | Zusammen |
|---|---|---|---|
| Deutschland | 7,4 GB | 3,0 GB | 10,4 GB |
| Nur Bayern | 1,9 GB | 0,9 GB | 2,8 GB |

- Ein aktueller Browser mit WebGL 2

## Schnellstart

Lade dieses Repository mit **Code → Download ZIP** herunter, entpacke es auf dem Docker-Rechner und führe im entpackten Ordner die folgenden drei Befehle aus. Füge sie **einzeln** ein und warte, bis der vorige fertig ist. Sonst kann `docker compose run` die nächste Zeile verschlucken.

```sh
docker compose build                # 1. Container bauen
```

```sh
docker compose run --rm daten       # 2. Daten laden, für Deutschland etwa 10 GB
```

```sh
docker compose up -d karte          # 3. Karte starten
```

Die Karte läuft dann unter `http://<Adresse des Rechners>:8080`.

Brauchst du nur eine Region, lege vor dem zweiten Befehl die [Einstellungen](#einstellungen) fest. Bricht das Laden ab, starte den Befehl noch einmal. Fertige Höhendaten bleiben erhalten, die Kartendatei beginnt von vorn.

Standorte und Funkstrecken aus der HamnetDB holst oder erneuerst du mit diesem Befehl. Auch er braucht Internet:

```sh
docker compose run --rm daten python hamnetdb.py
```

Lade danach die Karte im Browser neu.

Jeder, der den Rechner im Netz erreicht, kann die Karte ansehen. Ohne `PASSWORT` kann er auch Punkte und Strecken ändern. Das Passwort wird unverschlüsselt übertragen, nimm also keines, das du woanders benutzt. Gib den Port deshalb nicht ins Internet frei.

## Einstellungen

Kopiere `.env.beispiel` nach `.env` und ändere die Werte:

| Name | Standard | Bedeutung |
|---|---|---|
| `PORT` | `8080` | Port der Webseite |
| `REGION` | `5.8,47.2,15.1,55.1` | Ausschnitt als West,Süd,Ost,Nord in Grad |
| `PASSWORT` | leer | Passwort zum Ändern von Punkten und Strecken. Leer heißt: jeder darf ändern |
| `KARTE_ZOOM` | `15` | Detailstufe. `14` halbiert die Karte für Deutschland auf etwa 3,5 GB |

Für Bayern lautet die Zeile `REGION=8.9,47.2,13.9,50.6`. Der Ausschnitt ist ein Rechteck und enthält deshalb auch Teile der Nachbarländer.

Änderst du `REGION` oder `KARTE_ZOOM` später, lade die Karte neu:

```sh
KARTE_NEU=1 docker compose run --rm daten
```

Derselbe Befehl holt auch eine aktuellere Karte. Vorhandene Höhendaten werden dabei nicht gelöscht, auch wenn sie außerhalb der neuen Region liegen.

## Aktualisieren

1. Lade das Repository neu herunter und entpacke es über den alten Ordner. Der Ordner `daten`, die Datei `.env` und die eingetragenen Punkte bleiben erhalten.
2. Führe die drei Befehle aus dem [Schnellstart](#schnellstart) noch einmal aus. Vorhandene Daten werden nicht neu geladen.

## Grenzen

Die Höhendaten haben ein Raster von 30 m, in Bayern [auf Wunsch 5 m](docs/bayern5.md), und enthalten Gebäude und Bewuchs nur grob. Einzelne Masten, Häuser und Bäume können fehlen. Das Werkzeug eignet sich für die Vorauswahl. **Prüfe jede Strecke vor Ort.**

Eine Strecke darf höchstens 200 km lang sein.

## Aufbau

```
AREDN-Richtfunk/
├─ compose.yml          Dienste „karte“ (Webseite) und „daten“ (einmaliges Laden)
├─ Dockerfile           Bauplan des Containers
├─ .env.beispiel        Vorlage für eigene Einstellungen
├─ app/
│  ├─ server.py         Webserver und Höhenprofil
│  ├─ netz.py           speichert feste Punkte und Linkstrecken
│  ├─ bayern5.py        lädt feinere Höhendaten für Bayern
│  ├─ raster5.py        liest das 5-m-Raster
│  ├─ hamnetdb.py       übernimmt Standorte und Strecken aus der HamnetDB
│  ├─ geotiff.py        liest die Höhendaten
│  ├─ daten.py          lädt Karte und Höhendaten
│  └─ web/              Weboberfläche samt Kartenbibliotheken und Schriften
├─ daten/               geladene Karten und Höhendaten, nicht im Repository
└─ docs/                Anleitungen
```

## Quellen und Lizenzen

- **Karte:** © OpenStreetMap-Mitwirkende (ODbL), aufbereitet von Protomaps.
- **Höhen:** Copernicus DEM GLO-30, © DLR e.V. 2010–2014 und © Airbus Defence and Space GmbH 2014–2018, bereitgestellt im Rahmen von COPERNICUS durch die Europäische Union und die ESA; alle Rechte vorbehalten.
- **Höhen in Bayern (5 m):** Datenquelle: Bayerische Vermessungsverwaltung – www.geodaten.bayern.de, DOM20, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de), auf 5 m verkleinert.
- **HamnetDB:** Die Daten stehen unter [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). Sie sind nicht in diesem Repository enthalten, jeder lädt sie selbst. Wer sie weitergibt, muss die HamnetDB nennen, dieselbe Lizenz verwenden und darf sie nicht kommerziell nutzen.
- **Bibliotheken und Schriften:** MapLibre GL JS, PMTiles, Protomaps Basemaps und Noto Sans. Die Lizenztexte liegen in [`app/web/vendor`](app/web/vendor) und [`app/web/fonts`](app/web/fonts).

Für den eigenen Code ist noch keine Lizenz festgelegt.
