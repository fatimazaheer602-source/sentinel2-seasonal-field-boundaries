/* Leaflet front end. Plain JavaScript (ES5), no build step. Everything shown comes from the API; nothing is recomputed.
   The one exception is picking example tiles: sorting tiles by the F1 the API already returned is selection, not
   recomputation (spec demo-ui-redesign 9.2). */
(function () {
  "use strict";
  var cfg = JSON.parse(document.getElementById("page-config").textContent);
  var unlabelledMode = cfg.mode === "unlabelled";
  var KIND = cfg.runKind;                       // val | test | at-test | unlabelled | block | synthetic
  var IS_BLOCK = KIND === "block";
  var HAS_REFS = !(KIND === "unlabelled" || IS_BLOCK);
  var IS_AT = KIND === "at-test";
  var SCORED = KIND === "val" || KIND === "test" || KIND === "at-test";

  /* Esri World Imagery attribution: the copyrightText of the service, copied from
     https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer?f=json. */
  var ESRI_ATTR = "Source: Esri, Vantor, Earthstar Geographics, and the GIS User Community";
  var ESRI_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
  var OSM_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  var OSM_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
  /* National aerial photo basemaps, key-free WMTS/XYZ endpoints; sources and licences in static/fieldmap/vendor/BASEMAPS.txt. */
  var IGN_URL = "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}";
  var IGN_ATTR = '&copy; <a href="https://www.ign.fr/">IGN</a> aerial photographs (Licence Ouverte)';
  var BMAT_URL = "https://mapsneu.wien.gv.at/basemap/bmaporthofoto30cm/normal/google3857/{z}/{y}/{x}.jpeg";
  var BMAT_ATTR = 'Datenquelle: <a href="https://basemap.at/">basemap.at</a> (CC BY 4.0)';
  var PALETTE = ["#338CED", "#E76624", "#00A888", "#D28E05", "#E24D8B", "#9887EF", "#EB6263", "#00A6C8"];
  var RESULT = { yes: "#3B8FE8", no: "#DE8100" };
  var VIRIDIS = ["#440154", "#472d7b", "#3b528b", "#2c728e", "#21918c", "#28ae80", "#5ec962", "#addc30", "#fde725"];
  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

  var LABELS = {
    A6: ["Six months (A6, our method)", "Six months (A6)"],
    A1: ["One month (A1, the single month selected on validation (July))", "One month (A1)"],
    Amean: ["Six-month average (Amean)", "Six-month average (Amean)"],
    C6: ["Edge baseline (C6, CEWS-inspired re-implementation)", "Edge baseline (C6)"],
    E1: ["Edge baseline on one month (E1)", "E1"],
    KM: ["Per-pixel k-means (KM)", "KM"],
    GMM: ["Per-pixel Gaussian mixture (GMM)", "GMM"],
    B: ["Boundary-first watershed (B)", "B"],
    SKW: ["scikit-learn Ward (SKW)", "SKW"],
    FG: ["Regular grid floor (FG)", "FG"],
    FS: ["Superpixels, not merged (FS)", "FS"],
    "A6-px": ["A6-px (pixel-level Ward, designed after the French test read)", "A6-px"],
    C6x: ["C6x (edge baseline variant, designed after the French test read)", "C6x"]
  };
  var A1_L = "One month (A1, the single month selected on validation (April))";
  var SUFFIX = { "-LF": "settings chosen without labels", "@base": "base settings", "^T": "French settings", "^L": "Austrian settings" };
  var REF_LONG = "Real fields (farmer declarations)", REF_SHORT = "Real fields", NONE_LONG = "Image only";

  function esc(v) {
    return String(v === null || v === undefined ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function hex(h) { return [1, 3, 5].map(function (i) { return parseInt(h.substr(i, 2), 16); }); }
  function viridis(t) {
    t = Math.max(0, Math.min(1, t));
    var x = t * (VIRIDIS.length - 1), i = Math.min(VIRIDIS.length - 2, Math.floor(x)), f = x - i;
    var a = hex(VIRIDIS[i]), b = hex(VIRIDIS[i + 1]);
    return "rgb(" + a.map(function (v, k) { return Math.round(v + (b[k] - v) * f); }).join(",") + ")";
  }
  function fmt(v, d) { return v === null || v === undefined ? "n/a" : (typeof v === "number" ? v.toFixed(d === undefined ? 3 : d) : String(v)); }
  function el(id) { return document.getElementById(id); }
  function getJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) { throw new Error(url + " " + r.status); } return r.json(); });
  }
  function fnv1a(str) {
    var h = 0x811c9dc5;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = (h + ((h << 1) + (h << 4) + (h << 7) + (h << 8) + (h << 24))) >>> 0;
    }
    return h >>> 0;
  }
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function lsGet(k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { window.localStorage.setItem(k, v); } catch (e) { /* private window */ } }

  /* ---------------- state */
  var state = {
    mode: "one", fillMode: "outline", left: "none", right: cfg.defaultArm, settings: "T", colourBy: "identity", fill: 0.45,
    sel: null, open: [], cache: {}, chips: null, month: 0, gen: 0, sideGen: { left: 0, right: 0 },
    drawn: { left: [], right: [] }, images: [], seams: [], bounds: null, frame: null, base: null, pending: null, curBounds: null
  };

  /* ---------------- method names */
  function parseCode(code) {
    var suffixes = [], base = code, m;
    if ((m = /\^([TL])$/.exec(base))) { suffixes.unshift("^" + m[1]); base = base.slice(0, -2); }
    if (/@base$/.test(base)) { suffixes.unshift("@base"); base = base.slice(0, -5); }
    if (/-LF$/.test(base)) { suffixes.unshift("-LF"); base = base.slice(0, -3); }
    return { base: base, suffixes: suffixes };
  }
  function armLabel(code, long) {
    if (code === "ref") { return long ? REF_LONG : REF_SHORT; }
    if (code === "none") { return NONE_LONG; }
    var p = LABELS[code] ? { base: code, suffixes: [] } : parseCode(code);
    var entry = LABELS[p.base];
    if (!entry) { return code; }
    if (!long) { return entry[1]; }
    var text = entry[0];
    if (p.base === "A1" && p.suffixes.indexOf("^L") >= 0) { text = A1_L; }
    var extra = p.suffixes.map(function (s) { return SUFFIX[s]; }).join(", ");
    if (!extra) { return text; }
    return /\)$/.test(text) ? text.slice(0, -1) + ", " + extra + ")" : text + " (" + extra + ")";
  }
  function isArm(code) { return code !== "ref" && code !== "none" && !!code; }
  function withSettings(base) { return IS_AT ? base + "^" + state.settings : base; }
  function defaultCompareArm() { return IS_AT ? "A6^" + state.settings : (cfg.defaultArm || "A6"); }

  /* ---------------- map, panes, basemaps */
  var MAP_OPTS = { zoomControl: false, preferCanvas: false, zoomSnap: 0.25, zoomDelta: 0.5 };
  var map = L.map("map", MAP_OPTS);
  var map2 = null;            // created lazily when side-by-side opens
  var PANES = [["imagery", 350], ["left", 450], ["right", 455], ["seams", 470], ["index", 640]];
  function makePanes(m) { PANES.forEach(function (p) { m.createPane(p[0]).style.zIndex = p[1]; }); }
  function mapFor(side) { return side === "left" ? map2 : map; }
  if (window.ResizeObserver) { new ResizeObserver(function () { map.invalidateSize({ pan: false }); }).observe(el("map")); }
  window.addEventListener("load", function () { map.invalidateSize({ pan: false }); });
  function fadeLegendUnder(popup) {
    var pr = popup && popup.getElement ? popup.getElement().getBoundingClientRect() : null;
    var lg = document.querySelector(".legend");
    if (lg) {
      var lr = lg.getBoundingClientRect();
      lg.classList.toggle("under-popup", !!(pr && lr.left < pr.right && lr.right > pr.left && lr.top < pr.bottom && lr.bottom > pr.top));
    }
  }
  map.on("popupopen", function (e) { map.getContainer().classList.add("popup-open"); fadeLegendUnder(e.popup); map.once("moveend", function () { if (e.popup.isOpen()) { fadeLegendUnder(e.popup); } }); });
  map.on("popupclose", function () {
    map.getContainer().classList.remove("popup-open");
    var lg = document.querySelector(".legend"); if (lg) { lg.classList.remove("under-popup"); }
  });
  map.setView([46.6, 2.5], 5);
  makePanes(map);

  /* Basemaps. A tile layer cannot sit on two maps, so each basemap is described once and built once per map. */
  var BASE_DEFS = [];
  function addBase(key, name, url, opts, note) { BASE_DEFS.push({ key: key, name: name, url: url, opts: opts, note: note }); }
  /* National aerial photos: key-free WMTS/XYZ endpoints; sources and licences in static/fieldmap/vendor/BASEMAPS.txt.
     Both are present-day mosaics, not 2019. */
  var regionNow = (cfg.runId || "").indexOf("block-") === 0 ? (/^block-([a-z]+)-/.exec(cfg.runId) || [])[1] : null;
  var natKey = null;
  if (KIND === "val" || KIND === "test" || regionNow === "fr") {
    natKey = "nat";
    addBase("nat", "France aerial photo (IGN, recent)", IGN_URL, { maxZoom: 19, maxNativeZoom: 19, minZoom: 6, bounds: [[41.0, -5.6], [51.3, 9.8]], attribution: IGN_ATTR }, "Background: IGN aerial photo, recent, not 2019");
  } else if (KIND === "at-test" || regionNow === "at") {
    natKey = "nat";
    addBase("nat", "Austria aerial photo (basemap.at, recent)", BMAT_URL, { maxZoom: 19, maxNativeZoom: 19, minZoom: 6, bounds: [[46.3, 9.4], [49.1, 17.3]], attribution: BMAT_ATTR }, "Background: basemap.at aerial photo, recent, not 2019");
  }
  addBase("esri", "Satellite (Esri, present-day)", ESRI_URL, { maxZoom: 19, maxNativeZoom: 18, attribution: ESRI_ATTR }, "Background: Esri satellite photo, recent, not 2019");
  addBase("osm", "Street map (OpenStreetMap)", OSM_URL, { maxZoom: 19, attribution: OSM_ATTR }, "Background: street map");
  addBase("none", "No basemap", null, null, "No background");
  /* A national aerial layer sits on top of Esri World Imagery, so gaps outside its coverage show Esri, not dark. */
  function buildBase(def) {
    if (!def.url) { return L.layerGroup(); }
    var t = L.tileLayer(def.url, def.opts);
    if (def.key !== "nat") { return t; }
    var g = L.layerGroup([L.tileLayer(ESRI_URL, { maxZoom: 19, maxNativeZoom: 18, attribution: ESRI_ATTR }), t]);
    g._tile = t;
    return g;
  }
  var bases = {}, baseLayers = {}, baseKeyOf = {};   // name -> layer (map), key -> layer (map), stamp -> key
  BASE_DEFS.forEach(function (d) { var l = buildBase(d); bases[d.name] = l; baseLayers[d.key] = l; baseKeyOf[L.stamp(l)] = d.key; });
  function baseDef(key) { return BASE_DEFS.filter(function (d) { return d.key === key; })[0]; }
  state.base = natKey || "esri";
  baseLayers[state.base].addTo(map);
  function setNote(key) {
    var note = el("basemap-note"), d = baseDef(key);
    note.textContent = d ? d.note : "";
    note.hidden = !d;
  }
  setNote(state.base);
  /* Offline fallback: if the aerial tiles keep failing and none has loaded, switch the 10 m overlay on. */
  var tileFail = 0, tileOk = 0, offlineNote = false;
  function autoSat() {
    var t = el("sat-toggle");
    if (!offlineNote || !t || t.checked || t.disabled) { return; }
    t.checked = true; t.dispatchEvent(new Event("change"));
    var note = el("basemap-note"); note.textContent = "Offline: aerial photo unavailable, showing the 10 m satellite image instead"; note.hidden = false;
  }
  BASE_DEFS.forEach(function (d) {
    var l = baseLayers[d.key]._tile || baseLayers[d.key];
    if (!d.url) { return; }
    l.on("tileload", function () { tileOk++; });
    l.on("tileerror", function () { tileFail++; if (tileFail >= 6 && tileOk === 0 && !offlineNote) { offlineNote = true; autoSat(); } });
  });
  var base2 = null;
  function syncBase2() {
    if (!map2) { return; }
    if (base2) { map2.removeLayer(base2); base2 = null; }
    var d = baseDef(state.base);
    if (d && d.url) { base2 = buildBase(d).addTo(map2); if (base2.bringToBack) { base2.bringToBack(); } else { base2.eachLayer(function (x) { x.bringToBack(); }); } }
  }
  var layersCtl = L.control.layers(bases, null, { position: "topright", collapsed: true }).addTo(map);
  /* Open on click or Enter only: drop Leaflet's hover expansion. The map click handler still collapses it. */
  L.DomEvent.off(layersCtl.getContainer(), { mouseenter: layersCtl._expandSafely, mouseleave: layersCtl.collapse }, layersCtl);
  L.control.zoom({ position: "topright" }).addTo(map);
  map.on("baselayerchange", function (e) {
    state.base = baseKeyOf[L.stamp(e.layer)] || state.base;
    setNote(state.base); syncBase2();
  });

  /* ---------------- side by side: second map, linked views, shared cursor */
  var syncing = false;
  function linkViews(src, dst) {
    function go() {
      if (syncing || !dst) { return; }
      syncing = true;
      dst.setView(src.getCenter(), src.getZoom(), { animate: false });
      syncing = false;
    }
    src.on("move", go); src.on("zoomend", go);
  }
  var cursors = { map: null, map2: null };
  function cursorOn(target, key, latlng) {
    if (!target) { return; }
    if (!cursors[key]) { cursors[key] = L.circleMarker(latlng, { radius: 7, color: "#fff", weight: 2, fillColor: "#E6007E", fillOpacity: 1, interactive: false, pane: "index" }); }
    cursors[key].setLatLng(latlng);
    if (!target.hasLayer(cursors[key])) { cursors[key].addTo(target); }
  }
  function cursorOff(target, key) { if (target && cursors[key] && target.hasLayer(cursors[key])) { target.removeLayer(cursors[key]); } }
  function wireCursor(src, dst, dstKey) {
    src.on("mousemove", function (e) { if (state.mode === "side") { cursorOn(dst, dstKey, e.latlng); } });
    src.on("mouseout", function () { cursorOff(dst, dstKey); });
  }
  function ensureMap2() {
    if (map2) { return map2; }
    map2 = L.map("map2", { zoomControl: false, attributionControl: false, preferCanvas: false, zoomSnap: 0.25, zoomDelta: 0.5 });
    makePanes(map2);
    map2.setView(map.getCenter(), map.getZoom(), { animate: false });
    syncBase2();
    linkViews(map, map2); linkViews(map2, map);
    wireCursor(map, map2, "map2"); wireCursor(map2, map, "map");
    if (window.ResizeObserver) { new ResizeObserver(function () { map2.invalidateSize({ pan: false }); }).observe(el("map2")); }
    return map2;
  }

/* ---------------- layer lookup */
  function layerIn(detail, kind, arm) {
    var ls = (detail && detail.layers) || [];
    for (var i = 0; i < ls.length; i++) {
      if (ls[i].kind === kind && (arm === undefined || ls[i].arm === arm)) { return ls[i]; }
    }
    return null;
  }
  function layerOf(kind, arm) {
    for (var i = 0; i < state.open.length; i++) { var l = layerIn(state.open[i], kind, arm); if (l) { return l; } }
    return null;
  }
  function sideLayer(detail, code) { return code === "ref" ? layerIn(detail, "ref") : (isArm(code) ? layerIn(detail, "pred", code) : null); }
  function codeExists(code) {
    if (code === "none") { return true; }
    return code === "ref" ? !!layerOf("ref") : !!layerOf("pred", code);
  }
  function ndviLayers() {
    var d = state.open[0];
    return ((d && d.layers) || []).filter(function (l) { return l.kind === "ndvi"; }).sort(function (a, b) { return a.month < b.month ? -1 : 1; });
  }

  /* ---------------- option matrix (spec 10) */
  function mainOptions() {
    var bs;
    if (KIND === "unlabelled" || IS_BLOCK) { bs = ["A6", "C6"]; }
    else if (KIND === "synthetic") { bs = ["A6"]; }
    else { bs = ["A6", "A1", "C6", "Amean"]; }
    var out = [];
    if (HAS_REFS) { out.push("ref"); }
    bs.forEach(function (b) { out.push(withSettings(b)); });
    out.push("none");
    return out;
  }
  function sideOptions() {
    var opts = mainOptions();
    [state.left, state.right].forEach(function (c) { if (opts.indexOf(c) < 0 && isArm(c)) { opts.push(c); } });
    return state.open.length ? opts.filter(codeExists) : opts;
  }
  function presetList() {
    var list = [];
    function add(label, l, r) { if (codeExists(l) && codeExists(r)) { list.push({ label: label, left: l, right: r }); } }
    add("Photo vs our fields", "none", withSettings("A6"));
    add("Our method vs edge baseline (CEWS-inspired)", withSettings("C6"), withSettings("A6"));
    add("One month vs six months", withSettings("A1"), withSettings("A6"));
    return list;
  }
  function defaultSides() {
    var r = defaultCompareArm();
    if (!codeExists(r)) { r = cfg.defaultArm || "none"; }
    return { left: "none", right: r };
  }

  /* ---------------- styles */
  function weight() { return map.getZoom() >= 15 ? 1.4 : 1; }
  function outlineWeight() { var z = map.getZoom(); return z <= 12 ? 0.6 : z <= 13 ? 0.9 : z < 16 ? 2 : 3; }
  function outlineOpacity() { var z = map.getZoom(); return z <= 12 ? 0.55 : z <= 13 ? 0.8 : 1; }
  function syncHalo() {
    var low = map.getZoom() <= 13;
    Array.prototype.forEach.call(document.querySelectorAll(".map-wrap"), function (w) { w.classList.toggle("cmp-lowzoom", low); });
  }
  var OUTLINE = "#FFE600", OUTLINE_REF = "#4DD0FF";
  function otherArm(side) {
    var o = side === "left" ? state.right : state.left;
    return isArm(o) ? o : defaultCompareArm();
  }
  function resultFill() { return 0.55 + state.fill * (0.35 / 0.85); }
  function styleFor(f, side, tile) {
    var p = f.properties, isRef = p.field_id !== undefined && p.field_id !== null;
    if (state.fillMode === "outline") {
      return { pane: side, color: state[side] === "ref" ? OUTLINE_REF : OUTLINE, opacity: outlineOpacity(), weight: outlineWeight(), fill: true, fillOpacity: 0, dashArray: null };
    }
    var base = { pane: side, color: "#FFFFFF", opacity: 0.9, weight: weight(), fill: true, fillOpacity: state.fill, dashArray: null };
    if (state.colourBy === "result" && HAS_REFS) {
      base.fillOpacity = resultFill();
      var st = isRef ? ((p.per_arm && p.per_arm[otherArm(side)]) || {}).status : p.status;
      if (st === "TP") { base.fillColor = RESULT.yes; }
      else if (st === "FP" || st === "FN") { base.fillColor = RESULT.no; }
      else {
        base.fill = false;
        base.dashArray = st === "void" && !isRef ? "2 3" : "6 4";
      }
      if (!isRef && p.under_seg) { base.color = "#000000"; base.weight = 3; base.dashArray = "8 5"; base.opacity = 1; }
      return base;
    }
    base.fillColor = PALETTE[fnv1a(tile + ":" + (isRef ? p.field_id : p.label)) % 8];
    if (imageKind() === "ndvi") { base.fillOpacity = Math.min(state.fill, 0.12); }
    return base;
  }

  /* ---------------- popups */
  function sparkline(vals) {
    if (!vals || vals.length < 2 || vals.some(function (v) { return v === null; })) { return ""; }
    var w = 170, h = 52, pl = 22, pr = 6, pt = 6, pb = 14, lo = -0.2, hi = 1.0;
    var xs = function (i) { return pl + (w - pl - pr) * i / (vals.length - 1); };
    var ys = function (v) { return pt + (h - pt - pb) * (1 - (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)); };
    var pts = vals.map(function (v, i) { return xs(i).toFixed(1) + "," + ys(v).toFixed(1); }).join(" ");
    var months = ["M", "A", "M", "J", "J", "A"];
    var lab = vals.map(function (v, i) { return '<text x="' + xs(i).toFixed(1) + '" y="' + (h - 3) + '" font-size="9" text-anchor="middle" fill="#5F6D65">' + months[i] + "</text>"; }).join("");
    return '<div class="spark-cap">Greenness through the season</div><svg class="spark" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="Greenness, March to August 2019">' +
      '<line x1="' + pl + '" x2="' + (w - pr) + '" y1="' + ys(0).toFixed(1) + '" y2="' + ys(0).toFixed(1) + '" stroke="#D6DCD3"/>' +
      '<text x="2" y="' + (ys(1) + 3).toFixed(1) + '" font-size="9" fill="#5F6D65">1</text><text x="2" y="' + (ys(0) + 3).toFixed(1) + '" font-size="9" fill="#5F6D65">0</text>' +
      '<polyline points="' + pts + '" fill="none" stroke="#16261F" stroke-width="1.8"/>' + lab + "</svg>";
  }
  function popupHtml(title, rows, tech, vals, chart) {
    return "<h4>" + esc(title) + "</h4><table>" + rows.map(function (r) { return "<tr><td>" + esc(r[0]) + "</td><td>" + esc(r[1]) + "</td></tr>"; }).join("") +
      '</table><p class="tech">' + esc(tech) + "</p>" + (chart || sparkline(vals));
  }
  var SIZE_GLOSS = { XS: "under 0.5 ha", S: "0.5–2 ha", M: "2–10 ha", L: "10 ha or more" };
  function predPopup(p, side, tile) {
    var arm = p.arm || state[side];
    var title = "Field found by " + armLabel(arm, false) + (IS_BLOCK ? " on tile " + tile : "");
    var check;
    if (p.status === "TP") { check = "Yes, found: overlaps declared field " + fmt(p.matched_ref) + " by " + fmt(p.iou, 3) + " (more than 0.5 needed)"; }
    else if (p.status === "FP") { check = "No declared field overlaps it by more than half"; }
    else if (p.status === "void") { check = "Mostly outside declared farmland; not counted in the main score"; }
    else if (p.status === "frame") { check = "Touches the tile edge; not scored"; }
    else { check = "No declared fields here, so it cannot be checked"; }
    var rows = [["Size", fmt(p.area_ha, 2) + " ha"], ["Checked against declared fields", check]];
    if (p.under_seg) { rows.push(["Note", "Covers 2 or more declared fields (merged)"]); }
    return popupHtml(title, rows, "Technical: segment " + (p.label === null || p.label === undefined ? "n/a" : p.label) + ", method " + arm + ", status " + fmt(p.status), p.ndvi_mean, bandChart(p.ndvi_mean, tile, arm));
  }
  function refPopup(p, side, tile) {
    var arm = otherArm(side), a = (p.per_arm && p.per_arm[arm]) || null;
    var found;
    if (a && a.status === "TP") { found = "Yes: best overlap " + fmt(a.iou_best, 3); }
    else if (a && a.status === "FN") { found = "No: best overlap " + fmt(a.iou_best, 3) + " (more than 0.5 needed)"; }
    else if (a && a.status === "frame") { found = "Not scored: touches the tile edge"; }
    else { found = "Not scored for this method"; }
    var gloss = SIZE_GLOSS[p.size_bin] ? " (" + p.size_bin + ", " + SIZE_GLOSS[p.size_bin] + ")" : (p.size_bin ? " (" + p.size_bin + ")" : "");
    var rows = [["Size", fmt(p.area_ha, 2) + " ha" + gloss], ["Found by " + armLabel(arm, false) + "?", found]];
    var title = "Declared field (farmer declaration)" + (IS_BLOCK ? " on tile " + tile : "");
    return popupHtml(title, rows, "Technical: field " + esc(String(p.field_id)) + ", os_r " + fmt(a && a.os_r, 4) + ", us_r " + fmt(a && a.us_r, 4), p.ndvi_mean);
  }

  /* ---------------- insight charts (Part B). Sizes and seasons come from viz/runs/<run>.json (image-derived, built offline);
     the strip plot uses the per-tile scores the page already holds. Nothing is scored or recomputed here. */
  var VK = window.VK;
  var viz = { state: cfg.vizUrl && VK ? "loading" : "none", data: null, regions: null, regionsState: cfg.regionsUrl && VK ? "loading" : "none" };
  var CLS_FILL = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e", "url(#vz-hatch)"];
  var CLS_NAME = ["XS", "S", "M", "L"];
  var CLS_TIP = ["under 0.5 ha", "of 0.5–2 ha", "of 2–10 ha", "of 10 ha or more", "cut by the tile edge"];
  var MON3 = ["Mar", "Apr", "May", "Jun", "Jul", "Aug"];
  var MON_LONG = ["March", "April", "May", "June", "July", "August"];
  var STALE_NOTE = "Charts were built for an older export of this region; not shown.";
  var SEL_LINE = "Selection numbers, not results: settings were chosen on these tiles.";
  var TEST_LINE = "Test results, scored once.";
  var INK = "#16261F", GREY = "#9AA59E";

  /* Row label that says which settings (French T or Austrian L) an Austria test number belongs to. */
  function armLabelS(code) {
    var l = armLabel(code, false), m = /\^([TL])$/.exec(String(code));
    if (!IS_AT || !m) { return l; }
    var w = m[1] === "T" ? "French settings" : "Austrian settings";
    return /\)$/.test(l) ? l.slice(0, -1) + ", " + w + ")" : l + " (" + w + ")";
  }
  function shortArm(code) { return String(code).replace(/\^[TL]$/, ""); }
  function pct(v) { return (v * 100).toFixed(v < 0.1 ? 1 : 0) + "%"; }
  function plural(n, w) { return VK.thousands(n) + " " + w + (n === 1 ? "" : "s"); }
  function noteEl(text) { var p = document.createElement("p"); p.className = "muted"; p.textContent = text; return p; }
  function div(cls, text) { var d = document.createElement("div"); if (cls) { d.className = cls; } if (text !== undefined) { d.textContent = text; } return d; }
  function para(cls, text) { var d = document.createElement("p"); d.className = cls; d.textContent = text; return d; }

  function vizEntry(arm) {
    if (viz.state !== "ok" || !state.open.length) { return null; }
    if (IS_BLOCK) { return (viz.data.block || {})[arm] || null; }
    var t = viz.data.tiles[state.open[0].file_id];
    return (t && t[arm]) || null;
  }
  function swatchLegend() {
    var d = div("dr-legend");
    d.innerHTML = [0, 1, 2, 3].map(function (k) {
      return '<span class="dl"><i style="background:' + CLS_FILL[k] + '"></i>' + CLS_NAME[k] + " " + (k === 0 ? "&lt; 0.5 ha" : k === 3 ? "≥ 10 ha" : ["", "0.5–2", "2–10"][k]) + "</span>";
    }).join("") + '<span class="dl"><i class="hatch"></i>hatched: cut by the tile edge</span>';
    return d;
  }
  /* One 100% segmented bar: area share per size class, 2 px gaps, hatched for segments cut by the tile edge. */
  function segBar(entry, armCode, scope, label) {
    var W = 300, H = 14, gap = 2, parts = [], x = 0;
    entry.area_share.forEach(function (s, k) { if (s > 0) { parts.push(k); } });
    var avail = W - gap * Math.max(0, parts.length - 1);
    var s = VK.svg("svg", { viewBox: "0 0 " + W + " " + H, "class": "viz-svg dr-bar", role: "group", "aria-label": label + ": share of the " + scope + "'s area by segment size" });
    parts.forEach(function (k) {
      var w = Math.max(avail * entry.area_share[k], 0.6);
      var r = VK.svg("rect", { x: x.toFixed(1), y: 0, width: w.toFixed(1), height: H, rx: 2, fill: CLS_FILL[k] }, s);
      if (k === 4) { r.setAttribute("stroke", GREY); r.setAttribute("stroke-width", "0.6"); }
      if (w >= 5) {
        VK.tip(r, label + ": " + pct(entry.area_share[k]) + (scope === "tile" ? " of the tile's area" : " of the area") + " in segments " + CLS_TIP[k] + (entry.count ? " (" + plural(entry.count[k], "segment") + ")" : ""));
      }
      x += w + gap;
    });
    return s;
  }
  function awmText(entry) {
    return plural(entry.n, "segment") + " · " + (entry.awm_ha === null || entry.awm_ha === undefined ? "all segments touch the tile edge" : "half the inner area in segments ≥ " + entry.awm_ha.toFixed(1) + " ha");
  }
  function drawnArms() {
    var list = [];
    function add(c) { if (isArm(c) && list.indexOf(c) < 0 && vizEntry(c)) { list.push(c); } }
    add(state.right);
    if (state.mode === "side") { add(state.left); }
    ["A6", "A1", "C6"].forEach(function (b) { add(withSettings(b)); });
    return list.slice(0, 4);
  }
  function vizNote(box) {
    if (viz.state === "stale") { box.appendChild(noteEl(STALE_NOTE)); return true; }
    if (viz.state === "loading") { box.appendChild(noteEl("Loading the size charts.")); return true; }
    if (viz.state !== "ok") { box.appendChild(noteEl("Size charts are not built for this export.")); return true; }
    return false;
  }
  function renderDrawn() {
    var sec = el("sec-drawn"), body = el("drawn-body");
    if (!sec || !body) { return; }
    sec.hidden = !state.open.length;
    if (!state.open.length) { return; }
    var scope = IS_BLOCK ? "area" : "tile";
    body.innerHTML = "";
    if (vizNote(body)) { return; }
    var arms = drawnArms();
    if (!arms.length) { body.appendChild(noteEl("Size charts are not built for this method here.")); return; }
    arms.forEach(function (a) {
      var e = vizEntry(a), row = div("dr-row");
      row.appendChild(div("dr-lab", armLabelS(a)));
      row.appendChild(segBar(e, a, scope, shortArm(a)));
      row.appendChild(div("dr-txt", awmText(e)));
      body.appendChild(row);
    });
    body.appendChild(swatchLegend());
    body.appendChild(para("caption", (IS_BLOCK ? "Share of this area in segments of each size" : "Share of the tile's area in segments of each size") + ". Sizes are what each method drew, not declared fields. “Inner” leaves out segments cut by the tile edge."));
    var a6 = vizEntry(withSettings("A6")), a1 = vizEntry(withSettings("A1"));
    if (a6 && a1 && a6.awm_ha !== null && a1.awm_ha !== null) {
      body.appendChild(para("takeaway", "Here A6 drew " + VK.thousands(a6.n) + " segments and A1 " + VK.thousands(a1.n) + "; half of the inner area is in segments of at least " + a6.awm_ha.toFixed(1) + " ha (A6) and " + a1.awm_ha.toFixed(1) + " ha (A1)."));
    }
    VK.table(body, "Numbers", ["Method", "XS", "S", "M", "L", "Edge", "Segments", "Half inner area ≥ (ha)"], arms.map(function (a) {
      var e = vizEntry(a);
      return [esc(armLabelS(a))].concat(e.area_share.map(pct), [VK.thousands(e.n), e.awm_ha === null ? "n/a" : e.awm_ha.toFixed(1)]);
    }));
  }

  /* Block runs: one cell per tile, coloured by the A6 typical segment size (sequential blue, four steps). */
  function renderGrid() {
    var box = el("grid-body");
    if (!box) { return; }
    box.innerHTML = "";
    if (!state.open.length || viz.state !== "ok") { return; }
    var tiles = state.open.map(function (d) {
      var e = (viz.data.tiles[d.file_id] || {}).A6;
      return { id: d.file_id, b: d.bbox, awm: e ? e.awm_ha : null };
    });
    var minW = Math.min.apply(null, tiles.map(function (t) { return t.b[0]; })), maxN = Math.max.apply(null, tiles.map(function (t) { return t.b[3]; }));
    var tw = tiles[0].b[2] - tiles[0].b[0], th = tiles[0].b[3] - tiles[0].b[1], cols = 0, rows = 0;
    tiles.forEach(function (t) { t.c = Math.round((t.b[0] - minW) / tw); t.r = Math.round((maxN - t.b[3]) / th); cols = Math.max(cols, t.c + 1); rows = Math.max(rows, t.r + 1); });
    var CELL = 56, G = 2, W = cols * CELL, H = rows * CELL;
    var gh = document.createElement("h3"); gh.textContent = "Typical segment size per tile (A6)"; box.appendChild(gh);
    var s = VK.svg("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, "class": "viz-svg tile-grid", role: "group", "aria-label": "Typical A6 segment size for each tile, north at the top" });
    var STEP = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"];
    tiles.forEach(function (t) {
      var k = t.awm === null ? -1 : (t.awm < 2 ? 0 : t.awm < 5 ? 1 : t.awm < 10 ? 2 : 3);
      var g = VK.svg("g", { "class": "tg" }, s);
      var r = VK.svg("rect", { x: t.c * CELL + G / 2, y: t.r * CELL + G / 2, width: CELL - G, height: CELL - G, rx: 3, fill: k < 0 ? "url(#vz-hatch)" : STEP[k] }, g);
      VK.svg("text", { x: t.c * CELL + CELL / 2, y: t.r * CELL + CELL / 2 + 4, "text-anchor": "middle", "class": "vt tg-v", fill: k >= 1 ? "#fff" : INK, "pointer-events": "none" }, g).textContent = t.awm === null ? "" : t.awm.toFixed(1);
      VK.tip(r, "Tile " + t.id + ": " + (t.awm === null ? "all segments touch the tile edge" : "half the inner area in segments ≥ " + t.awm.toFixed(1) + " ha") + ". Click to zoom to this tile.");
      var go = function () { if (footById[t.id]) { fit(footById[t.id], { padding: [24, 24] }); } };
      r.addEventListener("click", go);
      r.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
    });
    box.appendChild(s);
    var lg = div("dr-legend");
    lg.innerHTML = ["under 2 ha", "2–5", "5–10", "10 ha or more"].map(function (t, i) { return '<span class="dl"><i style="background:' + STEP[i] + '"></i>' + t + "</span>"; }).join("");
    box.appendChild(lg);
    box.appendChild(para("caption", "Typical A6 segment size per 2.56 km tile in this area: half the inner area is in segments at least this big (hectares, shown in each cell). No ground truth."));
    var vals = tiles.filter(function (t) { return t.awm !== null; }).map(function (t) { return t.awm; });
    if (vals.length) {
      box.appendChild(para("takeaway", "Across the " + tiles.length + " tiles this typical size runs from " + Math.min.apply(null, vals).toFixed(1) + " ha to " + Math.max.apply(null, vals).toFixed(1) + " ha."));
    }
  }

  /* Strip plots of the tile F1 already held by the page: where this tile sits among all scored tiles. */
  var amongHas = {};
  function amongArmOf() {
    function has(a) {
      if (!a || !state.chips) { return false; }
      if (amongHas[a] === undefined) { amongHas[a] = state.chips.features.some(function (f) { return f.properties.scores && f.properties.scores[a]; }); }
      return amongHas[a];
    }
    if (isArm(state.right) && has(state.right)) { return state.right; }
    return has(cfg.defaultArm) ? cfg.defaultArm : null;
  }
  function renderAmong() {
    var box = el("among");
    if (!box) { return; }
    function hide() { box.hidden = true; box.innerHTML = ""; box.removeAttribute("data-key"); }
    if (!state.open.length || IS_BLOCK || !state.chips) { hide(); return; }
    var arm = amongArmOf();
    if (!arm) { hide(); return; }
    var cur = state.open[0].file_id, key = [arm, cur, KIND].join("|");
    box.hidden = false;
    if (box.getAttribute("data-key") === key) { return; }
    box.setAttribute("data-key", key);
    box.innerHTML = "";
    var pts = [], nUndef = 0;
    state.chips.features.forEach(function (f) {
      var s = f.properties.scores && f.properties.scores[arm];
      if (s && (s.F1_masked === null || s.F1_masked === undefined)) { nUndef += 1; }
      if (s && s.F1_masked !== null && s.F1_masked !== undefined) {
        pts.push({ id: f.properties.file_id, m: s.F1_masked, u: s.F1_unmasked, open: !!f.properties.has_layers });
      }
    });
    var h = document.createElement("h3"); h.textContent = "This tile among all scored tiles"; box.appendChild(h);
    box.appendChild(div("among-kind", (cfg.scoreKind === "selection" ? SEL_LINE : TEST_LINE) + " " + VK.thousands(pts.length) + " tiles" + (nUndef ? " (" + nUndef + " more have nothing left to score once masked, so no F1 is drawn for them)" : "") + "."));
    var me = pts.filter(function (p) { return p.id === cur; })[0];
    if (!me) { box.appendChild(noteEl("This tile has no score for this method.")); return; }
    var X0 = 20, X1 = 320, W = 340, H = 160;
    var sx = VK.linear(0, 1, X0, X1), svg = VK.svg("svg", { viewBox: "0 0 " + W + " " + H, "class": "viz-svg among-svg", role: "group", "aria-label": "Tile F1, masked and unmasked, for " + armLabel(arm, false) });
    var strips = [{ key: "m", title: "Masked F1", top: 20 }, { key: "u", title: "Unmasked F1", top: 76 }];
    VK.xAxis(svg, sx, [0, 0.25, 0.5, 0.75, 1], 118, function (v) { return String(v); }, { grid: [20, 112] });
    VK.text(svg, (X0 + X1) / 2, 154, "Tile F1 (1 = perfect)", { "text-anchor": "middle", "class": "vt vt-axis" });
    strips.forEach(function (st) {
      VK.text(svg, X0, st.top - 6, st.title, { "class": "vt vt-title" });
      VK.svg("line", { x1: X0, x2: X1, y1: st.top + 36, y2: st.top + 36, "class": "vaxis" }, svg);
      var g = VK.svg("g", {}, svg), vals = pts.filter(function (p) { return p[st.key] !== null && p[st.key] !== undefined; });
      vals.forEach(function (p) {
        if (p.id === cur) { return; }
        var cx = sx(p[st.key]), cy = st.top + 8 + (fnv1a(p.id) % 1000) / 1000 * 20;
        VK.svg("circle", { cx: cx.toFixed(1), cy: cy.toFixed(1), r: 2.5, fill: GREY, "pointer-events": "none" }, g);
        var hc = VK.hit(g, cx, cy, p.id + ": masked F1 " + fmt(p.m) + ", unmasked F1 " + fmt(p.u) + (p.open ? ". Click to open." : ". No map layers."), 8);
        if (p.open) {
          hc.style.cursor = "pointer";
          hc.addEventListener("click", function () { openTile(p.id); });
          hc.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openTile(p.id); } });
        }
      });
      var v = me[st.key];
      if (v !== null && v !== undefined) {
        var cx2 = sx(v), cy2 = st.top + 18;
        VK.svg("circle", { cx: cx2.toFixed(1), cy: cy2, r: 4.5, fill: INK, stroke: "#fff", "stroke-width": 2, "pointer-events": "none" }, g);
        VK.text(svg, cx2 > 250 ? cx2 - 9 : cx2 + 9, cy2 + 4, fmt(v), { "class": "vt vt-halo", "text-anchor": cx2 > 250 ? "end" : "start" });
        VK.hit(g, cx2, cy2, "This tile, " + cur + ": " + st.title.toLowerCase() + " " + fmt(v), 9);
      } else {
        VK.text(svg, X0 + 4, st.top + 22, "this tile: n/a", { "class": "vt vt-note" });
      }
    });
    box.appendChild(svg);
    box.appendChild(para("caption", "Each dot is one tile's F1 for " + armLabelS(arm) + ". The dark dot is the tile you opened. Click a grey dot to open that tile."));
    pts.sort(function (a, b) { return a.id < b.id ? -1 : 1; });
    var tb = VK.table(box, "Numbers", ["Tile", "Masked F1", "Unmasked F1"], pts.map(function (p) { return [esc(p.id), fmt(p.m), fmt(p.u)]; }));
    tb.querySelector(".table-scroll").style.maxHeight = "180px";
  }

  /* Compare with other regions (from viz/regions.json). */
  function regionKey() {
    if (KIND === "val") { return "fr-val"; }
    if (KIND === "at-test") { return "at-test"; }
    if (KIND === "unlabelled") { return "pk"; }
    if (IS_BLOCK) { var m = /^block-([a-z]+)-/.exec(cfg.runId || ""); return m ? "block-" + m[1] : null; }
    return null;
  }
  function renderRegions() {
    var box = el("regions-body");
    if (!box) { return; }
    box.innerHTML = "";
    if (viz.state === "stale") { box.appendChild(noteEl(STALE_NOTE)); return; }
    if (viz.regionsState === "loading") { box.appendChild(noteEl("Loading.")); return; }
    if (!viz.regions) { box.appendChild(noteEl("The region comparison is not built for this export.")); return; }
    var cur = regionKey(), all = [];
    var h = document.createElement("h3"); h.textContent = "Segment sizes by region (A6)"; box.appendChild(h);
    viz.regions.groups.forEach(function (g) {
      box.appendChild(div("rg-head", g.title));
      g.rows.forEach(function (r) {
        all.push(r);
        var row = div("dr-row" + (cur && r.key !== cur ? " dim" : "") + (r.key === cur ? " cur" : ""));
        row.appendChild(div("dr-lab", r.label));
        row.appendChild(segBar(r, "A6", "area", r.label));
        row.appendChild(div("dr-txt", "half the inner area in segments ≥ " + (r.awm_ha === null ? "n/a" : r.awm_ha.toFixed(1)) + " ha"));
        box.appendChild(row);
      });
    });
    box.appendChild(swatchLegend());
    box.appendChild(para("caption", "Share of the area in A6 segments of each size (French-frozen settings everywhere). The first group uses one compositing recipe, so it is the fair comparison. Sizes are what the method drew; no scores are shown."));
    var byKey = {};
    all.forEach(function (r) { byKey[r.key] = r; });
    if (byKey["block-pk"] && byKey["block-fr"]) {
      var sP = byKey["block-pk"].area_share[0] + byKey["block-pk"].area_share[1], sF = byKey["block-fr"].area_share[0] + byKey["block-fr"].area_share[1];
      if (sP > 0.20 && sP < 0.30 && sF > 0.04 && sF < 0.08) {
        box.appendChild(para("takeaway", "On the three areas built the same way, A6's segments are smallest in Sahiwal: about a quarter of its area is in segments under 2 ha, against about 6% in Beauce. This is the size of what the method drew; with no ground truth here, nothing says whether a Sahiwal segment holds one field or several."));
      }
    }
    VK.table(box, "Numbers (sizes)", ["Region", "XS", "S", "M", "L", "Edge", "Half inner area ≥ (ha)"], all.map(function (r) {
      return [esc(r.label)].concat(r.area_share.map(pct), [r.awm_ha === null ? "n/a" : r.awm_ha.toFixed(1)]);
    }));
    drawSeason(box, byKey, cur);
  }
  function drawSeason(box, byKey, cur) {
    var keys = ["block-fr", "block-at", "block-pk"].filter(function (k) { return byKey[k]; });
    if (keys.length < 2) { return; }
    var NAME = { "block-fr": "Beauce", "block-at": "Marchfeld", "block-pk": "Sahiwal" };
    var h = document.createElement("h3"); h.textContent = "Greenness through the season, by area"; box.appendChild(h);
    var W = 340, H = 176, L = 36, R = 262, T = 10, B = 136;
    var sx = function (i) { return L + (R - L) * i / 5; }, sy = VK.linear(0, 0.9, B, T);
    var svg = VK.svg("svg", { viewBox: "0 0 " + W + " " + H, "class": "viz-svg season-svg", role: "group", "aria-label": "Median tile greenness, March to August 2019, for the three areas" });
    VK.yAxis(svg, sy, [0, 0.3, 0.6, 0.9], L, function (v) { return v.toFixed(1); }, { grid: [L, R] });
    VK.svg("line", { x1: L, x2: R, y1: B, y2: B, "class": "vaxis" }, svg);
    MON3.forEach(function (m, i) { VK.text(svg, sx(i), B + 16, m, { "text-anchor": "middle" }); });
    VK.text(svg, (L + R) / 2, B + 34, "Month (2019 composite)", { "text-anchor": "middle", "class": "vt vt-axis" });
    var yl = VK.text(svg, 10, (T + B) / 2, "Median tile NDVI", { "text-anchor": "middle", "class": "vt vt-axis" });
    yl.setAttribute("transform", "rotate(-90 10 " + ((T + B) / 2) + ")");
    var order = keys.filter(function (k) { return k !== cur; }).concat(keys.filter(function (k) { return k === cur; }));
    var ends = [];
    order.forEach(function (k) {
      var r = byKey[k], on = k === cur, med = r.season.median, g = VK.svg("g", {}, svg);
      if (on) {
        var up = r.season.q75.map(function (v, i) { return sx(i).toFixed(1) + "," + sy(v).toFixed(1); }),
          dn = r.season.q25.map(function (v, i) { return sx(i).toFixed(1) + "," + sy(v).toFixed(1); }).reverse();
        VK.svg("polygon", { points: up.concat(dn).join(" "), fill: INK, "fill-opacity": 0.12 }, g);
      }
      VK.svg("polyline", { points: med.map(function (v, i) { return sx(i).toFixed(1) + "," + sy(v).toFixed(1); }).join(" "), fill: "none", stroke: on ? INK : GREY, "stroke-width": on ? 2 : 1.5, "stroke-linejoin": "round" }, g);
      med.forEach(function (v, i) {
        VK.svg("circle", { cx: sx(i).toFixed(1), cy: sy(v).toFixed(1), r: 3, fill: on ? INK : GREY, stroke: "#fff", "stroke-width": 1.5, "pointer-events": "none" }, g);
        VK.hit(g, sx(i), sy(v), NAME[k] + ", " + MON_LONG[i] + ": median tile NDVI " + v.toFixed(2) + " (middle half of tiles " + r.season.q25[i].toFixed(2) + "–" + r.season.q75[i].toFixed(2) + ")", 8);
      });
      ends.push({ name: NAME[k], y: sy(med[5]), on: on });
    });
    ends.sort(function (a, b) { return a.y - b.y; });
    for (var i = 1; i < ends.length; i++) { if (ends[i].y - ends[i - 1].y < 13) { ends[i].y = ends[i - 1].y + 13; } }
    ends.forEach(function (e) { VK.text(svg, R + 10, e.y + 4, e.name, { "class": "vt" + (e.on ? " vt-strong" : "") }); });
    box.appendChild(svg);
    box.appendChild(para("caption", (cur && byKey[cur] ? "Dark line: this area (band: middle half of its tiles). Grey lines: the other two. " : "Each line is one area. ") + "Median over the " + byKey[keys[0]].n_tiles + " tiles of each area of the tile's mean greenness, March to August 2019 (our composites)."));
    if (byKey["block-pk"] && byKey["block-fr"]) {
      var pk = byKey["block-pk"].season.median, fr = byKey["block-fr"].season.median;
      if (pk[0] > pk[2] && pk[5] > pk[3] && fr[2] > fr[0] && fr[2] > fr[5]) {
        box.appendChild(para("takeaway", "Sahiwal is greenest in March and browns through May and June before greening again by August; Beauce peaks in May and browns by August. The method sees these different calendars only through the six monthly images."));
      }
    }
    VK.table(box, "Numbers (season)", ["Area"].concat(MON3), keys.map(function (k) { return [NAME[k]].concat(byKey[k].season.median.map(function (v) { return v.toFixed(2); })); }));
  }
  function renderInsights() { renderDrawn(); renderGrid(); renderAmong(); }

  /* Popup chart: this field's greenness against the middle half of the same method's fields on this tile. */
  function bandChart(vals, tile, arm) {
    var t = viz.state === "ok" && viz.data.tiles[tile], b = t && t[arm] && t[arm].ndvi_band;
    if (!b || !vals || vals.length !== 6 || vals.some(function (v) { return v === null || v === undefined; }) || b.some(function (q) { return q.some(function (v) { return v === null; }); })) { return ""; }
    var w = 240, h = 78, pl = 34, pr = 8, pt = 8, pb = 18;
    var xs = function (i) { return pl + (w - pl - pr) * i / 5; };
    var ys = function (v) { return pt + (h - pt - pb) * (1 - Math.max(0, Math.min(1, v))); };
    var pts = function (arr) { return arr.map(function (v, i) { return xs(i).toFixed(1) + "," + ys(v).toFixed(1); }); };
    var s = '<svg class="spark" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="Greenness, March to August 2019: this field against the middle half of this tile\'s fields">';
    [0, 0.5, 1].forEach(function (v) {
      s += '<line x1="' + pl + '" x2="' + (w - pr) + '" y1="' + ys(v).toFixed(1) + '" y2="' + ys(v).toFixed(1) + '" stroke="#E7E7E7"/><text x="' + (pl - 5) + '" y="' + (ys(v) + 3).toFixed(1) + '" font-size="9" text-anchor="end" fill="#5F6D65">' + v + "</text>";
    });
    s += '<text transform="rotate(-90 8 ' + ((pt + h - pb) / 2).toFixed(1) + ')" x="8" y="' + ((pt + h - pb) / 2).toFixed(1) + '" font-size="9" text-anchor="middle" fill="#5F6D65">NDVI</text>';
    s += '<polygon points="' + pts(b[2]).concat(pts(b[0]).reverse()).join(" ") + '" fill="#E4E8E1"/>';
    s += '<polyline points="' + pts(b[1]).join(" ") + '" fill="none" stroke="#9AA59E" stroke-width="1" stroke-dasharray="3 3"/>';
    s += '<polyline points="' + pts(vals).join(" ") + '" fill="none" stroke="' + INK + '" stroke-width="2"/>';
    var init = ["M", "A", "M", "J", "J", "A"];
    vals.forEach(function (v, i) {
      s += '<circle cx="' + xs(i).toFixed(1) + '" cy="' + ys(v).toFixed(1) + '" r="2" fill="' + INK + '"/><text x="' + xs(i).toFixed(1) + '" y="' + (h - 4) + '" font-size="9" text-anchor="middle" fill="#5F6D65">' + init[i] + "</text>";
    });
    vals.forEach(function (v, i) {
      s += '<circle cx="' + xs(i).toFixed(1) + '" cy="' + ys(v).toFixed(1) + '" r="7" fill="transparent"><title>' + esc(MON_LONG[i] + ": this field " + v.toFixed(2) + "; middle half of this tile " + b[0][i].toFixed(2) + "–" + b[2][i].toFixed(2)) + "</title></circle>";
    });
    return '<div class="spark-cap">Greenness through the season</div>' + s + "</svg>" +
      '<p class="spark-note">This segment (line) and the middle half of ' + (IS_BLOCK ? "this area's" : "this tile's") + " segments drawn by the same method (band).</p>";
  }
  function loadViz() {
    if (cfg.vizUrl && VK) {
      VK.getJSON(cfg.vizUrl).then(function (j) {
        var ok = j && j.run_id === cfg.runId && j.manifest_sha256 === cfg.manifestSha;
        viz.state = ok ? "ok" : "stale"; viz.data = ok ? j : null;
        renderInsights(); renderRegions();
      }).catch(function (e) { viz.state = "none"; renderInsights(); renderRegions(); console.error(e); });
    }
    if (cfg.regionsUrl && VK) {
      VK.getJSON(cfg.regionsUrl).then(function (j) { viz.regions = j; viz.regionsState = "ok"; renderRegions(); })
        .catch(function (e) { viz.regionsState = "none"; renderRegions(); console.error(e); });
    }
    renderRegions();
  }

  /* ---------------- sides */
  function fetchLayer(url) {
    if (!state.cache[url]) { state.cache[url] = getJSON(url); }
    return state.cache[url];
  }
  function clearSide(side) {
    var m = mapFor(side);
    state.drawn[side].forEach(function (d) { if (m) { m.removeLayer(d.g); } });
    state.drawn[side] = [];
  }
  function drawSide(side) {
    clearSide(side);
    var code = state[side], token = ++state.sideGen[side], m = mapFor(side);
    if (!m || code === "none" || !state.open.length || (side === "left" && state.mode !== "side")) { return Promise.resolve(); }
    return Promise.all(state.open.map(function (detail) {
      var l = sideLayer(detail, code);
      if (!l) { return null; }
      return fetchLayer(l.url).then(function (fc) {
        if (token !== state.sideGen[side]) { return; }
        var tile = detail.file_id, isRef = code === "ref";
        var g = L.geoJSON(fc, {
          pane: side,
          style: function (f) { return styleFor(f, side, tile); },
          onEachFeature: function (f, layer) {
            layer.on("mouseover", function () { layer.setStyle({ weight: 4, opacity: 1 }); });
            layer.on("mouseout", function () { layer.setStyle(styleFor(f, side, tile)); });
            layer.on("click", function (e) {
              L.DomEvent.stopPropagation(e);
              L.popup({ maxWidth: 300, autoPanPaddingTopLeft: [24, 64], autoPanPaddingBottomRight: [24, 24] }).setLatLng(e.latlng).setContent(isRef ? refPopup(f.properties, side, tile) : predPopup(f.properties, side, tile)).openOn(m);
            });
          }
        }).addTo(m);
        state.drawn[side].push({ g: g, tile: tile });
      });
    })).catch(function (e) { console.error(e); });
  }
  function restyle() {
    syncHalo();
    ["left", "right"].forEach(function (side) {
      state.drawn[side].forEach(function (d) { d.g.setStyle(function (f) { return styleFor(f, side, d.tile); }); });
    });
  }
  syncHalo();
  map.on("zoomend", function () { restyle(); updateIndexForZoom(); });

  /* ---------------- imagery */
  function imageKind() {
    if (!el("sat-toggle").checked) { return "none"; }
    var r = document.querySelector('input[name="img"]:checked');
    return r ? r.value : "none";
  }
  function clearImages() { state.images.forEach(function (o) { o.remove(); }); state.images = []; }
  function drawImage() {
    clearImages();
    var kind = imageKind(), nd = ndviLayers();
    var mnm = nd.length ? monthName(nd[Math.min(state.month, nd.length - 1)].month) : "";
    el("ndvi-label").textContent = kind === "ndvi" || !mnm ? mnm : "Greenness month: " + mnm.split(" ")[0];
    el("ndvi-month").closest(".slider-row").classList.toggle("inactive", kind !== "ndvi");
    state.open.forEach(function (detail) {
      var l = null;
      if (kind === "true") { l = layerIn(detail, "truecolour"); }
      else if (kind === "ndvi") {
        var list = detail.layers.filter(function (x) { return x.kind === "ndvi"; }).sort(function (a, b) { return a.month < b.month ? -1 : 1; });
        l = list[Math.min(state.month, list.length - 1)] || null;
      }
      if (!l || !l.bounds) { return; }
      var b = l.bounds;
      [map, state.mode === "side" ? map2 : null].forEach(function (m) {
        if (!m) { return; }
        state.images.push(L.imageOverlay(l.url, [[b[1], b[0]], [b[3], b[2]]], { opacity: parseFloat(el("opacity").value), pane: "imagery", interactive: false, className: "s2-pixels" }).addTo(m));
      });
    });
    renderLegend();
  }
  function monthName(iso) { var m = parseInt(iso.slice(5, 7), 10); return MONTHS[m - 1] + " " + iso.slice(0, 4); }
  function renderStrip() {
    var strip = el("strip"), nd = ndviLayers();
    strip.innerHTML = "";
    nd.forEach(function (l, i) {
      var b = document.createElement("button"), mn = MONTHS[parseInt(l.month.slice(5, 7), 10) - 1];
      b.type = "button"; b.setAttribute("aria-pressed", i === state.month && imageKind() === "ndvi" ? "true" : "false"); b.title = monthName(l.month);
      b.innerHTML = '<img alt="Greenness, ' + esc(monthName(l.month)) + '" src="' + esc(l.url) + '"><span>' + esc(mn.slice(0, 3)) + "</span>";
      b.addEventListener("click", function () {
        state.month = i; el("ndvi-month").value = i; el("ndvi-toggle").checked = true; drawImage(); renderStrip(); restyle();
      });
      strip.appendChild(b);
    });
  }
  /* Default strength is set only when a tile opens; afterwards the slider changes only when the user moves it. */
  function setOpacityFor(kind) { el("opacity").value = kind === "ndvi" ? 0.85 : 1; }
  function updateSatToggle() {
    var t = el("sat-toggle"), ok = state.open.length > 0 && (!!layerOf("truecolour") || ndviLayers().length > 0);
    t.disabled = !ok;
    if (ok) { t.removeAttribute("title"); } else { t.title = "Open a tile first"; t.checked = false; }
    el("sat-opts").hidden = !t.checked;
  }
  function setupImageControls() {
    var nd = ndviLayers();
    var hasTrue = !!layerOf("truecolour");
    el("true-toggle").disabled = !hasTrue;
    el("ndvi-toggle").disabled = !nd.length;
    updateSatToggle();
    autoSat();
    if (el("sat-toggle").checked) {
      var cur = document.querySelector('input[name="img"]:checked');
      if (!cur || cur.disabled) { var pick = hasTrue ? el("true-toggle") : (nd.length ? el("ndvi-toggle") : null); if (pick) { pick.checked = true; } }
    }
    el("ndvi-month").disabled = !nd.length;
    el("ndvi-month").max = Math.max(0, nd.length - 1);
    el("ndvi-month").value = Math.min(state.month, Math.max(0, nd.length - 1));
  }

  /* ---------------- legend */
  var legendEl = null;
  var Legend = L.Control.extend({
    options: { position: "bottomleft" },
    onAdd: function () { legendEl = L.DomUtil.create("div", "legend"); L.DomEvent.disableClickPropagation(legendEl); return legendEl; }
  });
  new Legend().addTo(map);
  var legendOpen = window.innerWidth >= 1200;
  legendEl.addEventListener("toggle", function (e) { if (e.target && e.target.tagName === "DETAILS") { legendOpen = e.target.open; } }, true);
  function setLegend(h) { legendEl.innerHTML = "<details" + (legendOpen ? " open" : "") + "><summary>Map key</summary>" + h + "</details>"; }
  function row(swatch, text) { return '<div class="row">' + swatch + "<span>" + esc(text) + "</span></div>"; }
  function sw(style, cls) { return '<span class="sw ' + (cls || "") + '" style="' + style + '"></span>'; }
  function sideSw(code, letter) {
    if (!isArm(code) && code !== "ref") { return sw("background:repeating-linear-gradient(45deg,#9AA59E 0 3px,#E4E8E2 3px 6px);border-color:#fff"); }
    return '<span class="lg-side">' + letter + "</span>";
  }
  function renderLegend() {
    var h = "";
    if (!state.open.length) {
      h = row(sw("background:#FFD166", "dot"), "Image tile with map layers (click to open)") +
          row(sw("background:#9AA59E", "dot"), "Image tile without map layers");
      setLegend(h); return;
    }
    h = "<h3>Layers</h3>";
    h += row(sideSw(state.right, "R"), "Layer: " + armLabel(state.right, true));
    if (state.fillMode === "outline") {
      h += row(sw("background:transparent;border:2px solid " + OUTLINE), "Yellow outline: one field the method found");
    } else if (state.colourBy === "result" && HAS_REFS) {
      h += row(sw("background:" + RESULT.yes), "Matched: overlaps a declared field by more than half");
      h += row(sw("background:" + RESULT.no), "Not matched");
      h += row(sw("background:transparent;border:1px dashed #fff;outline:1px solid #666"), "Not scored: touches the tile edge, or lies mostly outside declared farmland");
      h += row(sw("background:transparent;border:2px dashed #000"), "One predicted field covering 2 or more declared fields");
    } else {
      h += '<div class="pal">' + PALETTE.map(function (c) { return '<i style="background:' + c + '"></i>'; }).join("") + "</div>";
      h += "<div>Each colour is one field. Colours only tell neighbouring fields apart.</div>";
    }
    if (state.fillMode !== "outline") { h += row(sw("background:#fff;border-color:#888"), "White line: field border"); }
    if (IS_BLOCK) { h += row(sw("background:transparent;border:1px dashed #333"), "Dashed lines: edges of the 2.56 km tiles the method ran on"); }
    var kind = imageKind();
    h += "<hr>";
    if (kind === "true") { h += "<div>Image: Sentinel-2, July 2019 (10 m pixels)</div>"; }
    else if (kind === "ndvi") {
      var nd = ndviLayers(), mn = nd.length ? monthName(nd[Math.min(state.month, nd.length - 1)].month) : "2019";
      h += "<h3>Greenness (NDVI), " + esc(mn) + '</h3><div class="bar" style="background:linear-gradient(90deg,' + VIRIDIS.join(",") + ')"></div>' +
           '<div class="ends"><span>bare or low (−0.2)</span><span>dense green (1.0)</span></div>';
    } else { h += "<div>Background: recent photo (aerial or satellite), not 2019</div>"; }
    setLegend(h);
  }

  /* ---------------- panel renderers */
  function renderCompare() {
    var opts = sideOptions();
    ["left", "right"].forEach(function (side) {
      var s = el(side + "-select");
      s.innerHTML = opts.map(function (c) { return '<option value="' + esc(c) + '">' + esc(armLabel(c, true)) + "</option>"; }).join("");
      s.value = state[side];
    });
    el("presets").innerHTML = "";
    presetList().forEach(function (p) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "btn"; b.textContent = p.label;
      b.addEventListener("click", function () {
        state.left = p.left; state.right = p.right; setMode("side");
        if (p.left === "none" && el("sat-toggle").checked) { el("sat-toggle").checked = false; el("sat-opts").hidden = true; }
        sidesChanged(true, true); drawImage(); sideChrome();
      });
      el("presets").appendChild(b);
    });
    el("left-wrap").hidden = state.mode !== "side";
    el("right-label").textContent = state.mode === "side" ? "Right map" : "Layer shown";
    el("fill-toggle").checked = state.fillMode === "filled";
    el("fill-strength").hidden = el("fill-extra").hidden = state.fillMode !== "filled";
    var arms = el("arm-select"), have = {};
    (cfg.arms || []).forEach(function (a) { have[a] = true; });
    Object.keys(currentScores()).forEach(function (a) { have[a] = true; });
    arms.innerHTML = Object.keys(have).sort().map(function (a) {
      var lab = armLabel(a, true), no = state.open.length && !codeExists(a);
      return '<option value="' + esc(a) + '"' + (no ? " disabled" : "") + ">" + esc((lab.indexOf(a) >= 0 ? lab : lab + " [" + a + "]") + (no ? " (no map layer)" : "")) + "</option>";
    }).join("");
    if (isArm(state.right) && arms.querySelector('option[value="' + state.right.replace(/"/g, "") + '"]')) { arms.value = state.right; }
  }
  function renderArmSelect() {
    var arms = el("arm-select"), cur = arms.value;
    arms.innerHTML = cfg.arms.map(function (a) {
      var lab = armLabel(a, true);
      return '<option value="' + esc(a) + '">' + esc(lab.indexOf(a) >= 0 ? lab : lab + " [" + a + "]") + "</option>";
    }).join("");
    arms.value = cur || cfg.defaultArm;
  }
  function currentScores() { return (state.open.length === 1 && state.open[0].scores) || {}; }
  function renderScores() {
    renderInsights();
    var box = el("scores");
    if (!box) { return; }
    var kindEl = el("score-kind"), tech = el("tech-scores"), sc = currentScores(), d = state.open[0];
    if (!d) {
      kindEl.textContent = ""; box.innerHTML = '<span class="muted">Open a tile to see its score.</span>'; if (tech) { tech.innerHTML = ""; } return;
    }
    kindEl.textContent = cfg.scoreKind === "selection" ? "Selection number, not a result: settings were chosen on these tiles." : "Test result, scored once.";
    var sides = [];
    if (state.mode === "side" && isArm(state.left)) { sides.push(state.left); }
    if (isArm(state.right) && sides.indexOf(state.right) < 0) { sides.push(state.right); }
    if (!d.labelled || !Object.keys(sc).length) {
      box.innerHTML = '<span class="muted">This tile has no declared fields, so no score exists for it.</span>';
    } else if (!sides.length) {
      box.innerHTML = '<span class="muted">Pick a method on a side to see its score.</span>';
    } else {
      var h = '<table><thead><tr><th>Method</th><th>F1</th><th>Found</th></tr></thead><tbody>';
      sides.forEach(function (a) {
        var s = sc[a];
        h += "<tr><td>" + esc(IS_AT ? armLabel(a, true).replace(", our method,", ",") : armLabel(a, false)) + "</td>";
        if (s) { h += "<td>" + esc(fmt(s.F1_masked)) + ' <span class="muted">(unmasked ' + esc(fmt(s.F1_unmasked)) + ")</span></td><td>" + esc(s.TP) + " of " + esc(s.n_ref_scored) + " declared fields</td></tr>"; }
        else { h += "<td>n/a (unmasked n/a)</td><td>n/a</td></tr>"; }
      });
      box.innerHTML = h + "</tbody></table>";
    }
    if (tech) { renderTechTable(tech, sc); }
  }
  function renderTechTable(box, sc) {
    var arms = Object.keys(sc).sort();
    if (!arms.length) { box.innerHTML = '<span class="muted">No tile-level numbers.</span>'; return; }
    var cols = [["F1_masked", "F1 m."], ["F1_unmasked", "F1 u."], ["P_masked", "P"], ["R", "R"], ["OS", "OS"], ["US", "US"], ["BF_2", "BF₂"]];
    var h = '<div class="tech-wrap"><table class="tech"><thead><tr><th>method</th>' + cols.map(function (c) { return '<th class="n">' + c[1] + "</th>"; }).join("") + "</tr></thead><tbody>";
    arms.forEach(function (a) {
      h += '<tr class="' + (a === state.right ? "sel" : "") + '"><td>' + esc(a) + "</td>" + cols.map(function (c) { return '<td class="n">' + esc(fmt(sc[a][c[0]])) + "</td>"; }).join("") + "</tr>";
    });
    h += "</tbody></table></div>";
    var s = sc[state.right];
    if (s) { h += '<p class="hint">' + esc(state.right) + ": TP " + s.TP + ", FP " + s.FP_masked + " masked / " + s.FP_unmasked + " unmasked, FN " + s.FN + ", " + s.n_pred_total + " segments, " + s.n_ref_scored + " scored fields.</p>"; }
    box.innerHTML = h;
  }
  function renderTile() {
    var open = state.open.length > 0;
    el("chip-open").hidden = !open || IS_BLOCK;
    el("chip-none").hidden = open && !IS_BLOCK;
    if (IS_BLOCK) { var bo = el("block-open"); if (bo) { bo.textContent = state.open.length ? state.open.length + " tiles open" : "Loading the tiles."; } return; }
    if (!open) { return; }
    var d = state.open[0];
    el("chip-head").innerHTML = '<span class="chip-id">' + esc(d.file_id) + "</span>";
    el("chip-decl").textContent = HAS_REFS ? (layerOf("ref") ? "Declared fields: yes" : "Declared fields: none for this tile") + (d.note ? " (" + d.note + ")" : "") : "";
    var ex = el("chip-example");
    if (ex) { ex.hidden = !state.example; ex.textContent = state.example ? state.example.replace(/ \(.*\)$/, "") + ": picked by " + armLabel(defaultCompareArm(), true) + " field F1 (" + (cfg.scoreKind === "selection" ? "selection number" : "test number") + ")." : ""; }
    var note = el("chip-note");
    note.hidden = true;
    if (!d.layers.length) { note.hidden = false; note.textContent = "No layers exported for this tile."; }
    else if (d.note && !HAS_REFS) { note.hidden = false; note.textContent = d.note; }
  }
  function percentilePool() {
    var arm = cfg.defaultArm;
    return state.chips.features.filter(function (f) {
      var p = f.properties, s = p.scores && p.scores[arm];
      return p.has_layers && p.has_ref && s && s.F1_masked !== null && s.F1_masked !== undefined;
    }).sort(function (a, b) {
      var d = a.properties.scores[arm].F1_masked - b.properties.scores[arm].F1_masked;
      return d !== 0 ? d : (a.properties.file_id < b.properties.file_id ? -1 : 1);
    });
  }
  function renderExamples() {
    var box = el("examples");
    if (!box || !SCORED && KIND !== "synthetic") { return; }
    var pool = percentilePool(), n = pool.length, defs = [[0.25, "Lower-scoring tile (25th percentile)"], [0.5, "Typical tile (median)"], [0.75, "Higher-scoring tile (75th percentile)"]];
    if (n < 3) { defs = [defs[1]]; }
    box.innerHTML = "";
    if (!n) { return; }
    defs.forEach(function (d) {
      var f = pool[Math.floor((n - 1) * d[0])], b = document.createElement("button");
      b.type = "button"; b.className = "btn"; b.textContent = d[1]; b.title = f.properties.file_id;
      b.addEventListener("click", function () { openTile(f.properties.file_id, d[1]); });
      box.appendChild(b);
    });
    var note = el("example-note");
    if (note && SCORED) {
      note.textContent = "Picked by " + armLabel(defaultCompareArm(), true) + " field F1 among the " + n + " tiles that have map layers and a score. " +
        (KIND === "val" ? "These are selection numbers, not results." : "These are test numbers, scored once.");
    }
  }
  function renderTileButtons() {
    var box = el("tile-buttons");
    if (!box) { return; }
    state.chips.features.filter(tileShown).forEach(function (f) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "btn"; b.textContent = f.properties.file_id;
      b.addEventListener("click", function () { openTile(f.properties.file_id); });
      box.appendChild(b);
    });
  }

  /* ---------------- index layer (markers and footprints) */
  var markers = L.layerGroup(), foots = L.layerGroup(), footById = {};
  function tileShown(f) { return unlabelledMode ? (!f.properties.labelled && f.properties.has_layers) : true; }
  function tipText(p) {
    var t = "Image tile, 2.56 km: " + esc(p.file_id) + "." + (p.has_layers ? " Click to open." : " No map layers were exported for this tile.");
    return p.note ? t + "<br>" + esc(p.note) : t;
  }
  function buildIndex(feats) {
    feats.forEach(function (f) {
      var p = f.properties, b = p.bbox, bounds = [[b[1], b[0]], [b[3], b[2]]], c = [(b[1] + b[3]) / 2, (b[0] + b[2]) / 2];
      var m = L.circleMarker(c, p.has_layers
        ? { pane: "index", radius: 7, fillColor: "#FFD166", fillOpacity: 1, color: "#FFFFFF", weight: 2 }
        : { pane: "index", radius: 4, fillColor: "#9AA59E", fillOpacity: 0.9, color: "#FFFFFF", weight: 1 });
      m.bindTooltip(tipText(p), { sticky: true, className: "chip-tip" });
      if (p.has_layers) {
        m.on("mouseover", function () { m.setRadius(9); }); m.on("mouseout", function () { m.setRadius(7); });
        if (!IS_BLOCK) { m.on("click", function () { openTile(p.file_id); }); }
      }
      markers.addLayer(m);
      var r = L.rectangle(bounds, p.has_layers
        ? { pane: "index", fill: false, color: "#FFFFFF", weight: 1.5, dashArray: "4 4", opacity: 0.8 }
        : { pane: "index", fill: false, color: "#9AA59E", weight: 1, dashArray: "2 4" });
      r.bindTooltip(tipText(p), { sticky: true, className: "chip-tip" });
      if (p.has_layers && !IS_BLOCK) { r.on("click", function () { openTile(p.file_id); }); }
      foots.addLayer(r);
      footById[p.file_id] = bounds;
    });
    updateIndexForZoom();
  }
  function updateIndexForZoom() {
    var small = map.getZoom() < 11;
    if (small) { if (map.hasLayer(foots)) { map.removeLayer(foots); } if (!map.hasLayer(markers)) { markers.addTo(map); } }
    else { if (map.hasLayer(markers)) { map.removeLayer(markers); } if (!map.hasLayer(foots)) { foots.addTo(map); } }
  }
  function fit(bounds, opts) { opts = opts || {}; if (reduced) { opts.animate = false; } map.invalidateSize({ pan: false }); map.fitBounds(bounds, opts); }
  function showFrame(bounds) {
    if (state.frame) { map.removeLayer(state.frame); state.frame = null; }
    if (bounds && !IS_BLOCK) { state.frame = L.rectangle(bounds, { pane: "index", fill: false, color: "#FFD166", weight: 2.5, interactive: false }).addTo(map); }
  }

  /* ---------------- opening tiles */
  function afterOpen(keep) {
    var opts = sideOptions();
    if (!keep || opts.indexOf(state.left) < 0 || opts.indexOf(state.right) < 0) {
      var d = defaultSides(); state.left = d.left; state.right = d.right;
    }
    if (state.pending) {
      var pl = normCode(state.pending.l), pr = normCode(state.pending.r);
      if (pl && codeExists(pl)) { state.left = pl; }
      if (pr && codeExists(pr)) { state.right = pr; }
      state.pending = null;
    }
    setupImageControls();
    setOpacityFor(imageKind());
    renderTile(); renderCompare(); renderScores(); renderStrip(); sideChrome();
    drawSide("left"); drawSide("right"); drawImage();
  }
  function clearTile() {
    map.closePopup();
    clearSide("left"); clearSide("right"); clearImages(); showFrame(null);
    state.sideGen.left++; state.sideGen.right++;
  }
  function openTile(id, fromExample) {
    map.closePopup();
    state.example = fromExample || null;
    var gen = ++state.gen;
    state.sel = id;
    getJSON(cfg.chipUrlTemplate.replace("{id}", encodeURIComponent(id))).then(function (d) {
      if (gen !== state.gen) { return; }
      clearTile();
      state.open = [d];
      if (!guide.hidden) { hideGuide(); }
      afterOpen(true);
      var b = d.bbox, bounds = [[b[1], b[0]], [b[3], b[2]]];
      showFrame(bounds);
      state.curBounds = { b: bounds, o: { paddingTopLeft: [24, 40], paddingBottomRight: [24, 24] } };
      fit(bounds, { paddingTopLeft: [24, 40], paddingBottomRight: [24, 24] });
      if (window.matchMedia("(max-width: 980px)").matches) { (el("map").closest(".map-col") || el("map")).scrollIntoView({ behavior: reduced ? "auto" : "smooth" }); }
    }).catch(function (e) { el("chip-open").hidden = false; el("chip-head").innerHTML = '<span class="muted">Could not load ' + esc(id) + ".</span>"; console.error(e); });
  }
  function backToAll() {
    state.gen++; state.sel = null; clearTile(); state.open = [];
    updateSatToggle(); drawImage();
    renderTile(); renderCompare(); renderScores(); renderLegend(); sideChrome();
    if (state.bounds) { fit(state.bounds); }
  }
  function openAllTiles(feats) {
    var gen = ++state.gen, withLayers = feats.filter(function (f) { return f.properties.has_layers; });
    Promise.all(withLayers.map(function (f) { return getJSON(cfg.chipUrlTemplate.replace("{id}", encodeURIComponent(f.properties.file_id))); })).then(function (ds) {
      if (gen !== state.gen) { return; }
      clearTile();
      state.open = ds;
      afterOpen(false);
      state.seams.forEach(function (s) { map.removeLayer(s); }); state.seams = [];
      ds.forEach(function (d) {
        var b = d.bbox;
        state.seams.push(L.rectangle([[b[1], b[0]], [b[3], b[2]]], { pane: "seams", fill: false, color: "#FFFFFF", weight: 1.2, opacity: 0.75, dashArray: "6 6", interactive: false }).addTo(map));
      });
      state.curBounds = state.bounds ? { b: state.bounds, o: { padding: [20, 20] } } : null;
      if (state.bounds) { fit(state.bounds, { padding: [20, 20] }); }
    }).catch(function (e) { console.error(e); });
  }

  /* ---------------- changes */
  function setMode(m) {
    var was = state.mode;
    state.mode = m;
    el(m === "side" ? "mode-side" : "mode-one").checked = true;
    if (m === "side") { ensureMap2(); }
    var wrap = el("map-wrap");
    wrap.classList.toggle("cmp-on", m === "side");
    if (m !== was) {
      map.closePopup(); if (map2) { map2.closePopup(); }
      cursorOff(map, "map"); cursorOff(map2, "map2");
      map.invalidateSize({ pan: false }); if (map2) { map2.invalidateSize({ pan: false }); }
      if (state.open.length && state.curBounds) { fit(state.curBounds.b, state.curBounds.o); }
      if (m === "side") { map2.setView(map.getCenter(), map.getZoom(), { animate: false }); syncBase2(); }
      drawSide("left"); drawImage(); renderCompare(); renderScores(); renderLegend(); restyle();
      if (m === "side") { fixTilesSoon(); }
    }
    sideChrome();
  }
  function fixTilesSoon() { setTimeout(function () { map.invalidateSize({ pan: false }); if (map2) { map2.invalidateSize({ pan: false }); } }, 60); }
  function sidesChanged(l, r) {
    map.closePopup(); if (map2) { map2.closePopup(); }
    if (l) { drawSide("left"); }
    if (r) { drawSide("right"); }
    renderCompare(); renderScores(); sideChrome(); renderLegend(); restyle();
  }
  function setFill(on) {
    state.fillMode = on ? "filled" : "outline";
    renderCompare(); restyle(); renderLegend(); drawImage(); sideChrome();
  }

  /* Titles, one-line legends, layout class and URL hash for the current sides. */
  function titleFor(code) {
    var t;
    if (code === "ref") { return "Declared fields (farmer declarations)"; }
    if (code === "none") { return imageKind() !== "none" ? "What the satellite saw (10 m, 2019)" : "Photo only"; }
    var p = parseCode(code), b = p.base;
    if (b === "A6") { t = "Our method (six months)"; }
    else if (b === "A1") { t = "One month only (" + (p.suffixes.indexOf("^L") >= 0 ? "April" : "July") + ")"; }
    else if (b === "C6") { t = "Edge baseline (CEWS-inspired)"; }
    else if (b === "B") { t = "Boundary-first watershed"; }
    else { t = armLabel(code, false); }
    if (IS_AT && /\^[TL]$/.test(code)) { t += code.slice(-1) === "T" ? " · French settings" : " · Austrian settings"; }
    return t;
  }
  function legendFor(code) {
    var shape = state.fillMode === "outline" ? "outlined" : "coloured";
    if (code === "ref") { return "Each " + shape + " shape = one field declared by a farmer"; }
    if (code === "none") { return imageKind() !== "none" ? "Blurry on purpose: one pixel is 10 m wide" : "Recent aerial photo, no fields drawn"; }
    return "Each " + shape + " shape = one area this method grouped (a field, forest or town)";
  }
  function writeHash() {
    var h = "#mode=" + state.mode + "&l=" + encodeURIComponent(state.left) + "&r=" + encodeURIComponent(state.right) + "&f=" + state.fillMode;
    try { if (window.history && history.replaceState) { history.replaceState(null, "", location.pathname + location.search + h); } } catch (e) { /* file:// */ }
  }
  function sideChrome() {
    var wrap = el("map-wrap");
    wrap.classList.toggle("cmp-on", state.mode === "side");
    wrap.classList.toggle("cmp-outline", state.fillMode === "outline");
    var tl = el("cmp-title-left"), tr = el("cmp-title-right");
    if (tl) { tl.textContent = titleFor(state.left); }
    if (tr) { tr.textContent = titleFor(state.right); }
    el("cmp-legend-left").lastChild.textContent = " " + legendFor(state.left);
    el("cmp-legend-right").lastChild.textContent = " " + legendFor(state.right);
    el("cmp-legend-right").hidden = !state.open.length || state.right === "none";
    var lines = document.querySelectorAll(".cmp-legend .lg-line");
    if (lines.length === 2) {
      lines[0].style.borderColor = state.left === "ref" ? OUTLINE_REF : OUTLINE;
      lines[1].style.borderColor = state.right === "ref" ? OUTLINE_REF : OUTLINE;
      lines[0].style.visibility = lines[1].style.visibility = state.fillMode === "outline" ? "visible" : "hidden";
      lines[0].hidden = state.left === "none";
    }
    writeHash();
  }
  function normCode(c) {
    if (!c) { return null; }
    if (c === "none" || c === "ref") { return HAS_REFS || c === "none" ? c : null; }
    if (IS_AT && !/\^[TL]$/.test(c)) { c = c + "^" + state.settings; }
    return c;
  }
  function parseHash() {
    var out = {}, h = (location.hash || "").replace(/^#/, "");
    h.split("&").forEach(function (kv) { var i = kv.indexOf("="); if (i > 0) { try { out[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1)); } catch (e) { /* ignore */ } } });
    return out;
  }

  /* ---------------- start overlay and guide */
  var startEl = el("start"), guide = el("guide");
  function openStart() { startEl.setAttribute("data-open", "1"); var c = el("start-close"); if (c) { c.focus(); } }
  function closeStart() { startEl.setAttribute("data-open", "0"); }
  function showGuide() { guide.hidden = false; }
  function hideGuide() { guide.hidden = true; }
  el("start-close").addEventListener("click", closeStart);
  if (el("open-start")) { el("open-start").addEventListener("click", openStart); }
  if (el("open-guide")) { el("open-guide").addEventListener("click", showGuide); }
  el("guide-done").addEventListener("click", function () { lsSet("fieldmap.guide", "done"); hideGuide(); });
  el("guide-later").addEventListener("click", hideGuide);
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" && e.key !== "Esc") { return; }
    if (startEl.getAttribute("data-open") === "1") { closeStart(); } else if (!guide.hidden) { hideGuide(); }
  });
  guide.hidden = lsGet("fieldmap.guide") === "done";
  L.DomEvent.disableClickPropagation(guide);

  /* ---------------- wiring */
  Array.prototype.forEach.call(document.querySelectorAll('input[name="cmode"]'), function (r) {
    r.addEventListener("change", function () {
      if (!this.checked) { return; }
      setMode(this.value);
    });
  });
  el("left-select").addEventListener("change", function () { state.left = this.value; sidesChanged(true, false); });
  el("right-select").addEventListener("change", function () { state.right = this.value; sidesChanged(false, true); });
  el("arm-select").addEventListener("change", function () {
    state.right = this.value;
    if (state.open.length && !codeExists(state.right)) { state.right = "none"; }
    sidesChanged(false, true);
  });
  ["settings-T", "settings-L"].forEach(function (id) {
    var r = el(id);
    if (!r) { return; }
    r.addEventListener("change", function () {
      if (!this.checked) { return; }
      map.closePopup(); state.settings = this.value;
      ["left", "right"].forEach(function (s) { if (/\^[TL]$/.test(state[s])) { state[s] = state[s].slice(0, -1) + state.settings; } });
      var opts = sideOptions();
      ["left", "right"].forEach(function (s) { if (opts.indexOf(state[s]) < 0) { state[s] = "none"; } });
      sidesChanged(true, true);
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('input[name="colourby"]'), function (r) {
    r.addEventListener("change", function () { if (this.checked) { state.colourBy = this.value; restyle(); renderLegend(); } });
  });
  el("fill-opacity").addEventListener("input", function () { state.fill = parseFloat(this.value); restyle(); });
  el("fill-toggle").addEventListener("change", function () { setFill(this.checked); });
  el("sat-toggle").addEventListener("change", function () {
    el("sat-opts").hidden = !this.checked;
    if (this.checked) {
      var hasTrue = !!layerOf("truecolour"), pick = hasTrue ? el("true-toggle") : el("ndvi-toggle");
      if (!document.querySelector('input[name="img"]:checked') || document.querySelector('input[name="img"]:checked').disabled) { pick.checked = true; }
      setOpacityFor(imageKind());
    }
    drawImage(); renderStrip(); restyle(); renderLegend(); sideChrome();
  });
  ["true-toggle", "ndvi-toggle"].forEach(function (id) {
    el(id).addEventListener("change", function () {
      if (!this.checked) { return; }
      drawImage(); renderStrip(); restyle();
    });
  });
  el("ndvi-month").addEventListener("input", function () {
    state.month = parseInt(this.value, 10); el("ndvi-toggle").checked = true; if (!el("sat-toggle").checked) { el("sat-toggle").checked = true; el("sat-opts").hidden = false; } drawImage(); renderStrip(); restyle();
  });
  el("opacity").addEventListener("input", function () {
    state.images.forEach(function (o) { o.setOpacity(parseFloat(el("opacity").value)); });
  });
  if (el("back-all")) { el("back-all").addEventListener("click", backToAll); }

  /* ---------------- boot */
  renderArmSelect();
  loadViz();
  (function () {
    var d = defaultSides(); state.left = d.left; state.right = d.right;
    var h = parseHash();
    if (h.f === "filled") { state.fillMode = "filled"; }
    if (h.l || h.r) { state.pending = { l: h.l, r: h.r }; }
    if (h.mode === "side") { setMode("side"); }
  })();
  renderCompare();
  renderLegend();
  sideChrome();
  getJSON(cfg.chipsUrl).then(function (fc) {
    state.chips = fc;
    var feats = fc.features.filter(tileShown);
    buildIndex(feats);
    var withLayers = feats.filter(function (f) { return f.properties.has_layers; }), use = withLayers.length ? withLayers : feats;
    if (use.length) {
      var all = L.latLngBounds([]);
      use.forEach(function (f) { var b = f.properties.bbox; all.extend([[b[1], b[0]], [b[3], b[2]]]); });
      state.bounds = all.pad(0.15);
      fit(state.bounds);
    }
    renderExamples();
    renderTileButtons();
    if (IS_BLOCK) { openAllTiles(feats); }
    else if (feats.length === 1 && feats[0].properties.has_layers) { openTile(feats[0].properties.file_id); }
  }).catch(function (e) { console.error(e); });
})();
