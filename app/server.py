"""AREDN-Karte: liefert Karte, Höhenprofil und Weboberfläche. Braucht kein Internet."""
import math
import os
from pathlib import Path

import numpy as np
from starlette.applications import Starlette
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from geotiff import GeoTiff

DATEN = Path(os.environ.get("DATEN", "/daten"))
KARTE = DATEN / "karte.pmtiles"
HOEHEN = DATEN / "hoehen"
WEB = Path(__file__).parent / "web"
ERDRADIUS = 6371008.8
MAX_KM = 200
SCHRITT_M = 30
MAX_PUNKTE = 5000


class KeineHoehe(Exception):
    pass


def kachelname(lat, lon):
    ns, ew = ("N" if lat >= 0 else "S"), ("E" if lon >= 0 else "W")
    return f"Copernicus_DSM_COG_10_{ns}{abs(lat):02d}_00_{ew}{abs(lon):03d}_00_DEM.tif"


def hoehen(lats, lons):
    """Bilinear interpolierte Höhen in m für Punkte entlang einer Strecke."""
    werte = np.empty(len(lats))
    zellen = np.stack([np.floor(lats), np.floor(lons)], axis=1).astype(int)
    for zlat, zlon in np.unique(zellen, axis=0):
        pfad = HOEHEN / kachelname(int(zlat), int(zlon))
        if not pfad.is_file():
            raise KeineHoehe(f"Für {zlat}° N, {zlon}° O sind keine Höhendaten vorhanden.")
        alle = np.flatnonzero((zellen[:, 0] == zlat) & (zellen[:, 1] == zlon))
        with GeoTiff(pfad) as tif:
            # Lage in Rasterzellen, bezogen auf die Zellmitten
            x = np.clip((lons[alle] - tif.x0) / tif.dx - 0.5, 0, tif.breite - 1)
            y = np.clip((tif.y0 - lats[alle]) / tif.dy - 0.5, 0, tif.hoehe - 1)
            x0 = np.minimum(x.astype(int), tif.breite - 2)
            y0 = np.minimum(y.astype(int), tif.hoehe - 2)
            fx, fy = x - x0, y - y0
            ecken = tif.werte(np.concatenate([x0, x0 + 1, x0, x0 + 1]), np.concatenate([y0, y0, y0 + 1, y0 + 1]))
            nw, no, sw, so = ecken.reshape(4, -1)
            werte[alle] = (nw * (1 - fx) + no * fx) * (1 - fy) + (sw * (1 - fx) + so * fx) * fy
    if not np.all(np.isfinite(werte)) or werte.min() < -500:
        raise KeineHoehe("Die Höhendaten haben auf dieser Strecke eine Lücke.")
    return werte


def punkt(text):
    lat, lon = (float(t) for t in text.split(","))
    if not (-85 <= lat <= 85 and -180 <= lon < 180):
        raise ValueError
    return lat, lon


def grosskreis(a, b):
    """Entfernung in m und gleichmäßig verteilte Punkte auf dem Großkreis."""
    def vektor(p):
        la, lo = math.radians(p[0]), math.radians(p[1])
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
    va, vb = vektor(a), vektor(b)
    winkel = math.atan2(np.linalg.norm(np.cross(va, vb)), float(va @ vb))
    d = winkel * ERDRADIUS
    n = min(MAX_PUNKTE, max(50, math.ceil(d / SCHRITT_M)))
    t = np.linspace(0, 1, n + 1)[:, None]
    v = (np.sin((1 - t) * winkel) * va + np.sin(t * winkel) * vb) / math.sin(winkel)
    return d, np.degrees(np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1]))), np.degrees(np.arctan2(v[:, 1], v[:, 0]))


def fehler(text, code):
    return JSONResponse({"fehler": text}, status_code=code)


def profil(request):
    try:
        a, b = punkt(request.query_params["a"]), punkt(request.query_params["b"])
    except (KeyError, ValueError):
        return fehler("Die Koordinaten sind ungültig.", 400)
    grob = math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 111.2
    if grob < 0.05:
        return fehler("Die beiden Standorte liegen zu dicht beieinander.", 400)
    if grob > MAX_KM:
        return fehler(f"Die Strecke ist länger als {MAX_KM} km.", 400)
    d, lats, lons = grosskreis(a, b)
    try:
        h = hoehen(lats, lons)
    except KeineHoehe as e:
        return fehler(str(e), 422)
    return JSONResponse({"entfernung_m": round(d, 1), "hoehen_m": [round(float(x), 1) for x in h]})


def status(request):
    return JSONResponse({"karte": KARTE.is_file(), "hoehenkacheln": len(list(HOEHEN.glob("*.tif")))})


def karte(request):
    # FileResponse beantwortet Range-Anfragen: Der Browser lädt nur den sichtbaren Ausschnitt.
    if not KARTE.is_file():
        return fehler("Die Kartendatei fehlt.", 404)
    return FileResponse(KARTE, media_type="application/octet-stream", headers={"Cache-Control": "no-cache"})


def schrift(request):
    # Schriftbereiche, die nicht mitgeliefert werden, sind leer statt 404.
    wurzel = (WEB / "fonts").resolve()
    pfad = (wurzel / request.path_params["name"] / request.path_params["bereich"]).resolve()
    if pfad.is_relative_to(wurzel) and pfad.is_file():
        return FileResponse(pfad, media_type="application/x-protobuf", headers={"Cache-Control": "max-age=604800"})
    return Response(b"", media_type="application/x-protobuf")


app = Starlette(routes=[
    Route("/api/status", status),
    Route("/api/profil", profil),
    Route("/karte.pmtiles", karte, methods=["GET", "HEAD"]),
    Route("/fonts/{name}/{bereich}", schrift),
    Mount("/", GZipMiddleware(StaticFiles(directory=WEB, html=True), minimum_size=1000)),
])
