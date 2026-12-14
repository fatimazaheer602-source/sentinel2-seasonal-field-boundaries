/* Interactive figures of "How it works": 1b (month slider), 1c (boundary strength), 3c (merge threshold).
   Vanilla JS, no library, no network. All numbers come from interactive/interactive.json, which the page serves. */
(function () {
  "use strict";
  var MONTH_FULL = ["March", "April", "May", "June", "July", "August"];

  function $(id) { return document.getElementById(id); }
  function fmtTau(t) { return String(Number(t.toPrecision(4))); }
  function thousands(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function ha(v) { return v >= 10 ? v.toFixed(0) : v.toFixed(1); }
  function f3(v) { return v.toFixed(3); }

  /* Fetch the JSON once; resolve with {d, base} where base is the folder that file names are relative to. */
  function load(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) { throw new Error("HTTP " + r.status); }
      return r.json();
    }).then(function (d) { return { d: d, base: url.replace(/interactive\/interactive\.json.*$/, "") }; });
  }
  function preload(urls) { urls.forEach(function (u) { var i = new Image(); i.src = u; }); }
  function show(fig) {
    var c = fig.querySelector(".ix-controls");
    if (c) { c.hidden = false; }
  }
  function toggleOverlay(img, on) { img.hidden = !on; }

  /* ------------------------------------------------------------------ Figure 1b: month slider */
  function months(fig, J) {
    var d = J.d, base = J.base, urls = d.month.files.map(function (f) { return base + f; });
    var overlay = base + d.month.overlay;
    var range = $("ix-month-range"), play = $("ix-month-play"), cb = $("ix-month-out");
    var main = fig.querySelector(".ix-main"), over = fig.querySelector(".ix-over"), out = $("ix-month-out-text");
    var timer = null;
    preload(urls.concat([overlay]));
    over.src = overlay;
    function set(i) {
      var name = MONTH_FULL[i] + " 2019";
      main.src = urls[i];
      main.alt = "Greenness (NDVI) of the 1.28 km square in " + name;
      range.value = String(i);
      range.setAttribute("aria-valuetext", name);
      out.textContent = name;
    }
    function stop() {
      if (timer) { clearInterval(timer); timer = null; }
      play.textContent = "Play";
    }
    function start() {
      if (+range.value >= 5) { set(0); }
      play.textContent = "Pause";
      timer = setInterval(function () {
        var i = +range.value + 1;
        if (i > 5) { stop(); return; }  // stops at the end: no loop, no autoplay
        set(i);
        if (i === 5) { stop(); }
      }, 1100);
    }
    range.addEventListener("input", function () { stop(); set(+range.value); });
    play.addEventListener("click", function () { if (timer) { stop(); } else { start(); } });
    cb.addEventListener("change", function () { toggleOverlay(over, cb.checked); });
    set(0);
    toggleOverlay(over, cb.checked);
    show(fig);
  }

  /* ------------------------------------------------------------------ Figure 1c: boundary strength */
  function edges(fig, J) {
    var d = J.d, base = J.base, maps = d.boundary.maps;   // maps[0] = six months, maps[1..6] = Mar..Aug
    var range = $("ix-edge-range"), cb = $("ix-edge-out");
    var left = fig.querySelector(".ix-left"), right = fig.querySelector(".ix-right");
    var lov = fig.querySelector(".ix-left-over"), rov = fig.querySelector(".ix-right-over");
    var title = $("ix-edge-title"), stats = $("ix-edge-stats");
    var overlay = base + d.month.overlay;
    preload(maps.map(function (m) { return base + m.file; }).concat([overlay]));
    lov.src = overlay; rov.src = overlay;
    function name(m) { return m.key === "six" ? "all six months" : MONTH_FULL[+m.key.slice(1)] + " alone"; }
    function set(p) {        // p: 0..5 = a month, 6 = all six
      var m = p === 6 ? maps[0] : maps[p + 1];
      right.src = base + m.file;
      right.alt = "Edge strength of the square, " + name(m);
      title.textContent = p === 6 ? "All six months (same as the left picture)" : MONTH_FULL[p] + " alone";
      var six = maps[0];
      stats.textContent = p === 6 ?
        "In this square, the typical pixel (median) differs from its neighbours by " + f3(six.median) +
        " with all six months; for the strongest tenth of pixels it is " + f3(six.p90) + "." :
        "In this square, the typical pixel (median) differs from its neighbours by " + f3(six.median) +
        " with all six months and by " + f3(m.median) + " with " + name(m) + "; for the strongest tenth of pixels it is " +
        f3(six.p90) + " and " + f3(m.p90) + ".";
      range.value = String(p);
      range.setAttribute("aria-valuetext", p === 6 ? "All six months" : MONTH_FULL[p] + " 2019, shown beside all six months");
    }
    left.src = base + maps[0].file;
    range.addEventListener("input", function () { set(+range.value); });
    cb.addEventListener("change", function () { toggleOverlay(lov, cb.checked); toggleOverlay(rov, cb.checked); });
    set(+range.value);
    toggleOverlay(lov, cb.checked); toggleOverlay(rov, cb.checked);
    show(fig);
  }

  /* ------------------------------------------------------------------ Figure 3c: merge threshold */
  var MERGE = { W: 720, H: 400, L: 70, R: 26, T: 22, B: 56 };  // the geometry of mergeCurve() in method-viz.js
  function marker(nmax, frozenTau) {
    /* A purple marker on Figure 3 (data-viz="merge"). Skipped quietly if that chart is not drawn as expected. */
    var host = document.querySelector('#fig-merge [data-viz="merge"]');
    if (!host) { return null; }
    var NS = "http://www.w3.org/2000/svg", g = null, v, h, dot, tx;
    function mk(tag, attrs, parent) {
      var e = document.createElementNS(NS, tag), k;
      for (k in attrs) { if (Object.prototype.hasOwnProperty.call(attrs, k)) { e.setAttribute(k, attrs[k]); } }
      parent.appendChild(e);
      return e;
    }
    function ensure() {
      if (g && g.parentNode) { return true; }
      var s = host.querySelector("svg");
      if (!s || s.getAttribute("viewBox") !== "0 0 " + MERGE.W + " " + MERGE.H) { return false; }
      g = mk("g", { "class": "ix-mark", "aria-hidden": "true" }, s);
      var pw = MERGE.W - MERGE.L - MERGE.R, ph = MERGE.H - MERGE.T - MERGE.B;
      g.pw = pw; g.ph = ph;
      v = mk("line", { y1: MERGE.T, y2: MERGE.T + ph, stroke: "#6a4ce2", "stroke-width": 2 }, g);
      h = mk("line", { x1: MERGE.L, x2: MERGE.L + pw, stroke: "#6a4ce2", "stroke-width": 1.5, "stroke-dasharray": "3 3" }, g);
      dot = mk("circle", { r: 5, fill: "#6a4ce2", stroke: "#fff", "stroke-width": 2 }, g);
      tx = mk("text", { "class": "vt vt-strong", fill: "#6a4ce2", "text-anchor": "start" }, g);
      return true;
    }
    return function (tau, n) {
      if (!ensure()) { return; }
      var x = MERGE.L + g.pw - (Math.log(Math.max(n, 1)) / Math.log(nmax)) * g.pw;       // log axis, reversed
      var lo = Math.log(1e-6), hi = Math.log(1e3);
      var y = MERGE.T + g.ph - (Math.log(Math.max(tau, 1e-6)) - lo) / (hi - lo) * g.ph;
      v.setAttribute("x1", x); v.setAttribute("x2", x);
      h.setAttribute("y1", y); h.setAttribute("y2", y);
      dot.setAttribute("cx", x); dot.setAttribute("cy", y);
      var right = x > MERGE.W - 190;
      /* Figure 3 prints "first merge costing >= tau: not done" just above-left of the frozen stop: keep clear of it
         by putting the label below the dashed line when tau is at or above the frozen value. */
      var ly = tau < frozenTau ? Math.max(y - 12, MERGE.T + 14) : y + 22;
      tx.setAttribute("x", right ? x - 10 : x + 10); tx.setAttribute("y", ly);
      tx.setAttribute("text-anchor", right ? "end" : "start");
      tx.textContent = "slider: τ = " + fmtTau(tau) + ", " + thousands(n) + " segments";
    };
  }

  /* Small log-log chart inside Figure 3c: tau against segments on the tile, one dot per slider position. */
  function makeChart(fig, lv, fi) {
    var host = $("ix-chart");
    if (!host) { return null; }
    var NS = "http://www.w3.org/2000/svg", W = 340, H = 300, L = 54, R = 16, T = 14, B = 46;
    var pw = W - L - R, ph = H - T - B;
    var t0 = Math.log(lv[0].tau), t1 = Math.log(lv[lv.length - 1].tau);
    var nmin = Math.log(3), nmax = Math.log(3000);
    function X(t) { return L + (Math.log(t) - t0) / (t1 - t0) * pw; }
    function Y(n) { return T + ph - (Math.log(n) - nmin) / (nmax - nmin) * ph; }
    function mk(tag, attrs, parent, txt) {
      var e = document.createElementNS(NS, tag), k;
      for (k in attrs) { if (Object.prototype.hasOwnProperty.call(attrs, k)) { e.setAttribute(k, attrs[k]); } }
      if (txt !== undefined) { e.textContent = txt; }
      if (parent) { parent.appendChild(e); }
      return e;
    }
    var svg = mk("svg", { viewBox: "0 0 " + W + " " + H, "class": "viz-svg", focusable: "false" }, host);
    [0.02, 0.1, 1, 10].forEach(function (t) {
      mk("line", { x1: X(t), x2: X(t), y1: T, y2: T + ph, "class": "vgrid" }, svg);
      mk("text", { x: X(t), y: T + ph + 16, "text-anchor": "middle", "class": "vt vt-axis" }, svg, String(t));
    });
    [10, 100, 1000].forEach(function (n) {
      mk("line", { x1: L, x2: L + pw, y1: Y(n), y2: Y(n), "class": "vgrid" }, svg);
      mk("text", { x: L - 6, y: Y(n) + 4, "text-anchor": "end", "class": "vt vt-axis" }, svg, thousands(n));
    });
    mk("line", { x1: L, x2: L + pw, y1: T + ph, y2: T + ph, "class": "vaxis" }, svg);
    mk("text", { x: L + pw / 2, y: H - 8, "text-anchor": "middle", "class": "vt vt-axis" }, svg, "τ (log scale)");
    mk("text", { x: 12, y: T + ph / 2, "text-anchor": "middle", "class": "vt vt-axis", transform: "rotate(-90 12 " + (T + ph / 2) + ")" }, svg, "segments on the tile (log scale)");
    var xf = X(lv[fi].tau);
    mk("line", { x1: xf, x2: xf, y1: T, y2: T + ph, stroke: "#16261F", "stroke-width": 1.5, "stroke-dasharray": "5 4" }, svg);
    mk("text", { x: xf + 5, y: T + 12, "class": "vt vt-strong" }, svg, "frozen");
    var pts = lv.map(function (l) { return [X(l.tau), Y(l.tile_segments)]; });
    mk("polyline", { points: pts.map(function (q) { return q[0] + "," + q[1]; }).join(" "), fill: "none", stroke: "#9AA59E", "stroke-width": 1.5 }, svg);
    pts.forEach(function (q) { mk("circle", { cx: q[0], cy: q[1], r: 3, fill: "#8A958E" }, svg); });
    var cur = mk("circle", { r: 7, fill: "#6a4ce2", stroke: "#fff", "stroke-width": 2 }, svg);
    host.hidden = false;
    return function (i) { cur.setAttribute("cx", pts[i][0]); cur.setAttribute("cy", pts[i][1]); };
  }

  function threshold(fig, J) {
    var d = J.d, base = J.base, lv = d.threshold.levels, fi = d.frozen.level;
    var range = $("ix-tau-range"), reset = $("ix-tau-reset"), tick = fig.querySelector(".ix-tick");
    var img = fig.querySelector(".ix-main");
    var rt = $("ix-r-tau"), rn = $("ix-r-n"), rh = $("ix-r-ha"), rc = $("ix-r-crop");
    var mark = marker(d.threshold.superpixels, d.frozen.tau), touched = false;
    var chart = makeChart(fig, lv, fi);
    preload(lv.map(function (l) { return base + l.file; }));
    range.min = "0"; range.max = String(lv.length - 1); range.step = "1";
    tick.style.left = "calc(8px + (100% - 16px) * " + (fi / (lv.length - 1)) + ")";
    function set(i) {
      var l = lv[i];
      img.src = base + l.file;
      img.alt = "The 1.28 km square in July true colour with segment borders at tau " + fmtTau(l.tau) + ": " + l.crop_segments + " segments in the square";
      range.value = String(i);
      range.setAttribute("aria-valuetext", "τ = " + fmtTau(l.tau) + ", " + thousands(l.tile_segments) + " segments on the tile");
      rt.textContent = fmtTau(l.tau) + (i === fi ? " (frozen)" : "");
      rn.textContent = thousands(l.tile_segments);
      rh.textContent = ha(l.mean_ha);
      rc.textContent = String(l.crop_segments);
      reset.disabled = i === fi;
      if (chart) { chart(i); }
      if (mark && touched) { mark(l.tau, l.tile_segments); }
    }
    range.addEventListener("input", function () { touched = true; set(+range.value); });
    reset.addEventListener("click", function () { touched = true; set(fi); range.focus(); });
    set(fi);
    show(fig);
  }

  /* ------------------------------------------------------------------ start */
  function init() {
    var cfg = $("ix-cfg");
    if (!cfg) { return; }
    var texts = {
      "fig-months": "This figure could not be loaded; the March picture above is the first frame. The six monthly pictures are in Figure 1.",
      "fig-edges": "This figure could not be loaded; the six-month picture (left) and the July picture (right) are shown without the slider.",
      "fig-threshold": "This figure could not be loaded; the picture above is the frozen setting (τ = 0.6813, 88 segments on the tile)."
    };
    function fail(id, e) {
      var f = $(id), p;
      if (!f) { return; }
      p = document.createElement("p");
      p.className = "viz-fallback";
      p.textContent = texts[id] + " (" + String(e && e.message || e) + ")";
      f.querySelector(".viz-body").appendChild(p);
    }
    var jobs = [["fig-months", months], ["fig-edges", edges], ["fig-threshold", threshold]];
    load(cfg.getAttribute("data-json")).then(function (J) {
      jobs.forEach(function (j) {
        var f = $(j[0]);
        if (!f) { return; }
        try { j[1](f, J); } catch (e) { fail(j[0], e); }  // one failing figure does not stop the others
      });
    }).catch(function (e) { jobs.forEach(function (j) { fail(j[0], e); }); });
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", init); } else { init(); }
})();
