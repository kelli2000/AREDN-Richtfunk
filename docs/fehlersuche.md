# Fehlersuche

[Zurück zur Übersicht](../README.md)

Die Meldungen des Containers zeigt `docker compose logs karte`.

| Meldung oder Problem | Ursache | Lösung |
|---|---|---|
| `Bind mount failed` | Der Ordner `daten` fehlt neben `compose.yml`. | `mkdir -p daten`, dann neu starten |
| `Permission denied: '/app/server.py'` | Version 1 hat die strengen Dateirechte des Rechners übernommen. | Version 2 einspielen und `docker compose build` ausführen |
| „Es sind noch keine Höhendaten geladen“ oder „Die Kartendatei fehlt“ | Die Daten sind nicht oder nicht vollständig geladen. | `docker compose run --rm daten`, danach die Seite neu laden |
| `FEHLER: Nicht alle Höhendaten geladen` | Die Internetverbindung war gestört. | Den Befehl noch einmal starten, Vorhandenes bleibt erhalten |
| `FEHLER: Die HamnetDB ist nicht erreichbar` | Kein Internet, oder die HamnetDB antwortet gerade nicht. | Später noch einmal versuchen, die bisherigen Daten bleiben erhalten |
| `no container found for service "karte"` | Die Karte läuft nicht, etwa beim Sichern. | `docker compose up -d karte`, dann den Befehl wiederholen |
| `netz-sicherung.json: No such file or directory` | Im aktuellen Ordner liegt keine Sicherung. | Erst [sichern](bedienung.md#sichern) oder in den Ordner mit der Datei wechseln |
| Die Karte ist nicht erreichbar und fehlt in `docker ps` | Der Startbefehl wurde nicht ausgeführt, etwa weil mehrere Befehle auf einmal eingefügt wurden. | `docker compose up -d karte` |
| Port 8080 ist belegt | Ein anderer Dienst nutzt ihn. | In `.env` zum Beispiel `PORT=8090` eintragen und die Karte neu starten |
| „sind keine Höhendaten vorhanden“ | Die Strecke verlässt die geladene Region oder führt über eine reine Meeresfläche. | `REGION` vergrößern und mit `KARTE_NEU=1` neu laden |
| Die Karte bleibt leer, das Ergebnis erscheint aber | Der gezeigte Ort liegt außerhalb der geladenen Region. | `REGION` prüfen |

Ob die Daten erkannt werden, zeigt `http://<Adresse des Rechners>:8080/api/status`. Dort sollte `"karte": true` und bei `hoehenkacheln` eine Zahl über 0 stehen.
