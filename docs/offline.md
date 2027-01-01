# Einrichten ohne Internet am Docker-Rechner

[Zurück zur Übersicht](../README.md)

Hat der Docker-Rechner im AREDN-Netz kein Internet, bereitest du alles auf einem anderen Rechner vor. Dieser braucht Docker und den **gleichen Prozessortyp** (beide x86-64 oder beide ARM64).

Auf dem Rechner mit Internet, im Ordner des Repositorys. Füge die Befehle einzeln ein und warte, bis der vorige fertig ist:

```sh
docker compose build
```

```sh
docker compose run --rm daten
```

```sh
docker compose run --rm daten python hamnetdb.py
```

```sh
docker save aredn-karte:4 -o aredn-karte.tar
```

Kopiere danach den ganzen Ordner samt `daten` und `aredn-karte.tar` auf den Docker-Rechner. Der Datenträger muss Dateien über 4 GB aufnehmen können. Mit FAT32 geht das nicht, mit exFAT schon.

Auf dem Docker-Rechner, im kopierten Ordner:

```sh
docker load -i aredn-karte.tar
docker compose up -d karte
```
