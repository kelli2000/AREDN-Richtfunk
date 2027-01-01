"""Liest die Kacheln des Copernicus DEM (gekacheltes GeoTIFF, float32, Deflate) ohne GDAL."""
import struct
import zlib

import numpy as np

FELDER = {3: ("H", 2), 4: ("I", 4), 11: ("f", 4), 12: ("d", 8), 16: ("Q", 8)}


class GeoTiff:
    def __init__(self, pfad):
        self.f = open(pfad, "rb")
        kopf = self.f.read(8)
        self.e = {b"II": "<", b"MM": ">"}.get(kopf[:2])
        if not self.e or struct.unpack(self.e + "H", kopf[2:4])[0] != 42:
            raise OSError("kein TIFF")
        t = self._verzeichnis(struct.unpack(self.e + "I", kopf[4:])[0])
        self.breite, self.hoehe = t[256][0], t[257][0]
        self.kb, self.kh = t[322][0], t[323][0]
        self.stellen, self.laengen = t[324], t[325]
        self.praediktor = t.get(317, (1,))[0]
        if t[258][0] != 32 or t[339][0] != 3 or t[259][0] not in (8, 32946) or self.praediktor not in (1, 3):
            raise OSError("unbekanntes Format")
        self.dx, self.dy = t[33550][:2]
        self.x0, self.y0 = t[33922][3:5]  # linke obere Ecke des Rasters
        geo = t.get(34735, ())
        if any(geo[i] == 1025 and geo[i + 3] == 2 for i in range(4, len(geo) - 3, 4)):
            # PixelIsPoint: Der Bezugspunkt ist die Mitte der ersten Zelle, nicht ihre Ecke.
            self.x0 -= self.dx / 2
            self.y0 += self.dy / 2

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.f.close()

    def _verzeichnis(self, start):
        self.f.seek(start)
        anzahl = struct.unpack(self.e + "H", self.f.read(2))[0]
        roh, t = self.f.read(12 * anzahl), {}
        for i in range(anzahl):
            tag, typ, n = struct.unpack_from(self.e + "HHI", roh, 12 * i)
            if typ not in FELDER:
                continue
            code, laenge = FELDER[typ]
            daten = roh[12 * i + 8:12 * i + 12]
            if n * laenge > 4:
                self.f.seek(struct.unpack(self.e + "I", daten)[0])
                daten = self.f.read(n * laenge)
            t[tag] = struct.unpack_from(f"{self.e}{n}{code}", daten)
        return t

    def _block(self, nr):
        if not self.laengen[nr]:
            return np.full((self.kh, self.kb), np.nan, "f4")
        self.f.seek(self.stellen[nr])
        roh = np.frombuffer(zlib.decompress(self.f.read(self.laengen[nr])), "u1")
        if self.praediktor == 1:
            return roh.view(self.e + "f4").reshape(self.kh, self.kb)
        summe = np.cumsum(roh.reshape(self.kh, self.kb * 4), axis=1, dtype="u1")
        return summe.reshape(self.kh, 4, self.kb).transpose(0, 2, 1).copy().view(">f4")[:, :, 0]

    def werte(self, spalten, zeilen):
        """Rasterwerte an ganzzahligen Positionen."""
        nr = zeilen // self.kh * -(-self.breite // self.kb) + spalten // self.kb
        aus = np.empty(len(nr))
        for n in np.unique(nr):
            m = nr == n
            aus[m] = self._block(n)[zeilen[m] % self.kh, spalten[m] % self.kb]
        return aus
