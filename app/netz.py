"""Speichert feste Punkte und Linkstrecken dauerhaft in einer JSON-Datei."""
import json
import math
import os
import secrets
import threading
from pathlib import Path

DATEI = Path(os.environ.get("NETZ", "/netz")) / "netz.json"
PASSWORT = os.environ.get("PASSWORT", "")
MAX_EINTRAEGE = 2000
_sperre = threading.Lock()


class Ungueltig(Exception):
    """Fehler, den der Benutzer beheben kann."""

    def __init__(self, text, code=400):
        super().__init__(text)
        self.code = code


def lesen():
    try:
        return json.loads(DATEI.read_text("utf-8"))
    except FileNotFoundError:
        return {"punkte": [], "strecken": []}


def _schreiben(netz):
    # Erst vollständig schreiben, dann ersetzen: Ein Stromausfall hinterlässt nie eine halbe Datei.
    teil = DATEI.with_suffix(".teil")
    with open(teil, "w", encoding="utf-8") as f:
        json.dump(netz, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(teil, DATEI)


def _zahl(d, feld, name, von, bis):
    w = d.get(feld)
    if isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or not von <= w <= bis:
        raise Ungueltig(f"{name} muss zwischen {von} und {bis} liegen.")
    return w


def _text(d, feld, name, laenge, pflicht=False):
    w = d.get(feld, "")
    if not isinstance(w, str) or len(w.strip()) > laenge:
        raise Ungueltig(f"{name} darf höchstens {laenge} Zeichen haben.")
    if pflicht and not w.strip():
        raise Ungueltig(f"{name} fehlt.")
    return w.strip()


def _punkt(netz, d, id_):
    p = {
        "id": id_,
        "name": _text(d, "name", "Der Name", 40, True),
        "lat": round(_zahl(d, "lat", "Die Breite", -85, 85), 6),
        "lng": round(_zahl(d, "lng", "Die Länge", -180, 180), 6),
        "h": _zahl(d, "h", "Die Antennenhöhe", 0, 500),
        "notiz": _text(d, "notiz", "Die Notiz", 500),
    }
    if any(q["id"] != id_ and q["name"].casefold() == p["name"].casefold() for q in netz["punkte"]):
        raise Ungueltig(f"Einen Punkt mit dem Namen „{p['name']}“ gibt es schon.", 409)
    return p


def _strecke(netz, d, id_):
    ids = {p["id"] for p in netz["punkte"]}
    if d.get("a") not in ids or d.get("b") not in ids:
        raise Ungueltig("Einer der beiden Punkte ist nicht mehr vorhanden.", 409)
    if d["a"] == d["b"]:
        raise Ungueltig("Eine Strecke braucht zwei verschiedene Punkte.")
    if d.get("status") not in ("geplant", "aktiv"):
        raise Ungueltig("Der Status ist ungültig.")
    s = {
        "id": id_, "a": d["a"], "b": d["b"], "status": d["status"],
        "ha": _zahl(d, "ha", "Die Antennenhöhe", 0, 500),
        "hb": _zahl(d, "hb", "Die Antennenhöhe", 0, 500),
        "mhz": _zahl(d, "mhz", "Die Frequenz", 30, 100000),
        "notiz": _text(d, "notiz", "Die Notiz", 500),
    }
    if any(t["id"] != id_ and {t["a"], t["b"]} == {s["a"], s["b"]} and t["mhz"] == s["mhz"] for t in netz["strecken"]):
        raise Ungueltig("Diese Strecke ist mit derselben Frequenz schon eingetragen.", 409)
    return s


PRUEFER = {"punkte": _punkt, "strecken": _strecke}


def speichern(art, daten, id_=None):
    """Legt einen Eintrag an oder ersetzt ihn."""
    if not isinstance(daten, dict):
        raise Ungueltig("Die Eingabe ist ungültig.")
    with _sperre:
        netz = lesen()
        liste = netz[art]
        if id_ is None:
            if len(liste) >= MAX_EINTRAEGE:
                raise Ungueltig(f"Mehr als {MAX_EINTRAEGE} Einträge sind nicht möglich.")
            eintrag = PRUEFER[art](netz, daten, secrets.token_hex(6))
            liste.append(eintrag)
        else:
            stelle = next((i for i, e in enumerate(liste) if e["id"] == id_), None)
            if stelle is None:
                raise Ungueltig("Den Eintrag gibt es nicht mehr.", 404)
            eintrag = liste[stelle] = PRUEFER[art](netz, daten, id_)
        _schreiben(netz)
        return eintrag


def loeschen(art, id_):
    """Löscht einen Eintrag, bei einem Punkt auch die Strecken, die dort enden."""
    with _sperre:
        netz = lesen()
        if not any(e["id"] == id_ for e in netz[art]):
            raise Ungueltig("Den Eintrag gibt es nicht mehr.", 404)
        netz[art] = [e for e in netz[art] if e["id"] != id_]
        if art == "punkte":
            netz["strecken"] = [s for s in netz["strecken"] if id_ not in (s["a"], s["b"])]
        _schreiben(netz)
