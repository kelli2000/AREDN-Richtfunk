import * as maplibregl from "./vendor/maplibre-gl.mjs";

const $ = (id) => document.getElementById(id);
const ERDRADIUS = 6371008.8;
const zahl = (x, n = 0) => x.toLocaleString("de-DE", { minimumFractionDigits: n, maximumFractionDigits: n });
const ort = { a: null, b: null };   // mit .punkt = id, wenn ein fester Punkt gewählt ist
const linie = (c, eigenschaften) => ({ type: "Feature", properties: eigenschaften, geometry: { type: "LineString", coordinates: c } });
const sammlung = (features) => ({ type: "FeatureCollection", features });
let profil = null;      // { d, h[] } vom Server
let rechnung = null;    // Ergebnis der Auswertung
let anfrage = 0;
let netz = { punkte: [], strecken: [], passwort: false };
let hamnet = { punkte: [], strecken: [] };   // aus der HamnetDB, nur zum Ansehen und Auswählen
let passwort = sessionStorage.getItem("passwort") ?? "";
let passen = false;      // Strecke nach dem Laden ins Bild rücken

/* ---------- Koordinaten ---------- */
function locator({ lat, lng }) {
  const x = lng + 180, y = lat + 90, c = (n) => String.fromCharCode(65 + n);
  return c(x / 20 | 0) + c(y / 10 | 0) + (x % 20 / 2 | 0) + (y % 10 | 0) + c(x % 2 * 12 | 0) + c(y % 1 * 24 | 0);
}
function lies(text) {
  const t = text.trim();
  const m = /^([A-R])([A-R])(\d)(\d)([A-X])([A-X])$/i.exec(t);
  if (m) {
    const n = (s) => s.toUpperCase().charCodeAt(0) - 65;
    return { lng: n(m[1]) * 20 + +m[3] * 2 + (n(m[5]) + 0.5) / 12 - 180, lat: n(m[2]) * 10 + +m[4] + (n(m[6]) + 0.5) / 24 - 90 };
  }
  // "50.1, 8.6", "50.1 8.6" und deutsch "50,1 8,6" oder "50,1; 8,6"
  const k = /^(-?\d+(?:[.,]\d+)?)\s*[;\s]\s*(-?\d+(?:[.,]\d+)?)$/.exec(t) || /^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$/.exec(t);
  if (!k) return null;
  const lat = +k[1].replace(",", "."), lng = +k[2].replace(",", ".");
  return Math.abs(lat) <= 85 && Math.abs(lng) < 180 ? { lat, lng } : null;
}
const gleich = (x, y) => x.toLowerCase() === y.toLowerCase();
/** Eingabe als Name eines festen Punkts, Rufzeichen der HamnetDB, Locator oder Koordinaten. */
function suche(t) {
  const n = t.trim(), p = netz.punkte.find((x) => gleich(x.name, n));
  if (p) return { ...p, punkt: p.id };
  return hamnet.punkte.find((x) => gleich(x.id, n)) ?? lies(n);
}
const text = (p) => `${p.lat.toFixed(5)}, ${p.lng.toFixed(5)}`;

/* ---------- Karte ---------- */
const stand = await fetch("api/status").then((r) => r.json()).catch(() => ({}));
const basis = new URL(".", location.href).href;
maplibregl.addProtocol("pmtiles", new pmtiles.Protocol().tile);
const karte = new maplibregl.Map({
  container: "karte",
  bounds: [[5.8, 47.2], [15.1, 55.1]],
  dragRotate: false,
  attributionControl: { compact: false },
  style: {
    version: 8,
    glyphs: `${basis}fonts/{fontstack}/{range}.pbf`,
    sprite: `${basis}sprites/light`,
    sources: stand.karte ? {
      protomaps: { type: "vector", url: `pmtiles://${basis}karte.pmtiles`, attribution: "© OpenStreetMap-Mitwirkende, Protomaps | Höhen: Copernicus DEM © DLR, Airbus; EU/ESA" + (stand.raster_5m ? "; Bayerische Vermessungsverwaltung – www.geodaten.bayern.de, CC BY 4.0, verändert" : "") },
    } : {},
    layers: stand.karte ? basemaps.layers("protomaps", basemaps.namedFlavor("light"), { lang: "de" })
      : [{ id: "leer", type: "background", paint: { "background-color": "#e8ebef" } }],
  },
});
karte.touchZoomRotate.disableRotation();
karte.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
karte.addControl(new maplibregl.ScaleControl(), "bottom-left");
karte.getCanvas().style.cursor = "crosshair";

const marken = {};
for (const s of ["a", "b"]) {
  const el = document.createElement("div");
  el.className = `punkt ${s}`;
  el.textContent = s.toUpperCase();
  marken[s] = new maplibregl.Marker({ element: el, draggable: true });
  marken[s].on("dragend", () => setze(s, marken[s].getLngLat()));
  $(`p${s}`).addEventListener("change", () => {
    const p = suche($(`p${s}`).value);
    if (!p) return melde("Das finde ich nicht. Beispiele: 50.2320, 8.4580, JO40FF oder der Name eines Punkts.", true);
    if (p.ort !== undefined) return nimmHamnet(s, p, true);
    if (p.punkt) return nimmPunkt(s, p, true);
    setze(s, p, true);
  });
}
const stelleEl = document.createElement("div");
stelleEl.className = "stelle";
const stelle = new maplibregl.Marker({ element: stelleEl });

const geladen = new Promise((ok) => karte.once("load", ok));
geladen.then(() => {
  karte.addSource("hamnet-strecken", { type: "geojson", data: sammlung([]) });
  karte.addSource("hamnet-punkte", { type: "geojson", data: sammlung([]), attribution: "Standorte: HamnetDB, CC BY-NC-SA 3.0" });
  karte.addLayer({ id: "hamnet-strecken", type: "line", source: "hamnet-strecken", paint: { "line-color": "#0f766e", "line-width": 1.5 } });
  karte.addLayer({ id: "hamnet-punkte", type: "circle", source: "hamnet-punkte",
    paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 2.5, 11, 5], "circle-color": "#0f766e", "circle-stroke-color": "#fff", "circle-stroke-width": 1 } });
  karte.addLayer({ id: "hamnet-namen", type: "symbol", source: "hamnet-punkte", minzoom: 9,
    layout: { "text-field": ["get", "id"], "text-font": ["Noto Sans Regular"], "text-size": 12, "text-anchor": "top", "text-offset": [0, 0.6] },
    paint: { "text-color": "#0f5f59", "text-halo-color": "#fff", "text-halo-width": 1.5 } });
  karte.addSource("netz-strecken", { type: "geojson", data: sammlung([]) });
  karte.addSource("netz-punkte", { type: "geojson", data: sammlung([]) });
  karte.addSource("strecke", { type: "geojson", data: sammlung([]) });
  const netzLinie = (id, status, mehr) => karte.addLayer({ id, type: "line", source: "netz-strecken",
    filter: ["==", ["get", "status"], status], paint: { "line-color": "#1e3a8a", "line-width": 3, ...mehr } });
  netzLinie("netz-aktiv", "aktiv", {});
  netzLinie("netz-geplant", "geplant", { "line-dasharray": [2, 1.5] });
  karte.addLayer({ id: "rand", type: "line", source: "strecke", paint: { "line-color": "#fff", "line-width": 7 } });
  karte.addLayer({ id: "strecke", type: "line", source: "strecke", paint: { "line-width": 4,
    "line-color": ["match", ["get", "s"], 0, "#17803d", 1, "#d97706", 2, "#d92d20", "#4a5564"] } });
  karte.addLayer({ id: "netz-punkte", type: "circle", source: "netz-punkte",
    paint: { "circle-radius": 7, "circle-color": "#1e3a8a", "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
  karte.addLayer({ id: "netz-namen", type: "symbol", source: "netz-punkte",
    layout: { "text-field": ["get", "name"], "text-font": ["Noto Sans Medium"], "text-size": 13, "text-anchor": "top", "text-offset": [0, 0.8] },
    paint: { "text-color": "#1e3a8a", "text-halo-color": "#fff", "text-halo-width": 2 } });
  for (const l of ["netz-punkte", "netz-aktiv", "netz-geplant", "hamnet-punkte", "hamnet-strecken"]) {
    karte.on("mouseenter", l, () => { karte.getCanvas().style.cursor = "pointer"; });
    karte.on("mouseleave", l, () => { karte.getCanvas().style.cursor = "crosshair"; });
  }
  malNetz();
  malHamnet();
});
karte.on("click", (e) => {
  const treffer = (layers, r) => karte.getLayer(layers[0]) && karte.queryRenderedFeatures([[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]], { layers })[0];
  const frei = !ort.a ? "a" : !ort.b ? "b" : null;
  const t = treffer(["netz-punkte"], 6);
  const p = t && netz.punkte.find((x) => x.id === t.properties.id);
  if (p) return frei ? nimmPunkt(frei, p) : bearbeitePunkt(p);
  const hp = frei && treffer(["hamnet-punkte"], 5);
  const o = hp && hamnet.punkte.find((x) => x.id === hp.properties.id);
  if (o) return nimmHamnet(frei, o);
  // Während der Suche nach Standort B setzt ein Klick auf eine Linie den Punkt.
  const l = frei !== "b" && treffer(["netz-aktiv", "netz-geplant"], 4);
  const s = l && netz.strecken.find((x) => x.id === l.properties.id);
  if (s) return zeigeStrecke(s);
  const hl = frei !== "b" && treffer(["hamnet-strecken"], 3);
  const hs = hl && hamnet.strecken.find((x) => x.id === hl.properties.id);
  if (hs) return zeigeHamnet(hs);
  if (frei) setze(frei, e.lngLat);
});

/* ---------- Ablauf ---------- */
function melde(t, istFehler = false) { $("hinweis").textContent = t; $("hinweis").className = istFehler ? "fehler" : ""; }
function anleitung() {
  if (!stand.hoehenkacheln) melde("Es sind noch keine Höhendaten geladen. Siehe LIESMICH, Schritt „Daten laden“.", true);
  else if (!stand.karte) melde("Die Kartendatei fehlt. Siehe LIESMICH, Schritt „Daten laden“.", true);
  else if (!ort.a) melde("Klicke auf die Karte, um Standort A zu setzen.");
  else if (!ort.b) melde("Klicke jetzt auf Standort B.");
  else {
    const o = ["a", "b"].filter((s) => ort[s].ohneHoehe).map((s) => ort[s].name);
    melde(o.length ? `Die HamnetDB nennt keine Antennenhöhe für ${o.join(" und ")}. Bitte prüfe den Wert.` : "Ziehe A oder B, um die Strecke zu ändern.");
  }
}
function setze(s, p, zeigen = false) {
  ort[s] = { lat: p.lat, lng: p.lng, name: p.punkt ? null : p.ort !== undefined ? p.id : null, ohneHoehe: p.ort !== undefined && p.h == null, punkt: p.punkt ?? netz.punkte.find((q) => text(q) === text(p))?.id ?? null };
  $(`w${s}`).value = ort[s].punkt ?? "";
  marken[s].setLngLat(p).addTo(karte);
  $(`p${s}`).value = text(ort[s]);
  anleitung();
  if (zeigen && !(ort.a && ort.b)) karte.flyTo({ center: p, zoom: Math.max(karte.getZoom(), 10) });
  if (ort.a && ort.b) { passen = zeigen; lade(); }
  merke();
}
function einpassen() {
  const g = new maplibregl.LngLatBounds(ort.a, ort.a).extend(ort.b);
  karte.fitBounds(g, { padding: 60, maxZoom: 14, duration: 0 });
}
async function lade() {
  const nr = ++anfrage;
  $("ergebnis").setAttribute("aria-busy", "true");
  rechnung = null; stelle.remove(); malStrecke();
  const q = (p) => `${p.lat.toFixed(6)},${p.lng.toFixed(6)}`;
  try {
    const r = await fetch(`api/profil?a=${q(ort.a)}&b=${q(ort.b)}`);
    const j = await r.json();
    if (nr !== anfrage) return;
    profil = r.ok ? { d: j.entfernung_m, h: j.hoehen_m, fein: j.anteil_5m ?? 0 } : null;
    zeige();
    if (!r.ok) melde(j.fehler, true);
  } catch {
    if (nr !== anfrage) return;
    profil = null; zeige();
    melde("Der Server antwortet nicht. Bitte Verbindung prüfen und A oder B noch einmal setzen.", true);
  }
}
const wert = (id) => { const e = $(id); return e.value !== "" && e.checkValidity() ? +e.value : null; };

function rechne() {
  const ha = wert("ha"), hb = wert("hb"), mhz = wert("mhz"), k = wert("k");
  if ([ha, hb, mhz, k].includes(null)) { melde("Bitte Antennenhöhen, Frequenz und k-Faktor prüfen.", true); return null; }
  const { d: D, h } = profil, n = h.length - 1, lam = 299.792458 / mhz;
  const za = h[0] + ha, zb = h[n] + hb, p = [];
  let eng = null, fehlt = 0;
  for (let i = 0; i <= n; i++) {
    const d = D * i / n;
    const boden = h[i] + d * (D - d) / (2 * k * ERDRADIUS);
    const sicht = za + (zb - za) * i / n;
    const f1 = Math.sqrt(lam * d * (D - d) / D);
    const frei = sicht - boden, anteil = f1 ? frei / f1 : Infinity;
    const q = { d, boden, sicht, f1, frei, anteil, h: h[i], s: 0 };
    // Die ersten und letzten 30 m (eine Rasterzelle) gehören zum Standort selbst.
    if (d >= 30 && D - d >= 30) {
      q.s = anteil < 0 ? 2 : anteil < 0.6 ? 1 : 0;
      if (!eng || anteil < eng.anteil) eng = q;
      fehlt = Math.max(fehlt, 0.6 * f1 - frei);
    }
    p.push(q);
  }
  return { D, p, eng, fehlt, za, zb, mhz, k };
}
function azimut(a, b) {
  const r = Math.PI / 180, dl = (b.lng - a.lng) * r;
  const y = Math.sin(dl) * Math.cos(b.lat * r);
  const x = Math.cos(a.lat * r) * Math.sin(b.lat * r) - Math.sin(a.lat * r) * Math.cos(b.lat * r) * Math.cos(dl);
  return (Math.atan2(y, x) / r + 360) % 360;
}
const winkel = (p, q) => {
  const r = Math.PI / 180, h = Math.sin((q.lat - p.lat) * r / 2) ** 2 + Math.cos(p.lat * r) * Math.cos(q.lat * r) * Math.sin((q.lng - p.lng) * r / 2) ** 2;
  return 2 * Math.asin(Math.sqrt(h));
};
function zwischen(t, von = ort.a, nach = ort.b, w = profil.d / ERDRADIUS) { // Großkreis, passend zum Server
  if (w < 1e-9) return [von.lng, von.lat];
  const r = Math.PI / 180, v = ({ lat, lng }) => [Math.cos(lat * r) * Math.cos(lng * r), Math.cos(lat * r) * Math.sin(lng * r), Math.sin(lat * r)];
  const a = v(von), b = v(nach), sa = Math.sin((1 - t) * w), sb = Math.sin(t * w);
  const [x, y, z] = a.map((c, i) => sa * c + sb * b[i]);
  return [Math.atan2(y, x) / r, Math.atan2(z, Math.hypot(x, y)) / r];
}

function zeige() {
  stelle.remove();
  if (!profil) { rechnung = null; $("ergebnis").hidden = true; malStrecke(); return; }
  const r = rechne();
  if (!r) { rechnung = null; $("ergebnis").hidden = true; malStrecke(); return; }
  rechnung = r;
  anleitung();
  const art = r.eng.anteil < 0 ? "blockiert" : r.eng.anteil < 0.6 ? "knapp" : "frei";
  $("ergebnis").className = art;
  $("urteil").textContent = { frei: "Sichtverbindung frei", knapp: "Sicht frei, aber Fresnelzone eingeengt", blockiert: "Keine Sichtverbindung" }[art];
  $("rat").textContent = art === "frei" ? "Mindestens 60 % der 1. Fresnelzone sind überall frei."
    : `Beide Antennen müssten etwa ${zahl(Math.ceil(r.fehlt))} m höher stehen, damit 60 % der Fresnelzone frei sind.`;
  const senk = r.D * r.D / (2 * r.k * ERDRADIUS);
  const neig = (von, nach) => Math.atan((nach - von - senk) / r.D) * 180 / Math.PI;
  const w = [
    ["Entfernung", `${zahl(r.D / 1000, 2)} km`],
    ["Engste Stelle", `${zahl(r.eng.d / 1000, 2)} km ab A, ${r.eng.frei < 0
      ? `ragt ${zahl(-r.eng.frei, 1)} m über die Sichtlinie`
      : `${zahl(r.eng.frei, 1)} m unter der Sichtlinie (${zahl(r.eng.anteil * 100)} % der 1. Fresnelzone)`}`],
    ["A → B", `${zahl(azimut(ort.a, ort.b), 1)}°, Neigung ${zahl(neig(r.za, r.zb), 1)}°`],
    ["B → A", `${zahl(azimut(ort.b, ort.a), 1)}°, Neigung ${zahl(neig(r.zb, r.za), 1)}°`],
    ["Freiraumdämpfung", `${zahl(20 * Math.log10(r.D / 1000) + 20 * Math.log10(r.mhz) + 32.45, 1)} dB`],
    ["Höhenraster", profil.fein >= 0.9995 ? "5 m" : profil.fein ? `5 m auf ${zahl(Math.max(1, Math.floor(profil.fein * 100)))} % der Strecke, sonst 30 m` : "30 m"],
    ["Locator", `${locator(ort.a)} – ${locator(ort.b)}`],
  ];
  $("werte").replaceChildren(...w.map(([t, d]) => {
    const e = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = t; dd.textContent = d; e.append(dt, dd); return e;
  }));
  const neuOffen = $("ergebnis").hidden;
  $("ergebnis").hidden = false;
  $("ergebnis").removeAttribute("aria-busy");
  $("lesen").textContent = "Fahre mit Maus oder Finger über den Schnitt, um die Stelle auf der Karte zu sehen.";
  malSchnitt(); malStrecke();
  karte.resize(); // Das Ergebnisfeld hat die Karte verkleinert.
  const sichtbar = karte.getBounds();
  if (passen || (neuOffen && !(sichtbar.contains(ort.a) && sichtbar.contains(ort.b)))) einpassen();
  passen = false;
}

/* ---------- Feste Punkte und Linkstrecken ---------- */
const punktMit = (id) => netz.punkte.find((p) => p.id === id);
const streckenName = (s) => `${punktMit(s.a)?.name} – ${punktMit(s.b)?.name}`;
const sortiert = (l, name) => [...l].sort((x, y) => name(x).localeCompare(name(y), "de", { numeric: true }));

async function holeNetz() {
  try {
    const r = await fetch("api/netz"), j = await r.json();
    if (!r.ok) return melde(j.fehler, true);
    const neu = JSON.stringify(j);
    if (neu === holeNetz.alt) return;
    holeNetz.alt = neu;
    netz = j;
    zeigeNetz();
  } catch { /* Nächster Versuch folgt beim nächsten Abgleich. */ }
}
function baue(tag, eigenschaften, ...kinder) {
  const e = Object.assign(document.createElement(tag), eigenschaften);
  e.append(...kinder);
  return e;
}
function zeigeNetz() {
  const punkte = sortiert(netz.punkte, (p) => p.name), strecken = sortiert(netz.strecken, streckenName);
  for (const s of ["a", "b"]) {
    if (ort[s]?.punkt && !punktMit(ort[s].punkt)) ort[s].punkt = null;
    $(`w${s}`).replaceChildren(baue("option", { value: "", textContent: "frei gewählt" }), ...punkte.map((p) => baue("option", { value: p.id, textContent: p.name })));
    $(`w${s}`).value = ort[s]?.punkt ?? "";
  }
  const eintrag = (name, klein, zeigen, aendern) => baue("li", {},
    baue("button", { type: "button", className: "name", textContent: name, onclick: zeigen }),
    baue("small", { textContent: klein }),
    baue("button", { type: "button", className: "mehr", textContent: "Ändern", ariaLabel: `${name} ändern`, onclick: aendern }));
  const leer = (t) => baue("li", { className: "leer", textContent: t });
  $("punkte").replaceChildren(...punkte.length ? punkte.map((p) => eintrag(p.name, `${locator(p)}, Antenne ${zahl(p.h)} m${p.notiz ? `, ${p.notiz}` : ""}`,
    () => karte.flyTo({ center: p, zoom: Math.max(karte.getZoom(), 12) }), () => bearbeitePunkt(p))) : [leer("Noch keine Punkte eingetragen.")]);
  $("strecken").replaceChildren(...strecken.length ? strecken.map((s) => eintrag(streckenName(s), `${s.status === "aktiv" ? "in Betrieb" : "geplant"}, ${zahl(s.mhz)} MHz${s.notiz ? `, ${s.notiz}` : ""}`,
    () => zeigeStrecke(s), () => bearbeiteStrecke(s))) : [leer("Noch keine Strecken eingetragen.")]);
  malNetz();
}
function malNetz() {
  if (!karte.getSource("netz-punkte")) return;
  karte.getSource("netz-punkte").setData(sammlung(netz.punkte.map((p) => ({ type: "Feature", properties: { id: p.id, name: p.name }, geometry: { type: "Point", coordinates: [p.lng, p.lat] } }))));
  karte.getSource("netz-strecken").setData(sammlung(netz.strecken.map((s) => {
    const a = punktMit(s.a), b = punktMit(s.b), w = winkel(a, b);
    return linie(Array.from({ length: 17 }, (_, i) => zwischen(i / 16, a, b, w)), { id: s.id, status: s.status });
  })));
}
function nimmPunkt(s, p, zeigen = false) {
  $(`h${s}`).value = p.h;
  setze(s, { ...p, punkt: p.id }, zeigen);
}
function zeigeStrecke(s) {
  $("mhz").value = s.mhz; bandAnzeigen();
  ort.b = null;
  nimmPunkt("a", punktMit(s.a));
  $("ha").value = s.ha; $("hb").value = s.hb;
  setze("b", { ...punktMit(s.b), punkt: s.b }, true);
}

/* ---------- HamnetDB ---------- */
const hamnetMit = (id) => hamnet.punkte.find((p) => p.id === id);
async function holeHamnet() {
  try { hamnet = await fetch("api/hamnet").then((r) => r.json()); } catch { return; }
  if (!hamnet.punkte.length) return;
  $("hamnet").hidden = false;
  $("hamnet-an").checked = localStorage.getItem("hamnet") !== "aus";
  $("hamnet-info").textContent = `${zahl(hamnet.punkte.length)} Standorte, ${zahl(hamnet.strecken.length)} Strecken, Stand ${hamnet.stand.split("-").reverse().join(".")}. Daten: HamnetDB, CC BY-NC-SA 3.0`;
  malHamnet();
}
function malHamnet() {
  if (!karte.getSource("hamnet-punkte")) return;
  const an = $("hamnet-an").checked;
  karte.getSource("hamnet-punkte").setData(sammlung(an ? hamnet.punkte.map((p) => ({ type: "Feature", properties: { id: p.id }, geometry: { type: "Point", coordinates: [p.lng, p.lat] } })) : []));
  karte.getSource("hamnet-strecken").setData(sammlung(an ? hamnet.strecken.map((s) => {
    const a = hamnetMit(s.a), b = hamnetMit(s.b), w = winkel(a, b);
    return linie(Array.from({ length: 9 }, (_, i) => zwischen(i / 8, a, b, w)), { id: s.id });
  }) : []));
}
function nimmHamnet(s, p, zeigen = false) {
  $(`h${s}`).value = p.h ?? 10;
  setze(s, p, zeigen);
}
function zeigeHamnet(s) {
  if (s.mhz) { $("mhz").value = s.mhz; bandAnzeigen(); }
  ort.b = null;
  nimmHamnet("a", hamnetMit(s.a));
  nimmHamnet("b", hamnetMit(s.b), true);
}
$("hamnet-an").addEventListener("change", () => { localStorage.setItem("hamnet", $("hamnet-an").checked ? "an" : "aus"); malHamnet(); });

/* ---------- Eingabemaske ---------- */
let maske = null;
function oeffne(titel, felder, sichern, loeschen) {
  maske = { sichern, loeschen, sicher: false };
  if (netz.passwort) felder.push(["passwort", "Passwort", { type: "password", value: passwort, required: true }]);
  $("m-titel").textContent = titel;
  $("m-felder").replaceChildren(...felder.map(([name, beschriftung, eig]) => {
    const { art = "input", auswahl = [], ...rest } = eig;
    const e = baue(art, { name }, ...auswahl.map(([value, textContent]) => baue("option", { value, textContent })));
    Object.assign(e, rest);
    return baue("label", {}, beschriftung + " ", e);
  }));
  $("m-fehler").textContent = "";
  $("m-weg").hidden = !loeschen;
  $("m-weg").textContent = "Löschen";
  $("dialog").showModal();
}
async function sende(methode, pfad, daten) {
  let r, j;
  try {
    r = await fetch(`api/netz/${pfad}`, { method: methode, headers: { "Content-Type": "application/json", "X-Passwort": encodeURIComponent(passwort) }, body: daten && JSON.stringify(daten) });
    j = await r.json();
  } catch { throw new Error("Der Server antwortet nicht. Bitte noch einmal versuchen."); }
  if (!r.ok) throw new Error(j.fehler);
  return j;
}
async function fuehreAus(tat) {
  const feld = $("maske").elements.passwort;
  if (feld) { passwort = feld.value; sessionStorage.setItem("passwort", passwort); }
  for (const b of ["m-ok", "m-weg"]) $(b).disabled = true;
  $("m-fehler").textContent = "";
  try { await tat(); $("dialog").close(); } catch (e) { $("m-fehler").textContent = e.message; }
  for (const b of ["m-ok", "m-weg"]) $(b).disabled = false;
  await holeNetz();
}
$("maske").addEventListener("submit", (e) => {
  e.preventDefault();
  const w = Object.fromEntries([...new FormData($("maske"))].map(([k, v]) => [k, v.trim()]));
  fuehreAus(() => maske.sichern(w));
});
$("m-zu").onclick = () => $("dialog").close();
$("m-weg").onclick = () => {
  if (!maske.sicher) { maske.sicher = true; $("m-weg").textContent = maske.loeschen.frage; return; }
  fuehreAus(maske.loeschen.tat);
};
const hoeheFeld = (value) => ({ type: "number", min: 0, max: 500, step: "any", required: true, value });
const notizFeld = (value) => ({ art: "textarea", rows: 2, maxLength: 500, value });
function ortAus(t) {
  const p = lies(t);
  if (!p) throw new Error("Die Koordinaten verstehe ich nicht. Beispiele: 50.2320, 8.4580 oder JO40FF.");
  return p;
}
function bearbeitePunkt(p) {
  const vorlage = p ?? { name: "", h: wert(ort.a && !ort.b ? "ha" : "hb") ?? 10, notiz: "" };
  // Ein neuer Punkt übernimmt einen gesetzten Standort, der noch kein fester Punkt ist.
  const frei = p ? null : ["a", "b"].find((s) => ort[s] && !ort[s].punkt);
  if (frei) { vorlage.h = wert(`h${frei}`) ?? 10; vorlage.name = ort[frei].name ?? ""; }
  const zahlStrecken = p ? netz.strecken.filter((s) => s.a === p.id || s.b === p.id).length : 0;
  oeffne(p ? "Punkt ändern" : "Punkt hinzufügen", [
    ["name", "Name", { required: true, maxLength: 40, value: vorlage.name }],
    ["lage", "Koordinaten oder Locator", { required: true, placeholder: "50.2320, 8.4580", value: p ? text(p) : frei ? text(ort[frei]) : "" }],
    ["h", "Antenne über Oberfläche (m)", hoeheFeld(vorlage.h)],
    ["notiz", "Notiz", notizFeld(vorlage.notiz)],
  ], async (w) => {
    const gleich = p && w.lage === text(p); // ungeänderte Lage nicht runden
    const neu = await sende(p ? "PUT" : "POST", p ? `punkte/${p.id}` : "punkte", { ...(gleich ? { lat: p.lat, lng: p.lng } : ortAus(w.lage)), name: w.name, h: +w.h, notiz: w.notiz });
    await holeNetz();
    if (frei) { ort[frei].punkt = neu.id; zeigeNetz(); }
    for (const s of ["a", "b"]) if (p && ort[s]?.punkt === p.id) setze(s, { ...neu, punkt: neu.id });
  }, p && { frage: zahlStrecken ? `Mit ${zahlStrecken} ${zahlStrecken === 1 ? "Strecke" : "Strecken"} löschen?` : "Wirklich löschen?", tat: () => sende("DELETE", `punkte/${p.id}`) });
}
function bearbeiteStrecke(s) {
  const auswahl = sortiert(netz.punkte, (p) => p.name).map((p) => [p.id, p.name]);
  const felder = [], offen = [];
  for (const q of ["a", "b"]) {
    const Q = q.toUpperCase();
    if (!s && ort[q] && !ort[q].punkt) { // Standort ist noch kein fester Punkt: gleich mit anlegen
      offen.push(q);
      felder.push([`n${q}`, `Name für Standort ${Q} (wird als Punkt gespeichert)`, { required: true, maxLength: 40, value: ort[q].name ?? "" }]);
    } else felder.push([q, `Punkt ${Q}`, { art: "select", required: true, auswahl: [["", "Bitte wählen"], ...auswahl], value: s?.[q] ?? ort[q]?.punkt ?? "" }]);
    felder.push([`h${q}`, `Antenne ${Q} über Oberfläche (m)`, hoeheFeld(s?.[`h${q}`] ?? wert(`h${q}`) ?? 10)]);
  }
  felder.push(
    ["mhz", "Frequenz (MHz)", { type: "number", min: 30, max: 100000, step: "any", required: true, value: s?.mhz ?? wert("mhz") ?? 5800 }],
    ["status", "Status", { art: "select", auswahl: [["geplant", "geplant"], ["aktiv", "in Betrieb"]], value: s?.status ?? "geplant" }],
    ["notiz", "Notiz", notizFeld(s?.notiz ?? "")]);
  oeffne(s ? "Strecke ändern" : "Strecke hinzufügen", felder, async (w) => {
    for (const q of offen) {
      // Nach einem Fehler beim zweiten Schritt ist der Punkt schon angelegt.
      if (!ort[q].punkt) ort[q].punkt = (await sende("POST", "punkte", { lat: ort[q].lat, lng: ort[q].lng, name: w[`n${q}`], h: +w[`h${q}`], notiz: "" })).id;
      w[q] = ort[q].punkt;
    }
    const neu = await sende(s ? "PUT" : "POST", s ? `strecken/${s.id}` : "strecken", { a: w.a, b: w.b, ha: +w.ha, hb: +w.hb, mhz: +w.mhz, status: w.status, notiz: w.notiz });
    await holeNetz();
    zeigeStrecke(neu);
  }, s && { frage: "Wirklich löschen?", tat: () => sende("DELETE", `strecken/${s.id}`) });
}
$("punkt-neu").onclick = () => bearbeitePunkt(null);
$("strecke-neu").onclick = $("merken").onclick = () => bearbeiteStrecke(null);
for (const s of ["a", "b"]) $(`w${s}`).addEventListener("change", () => {
  const p = punktMit($(`w${s}`).value);
  if (p) nimmPunkt(s, p, true); else if (ort[s]) ort[s].punkt = null;
});

function malStrecke() {
  let f = [];
  if (rechnung) {
    const p = rechnung.p, n = p.length - 1;
    for (let i = 0; i < n;) { // gleiche Abschnitte zusammenfassen
      const s = Math.max(p[i].s, p[i + 1].s), c = [zwischen(i / n)];
      while (i < n && Math.max(p[i].s, p[i + 1].s) === s) c.push(zwischen(++i / n));
      f.push(linie(c, { s }));
    }
  } else if (ort.a && ort.b) f = [linie([[ort.a.lng, ort.a.lat], [ort.b.lng, ort.b.lat]], { s: -1 })];
  geladen.then(() => karte.getSource("strecke").setData(sammlung(f)));
}

function malSchnitt() {
  const { p, D } = rechnung, B = Math.max(300, $("schnitt").clientWidth), H = 220, L = 58, R = 12, O = 10, U = 24;
  let lo = Infinity, hi = -Infinity;
  for (const q of p) { lo = Math.min(lo, q.boden); hi = Math.max(hi, q.boden, q.sicht + q.f1); }
  const rand = Math.max(5, (hi - lo) * 0.06); lo -= rand; hi += rand;
  const X = (d) => L + d / D * (B - L - R), Y = (z) => H - U - (z - lo) / (hi - lo) * (H - O - U);
  const pkt = (l, g) => l.map((q) => `${X(q.d).toFixed(1)},${Y(g(q)).toFixed(1)}`).join(" ");
  const stufe = (spanne, ziel) => { const e = 10 ** Math.floor(Math.log10(spanne / ziel)); return [1, 2, 5, 10].map((m) => m * e).find((s) => spanne / s <= ziel); };
  let s = "";
  const sy = stufe(hi - lo, 5), sx = stufe(D / 1000, B < 600 ? 5 : 10);
  for (let z = Math.ceil(lo / sy) * sy; z < hi; z += sy) s += `<line x1="${L}" x2="${B - R}" y1="${Y(z)}" y2="${Y(z)}" stroke="#e2e6ec"/><text x="${L - 6}" y="${Y(z) + 4}" text-anchor="end">${zahl(z, sy < 1 ? 1 : 0)} m</text>`;
  for (let i = 0; i * sx <= D / 1000 + 1e-9; i++) s += `<text x="${X(i * sx * 1000)}" y="${H - 6}" text-anchor="middle">${zahl(i * sx, sx < 1 ? 1 : 0)}${i ? "" : " km"}</text>`;
  s += `<polygon points="${X(0)},${H - U} ${pkt(p, (q) => q.boden)} ${X(D)},${H - U}" fill="#c3d1b0" stroke="#55703a" stroke-width="1.5"/>`;
  s += `<polygon points="${pkt(p, (q) => q.sicht + q.f1)} ${pkt([...p].reverse(), (q) => q.sicht - q.f1)}" fill="#3b82f6" fill-opacity=".28"/>`;
  s += `<line x1="${X(0)}" y1="${Y(p[0].sicht)}" x2="${X(D)}" y2="${Y(p.at(-1).sicht)}" stroke="#1d4ed8" stroke-width="2"/>`;
  for (const [q, f] of [[p[0], "#1d4ed8"], [p.at(-1), "#7c2d92"]]) s += `<line x1="${X(q.d)}" x2="${X(q.d)}" y1="${Y(q.boden)}" y2="${Y(q.sicht)}" stroke="${f}" stroke-width="4"/>`;
  const e = rechnung.eng;
  s += `<line x1="${X(e.d)}" x2="${X(e.d)}" y1="${Y(e.boden)}" y2="${Y(e.sicht)}" stroke="${e.s === 2 ? "#d92d20" : e.s === 1 ? "#b45309" : "#17703a"}" stroke-width="2" stroke-dasharray="4 3"/>`;
  s += `<line id="zeiger" y1="${O}" y2="${H - U}" stroke="#1c2430" visibility="hidden"/>`;
  $("schnitt").innerHTML = `<svg viewBox="0 0 ${B} ${H}" role="img" aria-label="Geländeschnitt von A nach B" font-size="12" fill="#4a5564">${s}</svg>`;
  const svg = $("schnitt").firstChild;
  svg.onpointermove = svg.onpointerdown = (ev) => {
    const b = svg.getBoundingClientRect(), t = ((ev.clientX - b.left) / b.width * B - L) / (B - L - R);
    const i = Math.round(Math.min(1, Math.max(0, t)) * (p.length - 1)), q = p[i], z = svg.querySelector("#zeiger");
    z.setAttribute("x1", X(q.d)); z.setAttribute("x2", X(q.d)); z.setAttribute("visibility", "visible");
    stelle.setLngLat(zwischen(i / (p.length - 1))).addTo(karte);
    $("lesen").textContent = `${zahl(q.d / 1000, 2)} km ab A: Oberfläche ${zahl(q.h)} m ü. NN, ${zahl(Math.abs(q.frei), 1)} m ${q.frei < 0 ? "über" : "unter"} der Sichtlinie, 1. Fresnelzone ${zahl(q.f1, 1)} m`;
  };
}

/* ---------- Eingaben und Adresse ---------- */
function merke() {
  const q = new URLSearchParams();
  for (const s of ["a", "b"]) if (ort[s]) q.set(s, `${ort[s].lat.toFixed(5)},${ort[s].lng.toFixed(5)}`);
  for (const i of ["ha", "hb", "mhz", "k"]) q.set(i, $(i).value);
  history.replaceState(null, "", "#" + q);
}
function bandAnzeigen() { const o = [...$("band").options].find((x) => x.value === $("mhz").value); $("band").value = o ? o.value : ""; }
for (const i of ["ha", "hb", "mhz", "k"]) $(i).addEventListener("input", () => { bandAnzeigen(); if (profil) zeige(); merke(); });
$("band").addEventListener("change", () => { if ($("band").value) { $("mhz").value = $("band").value; if (profil) zeige(); merke(); } else $("mhz").focus(); });
$("bedienung").addEventListener("submit", (e) => e.preventDefault());
$("tausch").onclick = () => {
  if (!ort.a || !ort.b) return;
  [ort.a, ort.b] = [ort.b, ort.a];
  [$("ha").value, $("hb").value] = [$("hb").value, $("ha").value];
  for (const s of ["a", "b"]) { marken[s].setLngLat(ort[s]); $(`p${s}`).value = text(ort[s]); $(`w${s}`).value = ort[s].punkt ?? ""; }
  lade(); merke();
};
$("neu").onclick = () => {
  anfrage++; profil = null;
  for (const s of ["a", "b"]) { ort[s] = null; marken[s].remove(); $(`p${s}`).value = ""; $(`w${s}`).value = ""; }
  zeige(); anleitung(); merke();
};
let breite = 0;
new ResizeObserver(() => { const b = $("schnitt").clientWidth; if (rechnung && b && b !== breite) { breite = b; malSchnitt(); } }).observe($("schnitt"));

await Promise.all([holeNetz(), holeHamnet()]);
// Änderungen anderer Benutzer übernehmen, aber nie während einer Eingabe.
setInterval(() => { if (!document.hidden && !$("dialog").open) holeNetz(); }, 30000);

const start = new URLSearchParams(location.hash.slice(1));
for (const i of ["ha", "hb", "mhz", "k"]) if (start.has(i)) $(i).value = start.get(i);
bandAnzeigen(); anleitung();
for (const s of ["a", "b"]) { const p = start.has(s) && lies(start.get(s)); if (p) setze(s, p, true); }
