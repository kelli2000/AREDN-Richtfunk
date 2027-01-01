# Bedienung

[Zurück zur Übersicht](../README.md)

## Eine Strecke prüfen

1. Klicke auf die Karte, um Standort A zu setzen, und danach auf Standort B. Du kannst stattdessen links Koordinaten (`50.2320, 8.4580`) oder einen sechsstelligen Locator (`JO40FF`) eingeben. Ein Locator steht für die Mitte seines Felds und ist deshalb nur auf einige Kilometer genau.
2. Trage für beide Standorte die Antennenhöhe ein. Sie zählt ab der Oberfläche der Höhendaten, auf einem Dach also eher ab Dach als ab Straße.
3. Wähle das Band oder gib die Frequenz in MHz ein.
4. Lies unter der Karte das Ergebnis und den Geländeschnitt ab.

Zum Ändern ziehst du A oder B an eine andere Stelle. **Tauschen** vertauscht beide Standorte, **Neue Strecke** beginnt von vorn. Die Adresse im Browser enthält alle Eingaben, du kannst sie also als Lesezeichen speichern oder weitergeben.

## Feste Punkte und Linkstrecken

**Punkt eintragen:** Klicke links bei „Feste Punkte“ auf **Hinzufügen** und gib Name, Lage und Antennenhöhe ein. Hast du schon einen Standort auf der Karte gesetzt, ist seine Lage vorausgefüllt.

**Strecke eintragen:** Setze A und B und klicke unter der Karte auf **Als Linkstrecke speichern**. Ist ein Standort noch kein fester Punkt, gibst du ihm dabei einen Namen und er wird mitgespeichert.

**Benutzen:** Ein Klick auf einen festen Punkt in der Karte setzt ihn als A oder B. Sind beide schon gesetzt, öffnet der Klick den Punkt zum Ändern. Ein Klick auf eine Linkstrecke, in der Karte oder in der Liste, zeigt ihren Geländeschnitt. Strecken in Betrieb sind durchgezogen, geplante gestrichelt.

**Ändern und löschen:** über **Ändern** in der Liste. Löschst du einen Punkt, verschwinden auch seine Strecken. Verschiebst du A oder B auf der Karte, bleibt der gespeicherte Punkt, wo er ist. Jede Strecke hat eigene Antennenhöhen: Änderst du die Höhe am Punkt, bleiben vorhandene Strecken gleich.

Alle Benutzer sehen denselben Stand. Änderungen anderer erscheinen nach höchstens 30 Sekunden.

### HamnetDB

Sind die Daten geladen, zeigt die Karte die Standorte und Funkstrecken der HamnetDB in Türkis. Der Haken bei „HamnetDB“ blendet sie aus.

- Ein Klick auf einen Standort setzt ihn als A oder B. Du kannst auch das Rufzeichen in das Feld eingeben.
- Ein Klick auf eine Strecke zeigt ihren Geländeschnitt.
- Nennt die HamnetDB keine Antennenhöhe, rechnet die Karte mit 10 m und weist darauf hin.
- HamnetDB-Einträge lassen sich hier nicht ändern. **Als Linkstrecke speichern** legt eine eigene Kopie an.

Ein neuer Abruf ersetzt nur die HamnetDB-Ebene. Deine festen Punkte und Linkstrecken bleiben, wie sie sind.

### Sichern

Punkte und Strecken liegen im Docker-Volume `aredn-karte-netz`, nicht im Ordner `daten`. `docker compose down -v` löscht sie.

Zum Sichern muss die Karte laufen. Diese Befehle starten sie, falls nötig, und legen die Datei `netz-sicherung.json` im aktuellen Ordner ab:

```sh
docker compose up -d karte
docker compose cp karte:/netz/netz.json netz-sicherung.json
```

Solange noch nichts eingetragen ist, gibt es auch nichts zu sichern, und der zweite Befehl meldet, dass die Datei fehlt.

### Wiederherstellen

Das brauchst du nur, wenn Einträge verloren gegangen sind oder du auf einen anderen Rechner umziehst. **Der Befehl überschreibt alle aktuellen Punkte und Strecken** mit dem Stand der Sicherung. Führe ihn in dem Ordner aus, in dem `compose.yml` und `netz-sicherung.json` liegen:

```sh
docker compose run --rm -T --no-deps --entrypoint sh karte -c 'cat > /netz/netz.json' < netz-sicherung.json
```

## Was das Ergebnis bedeutet

| Ergebnis | Farbe der Strecke | Bedeutung |
|---|---|---|
| Sichtverbindung frei | Grün | Mindestens 60 % der 1. Fresnelzone sind überall frei. |
| Sicht frei, aber Fresnelzone eingeengt | Orange an den engen Stellen | Die Sichtlinie ist frei, der Abstand zum Gelände aber zu klein. |
| Keine Sichtverbindung | Rot an den blockierten Stellen | Gelände, Gebäude oder Bäume ragen in die Sichtlinie. |

Ist die Strecke nicht frei, steht dabei, um wie viele Meter **beide** Antennen höher stehen müssten.

## Die Werte

| Wert | Bedeutung |
|---|---|
| Entfernung | Länge der Strecke |
| Engste Stelle | Ort mit dem kleinsten Abstand, gemessen an der Fresnelzone |
| A → B, B → A | Richtung in Grad gegenüber geografisch Nord und Neigung der Antenne. Negative Neigung zeigt nach unten. |
| Freiraumdämpfung | Dämpfung bei freier Sicht, ohne Antennengewinn, Kabel und Hindernisse |
| Locator | Maidenhead-Locator beider Standorte |

Die Richtung bezieht sich nicht auf magnetisch Nord. Ein Kompass zeigt je nach Ort einige Grad daneben.

## Der Geländeschnitt

Grün ist das Gelände samt Erdkrümmung, die blaue Linie die Sichtlinie und der hellblaue Bereich die 1. Fresnelzone. Die gestrichelte Linie markiert die engste Stelle. Fahre mit Maus oder Finger über den Schnitt, um eine Stelle auf der Karte zu sehen.

## k-Faktor

Der k-Faktor beschreibt, wie stark die Luft die Funkwellen krümmt. `1,33` ist der übliche Wert. Für eine vorsichtige Planung kannst du einen kleineren Wert wie `1` probieren, dann wirkt die Erdkrümmung stärker.
