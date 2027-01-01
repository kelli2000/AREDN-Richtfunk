# Bedienung

[Zurück zur Übersicht](../README.md)

## Eine Strecke prüfen

1. Klicke auf die Karte, um Standort A zu setzen, und danach auf Standort B. Du kannst stattdessen links Koordinaten (`50.2320, 8.4580`) oder einen sechsstelligen Locator (`JO40FF`) eingeben. Ein Locator steht für die Mitte seines Felds und ist deshalb nur auf einige Kilometer genau.
2. Trage für beide Standorte die Antennenhöhe ein. Sie zählt ab der Oberfläche der Höhendaten, auf einem Dach also eher ab Dach als ab Straße.
3. Wähle das Band oder gib die Frequenz in MHz ein.
4. Lies unter der Karte das Ergebnis und den Geländeschnitt ab.

Zum Ändern ziehst du A oder B an eine andere Stelle. **Tauschen** vertauscht beide Standorte, **Neue Strecke** beginnt von vorn. Die Adresse im Browser enthält alle Eingaben, du kannst sie also als Lesezeichen speichern oder weitergeben.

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
