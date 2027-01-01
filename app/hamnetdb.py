"""Übernimmt Standorte und Funkstrecken aus der HamnetDB nach /daten/hamnetdb.json. Braucht Internet.

Genutzt wird der CSV-Export, den die HamnetDB unter „Utilities“ anbietet. Ihr Inhalt steht unter CC BY-NC-SA 3.0.
"""
import csv
import datetime
import ipaddress
import json
import math
import os
import re
import sys
import urllib.request
from collections import defaultdict

from server import DATEN, HAMNET

QUELLE = os.environ.get("HAMNETDB_URL", "https://hamnetdb.net").rstrip("/")
FUNK = re.compile(r"radio|ism", re.I)
# no_check in der HamnetDB: 2 und 3 sind Standorte ohne Hamnet, 5 sind virtuelle Standorte.
OHNE_HAMNET, VIRTUELL = {"2", "3"}, "5"


def tabelle(name, pflicht):
    with urllib.request.urlopen(f"{QUELLE}/csv.cgi?tab={name}", timeout=120) as r:
        roh = r.read()
    try:
        text = roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = roh.decode("latin-1")
    zeilen = text.splitlines()
    if zeilen and zeilen[0].startswith("sep="):
        zeilen = zeilen[1:]
    leser = csv.reader(zeilen)
    kopf = [k.strip().lower() for k in next(leser, [])]
    if not pflicht <= set(kopf):
        sys.exit(f"FEHLER: Die Tabelle „{name}“ der HamnetDB hat ein unerwartetes Format. Bisherige Daten bleiben erhalten.")
    return [e for e in (dict(zip(kopf, z)) for z in leser if len(z) == len(kopf)) if e.get("deleted", "0") in ("", "0")]


def zahl(text):
    """Die HamnetDB schreibt Dezimalzahlen mit Komma."""
    try:
        w = float(text.replace(",", "."))
    except ValueError:
        return None
    return w if math.isfinite(w) else None


def frequenz(text):
    """Erste Frequenz aus einer freien Angabe wie „5695MHz,10MHz BW“ in MHz."""
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(MHz|GHz)", text, re.I):
        w = zahl(m[1]) * (1000 if m[2].lower() == "ghz" else 1)
        if 300 <= w <= 100000:  # Kleinere Werte sind Bandbreiten.
            return round(w, 3)
    return None


def standorte(tab, region):
    west, sued, ost, nord = region
    orte = {}
    for s in tab:
        rufzeichen = s["callsign"].strip().lower()
        lat, lng = zahl(s["latitude"]), zahl(s["longitude"])
        if not rufzeichen or s["no_check"] == VIRTUELL or lat is None or lng is None:
            continue
        if sued <= lat <= nord and west <= lng <= ost and (lat, lng) != (0, 0):
            h = zahl(s["elevation"])
            orte[rufzeichen] = {
                "id": rufzeichen, "ort": s["name"].strip()[:80], "lat": round(lat, 6), "lng": round(lng, 6),
                "h": h if h and 0 < h <= 500 else None,  # leer oder 0 heißt: nicht eingetragen
                "hamnet": s["no_check"] not in OHNE_HAMNET,
            }
    return orte


def funkstrecken(netze, rechner, kanten):
    """Wie auf der Karte der HamnetDB: zwei Funk-Router im selben Backbone-Netz bilden eine Strecke."""
    strecken = {}
    adressen = []
    for h in rechner:
        if FUNK.search(h["typ"]) and h["typ"].startswith("Routing-"):
            try:
                adressen.append((int(ipaddress.IPv4Address(h["ip"].strip())), h))
            except ValueError:
                continue
    nach_netz = defaultdict(list)
    netzliste = []
    for n in netze:
        if n["typ"].startswith("Backbone-"):
            try:
                netzliste.append((ipaddress.IPv4Network(n["ip"].strip(), strict=False), n))
            except ValueError:
                continue
    # Über Präfixlängen nachschlagen statt jedes Netz mit jeder Adresse zu vergleichen.
    index = {(int(netz.network_address), netz.prefixlen): i for i, (netz, _) in enumerate(netzliste)}
    laengen = {p for _, p in index}
    for ip, h in adressen:
        for p in laengen:
            i = index.get((ip >> (32 - p) << (32 - p), p))
            if i is not None:
                nach_netz[i].append(h)
    for i, hosts in nach_netz.items():
        for typ in ("Routing-Radio", "Routing-ISM"):
            paar = [h for h in hosts if h["typ"] == typ and h["site"].strip()]
            if len(paar) == 2:
                mhz = next((f for f in map(frequenz, (netzliste[i][1]["radioparam"], paar[0]["radioparam"], paar[1]["radioparam"])) if f), None)
                merke(strecken, paar[0]["site"], paar[1]["site"], mhz)
    for k in kanten:
        if FUNK.search(k["typ"]):
            merke(strecken, k["left_site"], k["right_site"], frequenz(k["radioparam"]))
    return strecken


def merke(strecken, a, b, mhz):
    a, b = sorted((a.strip().lower(), b.strip().lower()))
    if a and b and a != b and not strecken.get((a, b)):
        strecken[(a, b)] = mhz


def main():
    region = tuple(float(t) for t in os.environ.get("REGION", "5.8,47.2,15.1,55.1").split(","))
    print(f"Lade Standorte und Strecken von {QUELLE}", flush=True)
    try:
        orte = standorte(tabelle("site", {"callsign", "name", "latitude", "longitude", "elevation", "no_check"}), region)
        strecken = funkstrecken(
            tabelle("subnet", {"ip", "typ", "radioparam"}),
            tabelle("host", {"ip", "typ", "site", "radioparam"}),
            tabelle("edge", {"left_site", "right_site", "typ", "radioparam"}))
    except OSError as e:
        sys.exit(f"FEHLER: Die HamnetDB ist nicht erreichbar ({e}). Bisherige Daten bleiben erhalten.")
    strecken = {k: v for k, v in strecken.items() if k[0] in orte and k[1] in orte}
    benutzt = {s for k in strecken for s in k}
    # Private Standorte ohne Hamnet nur übernehmen, wenn eine Funkstrecke dort endet.
    punkte = [{k: v for k, v in o.items() if k != "hamnet"} for o in orte.values() if o["hamnet"] or o["id"] in benutzt]
    if not punkte:
        sys.exit("FEHLER: In dieser Region hat die HamnetDB keine Standorte geliefert. Bisherige Daten bleiben erhalten.")
    punkte.sort(key=lambda p: p["id"])
    inhalt = {
        "stand": datetime.date.today().isoformat(), "punkte": punkte,
        "strecken": [{"id": f"{a}:{b}", "a": a, "b": b, "mhz": mhz} for (a, b), mhz in sorted(strecken.items())],
    }
    teil = DATEN / "hamnetdb.teil"
    teil.write_text(json.dumps(inhalt, ensure_ascii=False, separators=(",", ":")), "utf-8")
    teil.chmod(0o644)
    teil.replace(HAMNET)
    print(f"Fertig: {len(punkte)} Standorte und {len(strecken)} Funkstrecken. Lade die Karte im Browser neu.")


if __name__ == "__main__":
    main()
