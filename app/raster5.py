"""Höhendaten im 5-m-Raster: eine kleine Datei je Quadratkilometer, Koordinaten in UTM 32 (EPSG:25832).

Jede Datei enthält 200 x 200 Werte in Dezimetern, Zeilen von Nord nach Süd, als Differenzen zum
linken Nachbarn mit zlib gepackt.
"""
import math
import os
import zlib
from pathlib import Path

import numpy as np

ORDNER = Path(os.environ.get("DATEN", "/daten")) / "hoehen5"
ZELLE = 5
SEITE = 1000 // ZELLE
LEER = -32768


def pfad(ost_km, nord_km):
    return ORDNER / str(ost_km) / f"{nord_km}.z"


def packen(hoehen):
    """Höhen in m (NaN für unbekannt) als Dateiinhalt."""
    dm = np.where(np.isfinite(hoehen), np.round(hoehen * 10), LEER).astype("<i2")
    return zlib.compress(np.diff(dm, axis=1, prepend=np.zeros((SEITE, 1), "<i2")).astype("<i2").tobytes(), 9)


def _auspacken(roh):
    dm = np.cumsum(np.frombuffer(zlib.decompress(roh), "<i2").reshape(SEITE, SEITE), axis=1, dtype="<i2")
    return np.where(dm == LEER, np.nan, dm / 10)


def utm32(lats, lons):
    """Geografische Koordinaten nach UTM 32 in m (Krüger-Reihe, auf Millimeter genau)."""
    n = 1 / (2 * 298.257222101 - 1)
    a = 6378137 / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    alpha = (n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16, 13 * n**2 / 48 - 3 * n**3 / 5, 61 * n**3 / 240)
    e = 2 * math.sqrt(n) / (1 + n)
    phi, lam = np.radians(lats), np.radians(np.asarray(lons) - 9)
    t = np.sinh(np.arctanh(np.sin(phi)) - e * np.arctanh(e * np.sin(phi)))
    xi, eta = np.arctan2(t, np.cos(lam)), np.arctanh(np.sin(lam) / np.sqrt(1 + t**2))
    nord, ost = xi.copy(), eta.copy()
    for j, al in enumerate(alpha, 1):
        nord += al * np.sin(2 * j * xi) * np.cosh(2 * j * eta)
        ost += al * np.cos(2 * j * xi) * np.sinh(2 * j * eta)
    return 500000 + 0.9996 * a * ost, 0.9996 * a * nord


def _kacheln(ost, nord):
    return np.unique(np.stack([ost // 1000, nord // 1000], axis=1).astype(int), axis=0)


def vorhanden(lats, lons):
    """Ob irgendwo an diesen Punkten feine Daten liegen."""
    return ORDNER.is_dir() and any(pfad(int(o), int(n)).is_file() for o, n in _kacheln(*utm32(lats, lons)))


def werte(lats, lons):
    """Höhe der Rasterzelle an jedem Punkt, NaN ohne feine Daten."""
    ost, nord = utm32(lats, lons)
    aus = np.full(len(ost), np.nan)
    for o, n in _kacheln(ost, nord):
        try:
            feld = _auspacken(pfad(int(o), int(n)).read_bytes())
        except FileNotFoundError:
            continue
        m = (ost // 1000 == o) & (nord // 1000 == n)
        spalte = ((ost[m] - o * 1000) // ZELLE).astype(int)
        zeile = SEITE - 1 - ((nord[m] - n * 1000) // ZELLE).astype(int)
        aus[m] = feld[zeile, spalte]
    return aus
