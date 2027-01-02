"""AREDN-Karte: liefert Karte, Höhenprofil, feste Punkte und Weboberfläche. Braucht kein Internet."""
import json
import math
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import unquote

import numpy as np
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import netz
import raster5
from geotiff import GeoTiff

DATEN = Path(os.environ.get("DATEN", "/daten"))
KARTE = DATEN / "karte.pmtiles"
HOEHEN = DATEN / "hoehen"
HAMNET = DATEN / "hamnetdb.json"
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


def hoehenprofil(a, b):
    """Entfernung, Höhen in gleichen Abständen und Anteil der Strecke mit 5-m-Raster."""
    d, lats, lons = grosskreis(a, b, SCHRITT_M)
    if not raster5.vorhanden(lats, lons):
        d, lats, lons = grosskreis(a, b, max(SCHRITT_M, d / MAX_PUNKTE))
        return d, hoehen(lats, lons), 0
    d, lats, lons = grosskreis(a, b, raster5.ZELLE)
    h = raster5.werte(lats, lons)
    grob = np.isnan(h)
    anteil = 1 - grob.mean()
    if grob.any():
        h[grob] = hoehen(lats[grob], lons[grob])
    n = len(h) - 1
    if n > MAX_PUNKTE:
        # Lange Strecken zusammenfassen, dabei je Abschnitt das höchste Hindernis behalten.
        kurz = np.full(MAX_PUNKTE + 1, -np.inf)
        np.maximum.at(kurz, np.round(np.arange(n + 1) * MAX_PUNKTE / n).astype(int), h)
        kurz[0], kurz[-1] = h[0], h[-1]
        h = kurz
    return d, h, anteil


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


def grosskreis(a, b, schritt):
    """Entfernung in m und Punkte auf dem Großkreis, höchstens schritt m auseinander."""
    def vektor(p):
        la, lo = math.radians(p[0]), math.radians(p[1])
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
    va, vb = vektor(a), vektor(b)
    winkel = math.atan2(np.linalg.norm(np.cross(va, vb)), float(va @ vb))
    d = winkel * ERDRADIUS
    n = max(50, math.ceil(d / schritt))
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
    try:
        d, h, fein = hoehenprofil(a, b)
    except KeineHoehe as e:
        return fehler(str(e), 422)
    return JSONResponse({"entfernung_m": round(d, 1), "hoehen_m": [round(float(x), 1) for x in h], "anteil_5m": round(float(fein), 3)})


def status(request):
    return JSONResponse({"karte": KARTE.is_file(), "hoehenkacheln": len(list(HOEHEN.glob("*.tif"))), "raster_5m": raster5.ORDNER.is_dir()})


MAX_BYTES = 10_000


async def netz_aendern(request):
    """Anlegen (POST), Ändern (PUT) und Löschen (DELETE) von Punkten und Strecken."""
    # Die eigene Kopfzeile verhindert auch, dass fremde Webseiten im Browser Änderungen auslösen.
    passwort = request.headers.get("x-passwort")
    if passwort is None:
        return fehler("Die Anfrage ist ungültig.", 400)
    if netz.PASSWORT and not secrets.compare_digest(unquote(passwort).encode(), netz.PASSWORT.encode()):
        return fehler("Das Passwort ist falsch oder fehlt.", 401)
    art, id_ = request.path_params["art"], request.path_params.get("id")
    if art not in netz.PRUEFER:
        return fehler("Nicht gefunden.", 404)
    try:
        if request.method == "DELETE":
            await run_in_threadpool(netz.loeschen, art, id_)
            return JSONResponse({})
        roh = b""
        async for teil in request.stream():
            roh += teil
            if len(roh) > MAX_BYTES:
                return fehler("Die Eingabe ist zu groß.", 413)
        try:
            daten = json.loads(roh)
        except ValueError:
            return fehler("Die Eingabe ist ungültig.", 400)
        return JSONResponse(await run_in_threadpool(netz.speichern, art, daten, id_))
    except netz.Ungueltig as e:
        return fehler(str(e), e.code)
    except (OSError, ValueError) as e:
        print(f"Speicherfehler: {e!r}", file=sys.stderr, flush=True)
        return fehler("Speichern ist fehlgeschlagen. Näheres zeigt docker compose logs karte.", 500)


def netz_lesen(request):
    try:
        inhalt = netz.lesen()
    except (OSError, ValueError) as e:
        print(f"Speicherfehler: {e!r}", file=sys.stderr, flush=True)
        return fehler("Die gespeicherten Punkte sind nicht lesbar. Näheres zeigt docker compose logs karte.", 500)
    return JSONResponse({**inhalt, "passwort": bool(netz.PASSWORT)}, headers={"Cache-Control": "no-store"})


def hamnet_lesen(request):
    if not HAMNET.is_file():
        return JSONResponse({"punkte": [], "strecken": []})
    return FileResponse(HAMNET, media_type="application/json", headers={"Cache-Control": "no-cache"})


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
    Route("/api/hamnet", hamnet_lesen, middleware=[Middleware(GZipMiddleware)]),
    Route("/api/netz", netz_lesen),
    Route("/api/netz/{art}", netz_aendern, methods=["POST"]),
    Route("/api/netz/{art}/{id}", netz_aendern, methods=["PUT", "DELETE"]),
    Route("/karte.pmtiles", karte, methods=["GET", "HEAD"]),
    Route("/fonts/{name}/{bereich}", schrift),
    Mount("/", GZipMiddleware(StaticFiles(directory=WEB, html=True), minimum_size=1000)),
])
