"""Lädt Karte und Höhendaten nach /daten. Nur dieser Schritt braucht Internet."""
import datetime
import math
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from server import HOEHEN, KARTE, DATEN, kachelname

DEM = "https://copernicus-dem-30m.s3.amazonaws.com"
PLANET = "https://build.protomaps.com"


def hole_hoehe(zelle):
    name = kachelname(*zelle)
    ziel = HOEHEN / name
    if ziel.is_file():
        return "vorhanden"
    teil = ziel.with_suffix(".part")
    for versuch in range(3):
        try:
            with urllib.request.urlopen(f"{DEM}/{name[:-4]}/{name}", timeout=60) as r, open(teil, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
                soll = int(r.headers["Content-Length"])
            if teil.stat().st_size != soll:
                raise OSError("unvollständig")
            teil.rename(ziel)
            return "geladen"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "meer"  # Copernicus liefert für reine Meeresflächen keine Kachel.
            grund = e
        except OSError as e:
            grund = e
    teil.unlink(missing_ok=True)
    print(f"FEHLER bei {name}: {grund}", flush=True)
    return "fehler"


def neueste_karte():
    heute = datetime.date.today()
    for tage in range(10):
        url = f"{PLANET}/{heute - datetime.timedelta(tage):%Y%m%d}.pmtiles"
        try:
            urllib.request.urlopen(urllib.request.Request(
                url, headers={"Range": "bytes=0-6", "User-Agent": "aredn-karte"}), timeout=30).close()
            return url
        except urllib.error.HTTPError:
            continue
    sys.exit("FEHLER: Keine aktuelle Karte auf build.protomaps.com gefunden.")


def rechte_setzen():
    """Der Kartendienst läuft ohne root und muss alles lesen können."""
    for pfad in (DATEN, HOEHEN, *HOEHEN.glob("*.tif"), KARTE):
        if pfad.exists():
            try:
                pfad.chmod(0o755 if pfad.is_dir() else 0o644)
            except OSError as e:
                print(f"Hinweis: Rechte von {pfad} nicht änderbar ({e})", flush=True)


def main():
    region = os.environ.get("REGION", "5.8,47.2,15.1,55.1")
    zoom = int(os.environ.get("KARTE_ZOOM", "15"))
    west, sued, ost, nord = (float(t) for t in region.split(","))
    HOEHEN.mkdir(parents=True, exist_ok=True)
    print(f"Region {region}, freier Speicher {shutil.disk_usage(DATEN).free / 1e9:.0f} GB", flush=True)

    zellen = [(la, lo) for la in range(math.floor(sued), math.ceil(nord)) for lo in range(math.floor(west), math.ceil(ost))]
    zahl = {}
    with ThreadPoolExecutor(4) as pool:
        for i, erg in enumerate(pool.map(hole_hoehe, zellen), 1):
            zahl[erg] = zahl.get(erg, 0) + 1
            print(f"Höhendaten {i}/{len(zellen)}", flush=True)
    if zahl.get("fehler"):
        sys.exit("FEHLER: Nicht alle Höhendaten geladen. Bitte noch einmal starten, Vorhandenes bleibt erhalten.")
    if not any(HOEHEN.glob("*.tif")):
        sys.exit("FEHLER: Für diese Region gibt es keine Höhendaten.")

    if KARTE.is_file() and os.environ.get("KARTE_NEU") != "1":
        print("Karte ist schon vorhanden (mit KARTE_NEU=1 neu laden).")
    else:
        url = neueste_karte()
        teil = KARTE.with_suffix(".part.pmtiles")
        teil.unlink(missing_ok=True)
        print(f"Lade Karte aus {url}", flush=True)
        if subprocess.run(["pmtiles", "extract", url, str(teil), f"--bbox={region}", f"--maxzoom={zoom}"]).returncode:
            teil.unlink(missing_ok=True)
            sys.exit("FEHLER: Die Karte konnte nicht geladen werden.")
        teil.rename(KARTE)
    rechte_setzen()
    print(f"Fertig. Die Karte hat {KARTE.stat().st_size / 1e9:.2f} GB, Höhendaten: {len(list(HOEHEN.glob('*.tif')))} Kacheln.")


if __name__ == "__main__":
    main()
