"""Lädt das Oberflächenmodell DOM20 von Bayern und verkleinert es auf ein 5-m-Raster. Braucht Internet.

Daten: Bayerische Vermessungsverwaltung – www.geodaten.bayern.de, CC BY 4.0.
"""
import io
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
from PIL import Image

import netz
import raster5
from server import grosskreis, punkt

INDEX = "https://geodaten.bayern.de/odd/a/dom20/meta/DOM/kml/kreis.kml"
SERVER = ("https://download1.bayernwolke.de", "https://download2.bayernwolke.de")
GLEICHZEITIG = 4
RECHNEN = threading.Semaphore(1)  # Eine Kachel braucht entpackt rund 250 MB Arbeitsspeicher.
MB_JE_KACHEL = 43.5
RAND_M = 250  # So weit darf ein Standort später verschoben werden, ohne dass Daten fehlen.
HILFE = """Aufruf: docker compose run --rm daten python bayern5.py <Auswahl>

  strecken                       alle eigenen Linkstrecken aus der Karte
  strecke 48.10,11.50 47.95,11.20   eine Strecke zwischen zwei Koordinaten
  liste                          Namen und Größen aller Landkreise und Städte
  "Landkreis Miesbach" ...       einen oder mehrere Landkreise
  alle                           ganz Bayern, rund 3,1 TB Download"""


def hole(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "aredn-karte"}), timeout=120) as r:
        daten = r.read()
        soll = r.headers.get("Content-Length")
    if soll and len(daten) != int(soll):
        raise OSError("unvollständig geladen")
    return daten


def kreise():
    text = hole(INDEX).decode("utf-8", "replace")
    liste = {}
    for teil in text.split("<Placemark>")[1:]:
        name = re.search(r"<name>([^<]+)</name>", teil)
        link = re.search(r"https://[^\"&<]+\.meta4", teil)
        groesse = re.search(r"Größe Download:.*?([\d.,]+ [GMT]B)", teil, re.S)
        if name and link:
            liste[name[1].strip()] = (link[0], groesse[1] if groesse else "?")
    if not liste:
        sys.exit("FEHLER: Die Liste der Landkreise hat ein unerwartetes Format.")
    return liste


def kacheln_aus(link):
    text = hole(link).decode("utf-8", "replace")
    return {(int(o), int(n)) for o, n in re.findall(r'<file name="32(\d{3})_(\d{4})_20_DOM\.tif">', text)}


def kacheln_strecke(a, b):
    _, lats, lons = grosskreis(a, b, 30)
    ost, nord = raster5.utm32(lats, lons)
    return {(int(o), int(n)) for dx in (-RAND_M, 0, RAND_M) for dy in (-RAND_M, 0, RAND_M)
            for o, n in zip((ost + dx) // 1000, (nord + dy) // 1000)}


def verkleinern(roh):
    bild = Image.open(io.BytesIO(roh))
    if bild.size != (5000, 5000) or bild.mode != "F":
        raise ValueError(f"unerwartetes Format {bild.size} {bild.mode}")
    feld = np.array(bild)
    feld[(feld < -500) | (feld > 5000)] = np.nan
    # Erst auf 1 m mitteln (dämpft einzelne Messfehler), dann je 5 m den höchsten Wert nehmen:
    # Dächer und Baumkronen sollen beim Verkleinern nicht verschwinden.
    meter = feld.reshape(1000, 5, 1000, 5).mean(axis=(1, 3))
    meter = np.where(np.isnan(meter), -np.inf, meter)
    grob = meter.reshape(200, 5, 200, 5).max(axis=(1, 3))
    return np.where(np.isfinite(grob), grob, np.nan)


def lade(kachel):
    o, n = kachel
    grund = None
    for versuch in range(4):
        try:
            roh = hole(f"{SERVER[versuch % 2]}/a/dom20/DOM/32{o}_{n}_20_DOM.tif")
            with RECHNEN:
                inhalt = raster5.packen(verkleinern(roh))
            ziel = raster5.pfad(o, n)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.parent.chmod(0o755)
            teil = ziel.with_suffix(".teil")
            teil.write_bytes(inhalt)
            teil.chmod(0o644)
            teil.replace(ziel)
            return "geladen", len(roh)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "außerhalb", 0
            grund = e
        except (OSError, ValueError) as e:
            grund = e
        time.sleep(2 * versuch)
    print(f"FEHLER bei Kachel {o}_{n}: {grund}", flush=True)
    return "fehler", 0


def auswahl(args):
    if args[0] == "strecken" and len(args) == 1:
        daten = netz.lesen()
        orte = {p["id"]: (p["lat"], p["lng"]) for p in daten["punkte"]}
        if not daten["strecken"]:
            sys.exit("In der Karte sind noch keine Linkstrecken gespeichert.")
        return set().union(*(kacheln_strecke(orte[s["a"]], orte[s["b"]]) for s in daten["strecken"]))
    if args[0] == "strecke":
        try:
            a, b = map(punkt, args[1:])
        except ValueError:
            sys.exit(HILFE)
        return kacheln_strecke(a, b)
    liste = kreise()
    if args[0] == "liste":
        for name, (_, groesse) in sorted(liste.items()):
            print(f"{name}  ({groesse})")
        sys.exit()
    if args[0] == "alle":
        namen = list(liste)
    else:
        klein = {k.casefold(): k for k in liste}
        fehlt = [a for a in args if a.casefold() not in klein]
        if fehlt:
            sys.exit(f"Nicht gefunden: {', '.join(fehlt)}. Die genauen Namen zeigt: python bayern5.py liste")
        namen = [klein[a.casefold()] for a in args]
    with ThreadPoolExecutor(8) as pool:
        return set().union(*pool.map(kacheln_aus, (liste[n][0] for n in namen)))


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "hilfe"):
        sys.exit(HILFE)
    try:
        gewaehlt = auswahl(args)
    except OSError as e:
        sys.exit(f"FEHLER: {e}")
    offen = sorted(k for k in gewaehlt if not raster5.pfad(*k).is_file())
    print(f"{len(gewaehlt)} Kacheln ausgewählt, {len(gewaehlt) - len(offen)} schon vorhanden. "
          f"Download höchstens etwa {len(offen) * MB_JE_KACHEL / 1000:.1f} GB, gespeichert werden etwa {len(offen) * 0.035:.1f} MB.", flush=True)
    raster5.ORDNER.mkdir(parents=True, exist_ok=True)
    raster5.ORDNER.chmod(0o755)
    zahl, mb, start, gemeldet = {}, 0, time.monotonic(), 0
    pool = ThreadPoolExecutor(GLEICHZEITIG)
    try:
        for i, f in enumerate(as_completed([pool.submit(lade, k) for k in offen]), 1):
            art, n = f.result()
            zahl[art] = zahl.get(art, 0) + 1
            mb += n / 1e6
            dauer = time.monotonic() - start
            if dauer - gemeldet > 10 or i == len(offen):
                gemeldet = dauer
                print(f"{i}/{len(offen)} Kacheln, {mb / 1000:.1f} GB geladen, {mb / dauer:.1f} MB/s, noch etwa {dauer / i * (len(offen) - i) / 3600:.1f} h", flush=True)
    except KeyboardInterrupt:
        pool.shutdown(wait=False, cancel_futures=True)
        sys.exit("Abgebrochen. Fertige Kacheln bleiben erhalten, derselbe Befehl macht weiter.")
    if zahl.get("außerhalb"):
        print(f"{zahl['außerhalb']} Kacheln liegen außerhalb von Bayern, dort gilt weiter das 30-m-Raster.")
    if zahl.get("fehler"):
        sys.exit(f"{zahl['fehler']} Kacheln fehlen noch. Bitte denselben Befehl noch einmal starten.")
    print("Fertig. Die Karte nutzt die feinen Daten sofort.")


if __name__ == "__main__":
    main()
