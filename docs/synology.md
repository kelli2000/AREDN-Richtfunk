# Einrichten auf einer Synology

[Zurück zur Übersicht](../README.md)

> Version 4 läuft auf einer Synology (Stand 01.01.2027). Version 5 ist dort noch nicht bestätigt.

Du brauchst den Container Manager (früher „Docker“) und einen SSH-Zugang mit Administratorrechten.

1. Lade das Repository mit **Code → Download ZIP** herunter und entpacke den Inhalt auf der Synology, zum Beispiel nach `/volume1/docker/aredn-map`. Dort müssen `compose.yml`, `Dockerfile` und die Ordner `app` und `daten` direkt nebeneinander liegen.
2. Melde dich per SSH an, wechsle mit `sudo -i` zu root und gehe in den Ordner:

   ```sh
   cd /volume1/docker/aredn-map
   ```

3. Lege bei Bedarf die Einstellungen fest, etwa für Bayern oder einen anderen Port:

   ```sh
   cp .env.beispiel .env
   vi .env
   ```

4. Baue den Container, lade die Daten und starte die Karte. Füge die Blöcke **einzeln** ein und warte, bis der vorige fertig ist. Sonst kann `docker compose run` die nächste Zeile verschlucken, und die Karte startet nicht.

   ```sh
   docker compose build
   ```

   ```sh
   docker compose run --rm daten
   ```

   Optional die Standorte und Funkstrecken aus der HamnetDB:

   ```sh
   docker compose run --rm daten python hamnetdb.py
   ```

   Wie du für Bayern [feinere Höhendaten](bayern5.md) lädst, steht auf einer eigenen Seite. Das geht auch später.

   ```sh
   docker compose up -d karte
   docker compose logs karte
   ```

Zeigt der letzte Befehl keinen Fehler, öffne `http://<Adresse der Synology>:8080`.

Nutze zum Starten `docker compose up -d karte`. Ohne `-d` endet die Karte, sobald du das SSH-Fenster schließt.

Klappt etwas nicht, hilft die [Fehlersuche](fehlersuche.md).
