# Einrichten auf einer Synology

[Zurück zur Übersicht](../README.md)

> Version 3 läuft auf einer Synology (Stand 01.01.2027). Mit Version 4 hat der Abruf aus der HamnetDB funktioniert, der Betrieb der Karte ist noch nicht bestätigt.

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

4. Baue den Container, lade die Daten und starte die Karte:

   ```sh
   docker compose build
   docker compose run --rm daten
   docker compose up -d karte
   docker compose logs karte
   ```

Zeigt der letzte Befehl keinen Fehler, öffne `http://<Adresse der Synology>:8080`.

Nutze zum Starten `docker compose up -d karte`. Ohne `-d` endet die Karte, sobald du das SSH-Fenster schließt.

Klappt etwas nicht, hilft die [Fehlersuche](fehlersuche.md).
