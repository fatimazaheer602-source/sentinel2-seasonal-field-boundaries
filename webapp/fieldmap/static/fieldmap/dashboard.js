/* Dashboard charts. Numbers are read from results.json, regions.json and /api/runs/; nothing is hard-coded.
   Reads prediction properties and the published test tables only; never labels. ES5, offline. */
(function () {
  "use strict";
  var ARMS = [["A6", "Our method (six months)"], ["C6", "Edge baseline (CEWS-inspired)"], ["B", "Boundary-first watershed"], ["A1", "One month only (July)"]];
  var BARS = [["masked", "inside declared farmland", "#24569E"], ["unmasked", "whole tile", "#7FA3D1"]];
  var CLASSES = [["XS", "under 0.5 ha", "#D9E8F5"], ["S", "0.5 to 2 ha", "#9CC1E3"], ["M", "2 to 10 ha", "#4E86C0"], ["L", "10 ha and larger", "#1D4A85"], ["edge", "touches tile edge", "url(#db-hatch)"]];
  var SIZE_ROWS = [["block-fr", "Beauce, France (16 tiles)"], ["block-at", "Marchfeld, Austria (16 tiles)"], ["block-pk", "Sahiwal, Punjab (16 tiles, unscored)"], ["pk", "Punjab, 6 tiles (unscored)"]];
  var EXCLUDE = ["fr-val"]; /* validation split: never used on this page */

  function scores(host, fr) {
    var W = 640, rowH = 62, top = 30, left = 190, right = 20, bottom = 46;
    var H = top + ARMS.length * rowH + bottom;
    var x = VK.linear(0, 0.35, left, W - right);
    var s = VK.svg("svg", { "class": "viz-svg", viewBox: "0 0 " + W + " " + H, role: "img" });
    var t, i, j, v;
    for (t = 0; t <= 0.35001; t += 0.05) {
      VK.svg("line", { "class": "vgrid", x1: x(t), x2: x(t), y1: top - 6, y2: H - bottom }, s);
      VK.text(s, x(t), H - bottom + 16, VK.fmt(t, 2), { "text-anchor": "middle", "class": "vt vt-axis" });
    }
    VK.svg("line", { "class": "vaxis", x1: left, x2: left, y1: top - 6, y2: H - bottom }, s);
    VK.text(s, (left + W - right) / 2, H - 8, "F1 score (0 = nothing right, 1 = perfect)", { "text-anchor": "middle", "class": "vt vt-note" });
    for (i = 0; i < ARMS.length; i++) {
      var arm = fr.arms[ARMS[i][0]];
      var y0 = top + i * rowH;
      VK.text(s, left - 10, y0 + rowH / 2 - 2, ARMS[i][1], { "text-anchor": "end", "class": "vt vt-strong" });
      for (j = 0; j < BARS.length; j++) {
        v = arm[BARS[j][0]];
        var y = y0 + 6 + j * 24;
        var g = VK.svg("g", { tabindex: "0" }, s);
        VK.svg("rect", { x: left, y: y, width: Math.max(0, x(v[0]) - left), height: 18, fill: BARS[j][2] }, g);
        VK.svg("line", { x1: x(v[1]), x2: x(v[2]), y1: y + 9, y2: y + 9, stroke: "#16261F", "stroke-width": 1.5 }, g);
        VK.svg("line", { x1: x(v[1]), x2: x(v[1]), y1: y + 4, y2: y + 14, stroke: "#16261F", "stroke-width": 1.5 }, g);
        VK.svg("line", { x1: x(v[2]), x2: x(v[2]), y1: y + 4, y2: y + 14, stroke: "#16261F", "stroke-width": 1.5 }, g);
        VK.text(s, x(v[2]) + 6, y + 13, VK.fmt(v[0], 3), { "class": "vt" });
        VK.tip(g, ARMS[i][1] + ", " + BARS[j][1] + ": F1 " + VK.fmt(v[0], 4) + " [" + VK.fmt(v[1], 4) + ", " + VK.fmt(v[2], 4) + "]");
      }
    }
    var lx = left, k;
    for (k = 0; k < BARS.length; k++) {
      VK.svg("rect", { x: lx, y: 4, width: 12, height: 12, fill: BARS[k][2] }, s);
      VK.text(s, lx + 17, 14, BARS[k][1], { "class": "vt" });
      lx += 190;
    }
    host.innerHTML = "";
    host.appendChild(s);
  }

  function h1chart(host, res) {
    var rows = [["France (269 tiles)", res.fr.h1.tile_masked], ["Austria, French settings (280 tiles)", res.at.h1.T.tile_masked]];
    var W = 520, rowH = 70, top = 24, left = 20, right = 24, bottom = 54;
    var H = top + rows.length * rowH + bottom;
    var x = VK.linear(0, 0.2, left, W - right), t, i;
    var s = VK.svg("svg", { "class": "viz-svg", viewBox: "0 0 " + W + " " + H, role: "img" });
    for (t = 0; t <= 0.20001; t += 0.05) {
      VK.svg("line", { "class": "vgrid", x1: x(t), x2: x(t), y1: top - 6, y2: H - bottom }, s);
      VK.text(s, x(t), H - bottom + 16, VK.fmt(t, 2), { "text-anchor": "middle", "class": "vt vt-axis" });
    }
    VK.svg("line", { x1: x(0), x2: x(0), y1: top - 10, y2: H - bottom, stroke: "#16261F", "stroke-width": 1.5 }, s);
    VK.text(s, x(0) + 4, top - 12, "no gain", { "class": "vt vt-note" });
    VK.text(s, (left + W - right) / 2, H - 8, "Gain in F1 from six months over one month", { "text-anchor": "middle", "class": "vt vt-note" });
    for (i = 0; i < rows.length; i++) {
      var d = rows[i][1], y = top + i * rowH + 36;
      var g = VK.svg("g", { tabindex: "0" }, s);
      VK.text(s, x(0) + 8, y - 20, rows[i][0], { "class": "vt vt-strong" });
      VK.svg("line", { x1: x(d.lo), x2: x(d.hi), y1: y, y2: y, stroke: "#16261F", "stroke-width": 2 }, g);
      VK.svg("line", { x1: x(d.lo), x2: x(d.lo), y1: y - 6, y2: y + 6, stroke: "#16261F", "stroke-width": 2 }, g);
      VK.svg("line", { x1: x(d.hi), x2: x(d.hi), y1: y - 6, y2: y + 6, stroke: "#16261F", "stroke-width": 2 }, g);
      VK.svg("circle", { cx: x(d.point), cy: y, r: 6, fill: "#24569E" }, g);
      VK.text(s, x(d.point), y + 22, VK.fmt(d.point, 4) + " [" + VK.fmt(d.lo, 4) + ", " + VK.fmt(d.hi, 4) + "]", { "text-anchor": "middle", "class": "vt" });
      VK.tip(g, rows[i][0] + ": gain in F1 " + VK.fmt(d.point, 4) + " [" + VK.fmt(d.lo, 4) + ", " + VK.fmt(d.hi, 4) + "]");
    }
    host.innerHTML = "";
    host.appendChild(s);
  }

  function sizes(host, found) {
    var W = 900, rowH = 52, top = 40, left = 230, right = 120, H = top + SIZE_ROWS.length * rowH - 10;
    var x = VK.linear(0, 1, left, W - right), i, j;
    var s = VK.svg("svg", { "class": "viz-svg", viewBox: "0 0 " + W + " " + H, role: "img" });
    var defs = VK.svg("defs", {}, s);
    var pat = VK.svg("pattern", { id: "db-hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
    VK.svg("rect", { width: 6, height: 6, fill: "#D6DCD3" }, pat);
    VK.svg("rect", { width: 2, height: 6, fill: "#9AA59E" }, pat);
    var lx = left;
    for (j = 0; j < CLASSES.length; j++) {
      VK.svg("rect", { x: lx, y: 6, width: 12, height: 12, fill: CLASSES[j][2], stroke: "#8A948E", "stroke-width": 0.5 }, s);
      VK.text(s, lx + 17, 16, CLASSES[j][1], { "class": "vt" });
      lx += 128;
    }
    for (i = 0; i < SIZE_ROWS.length; i++) {
      var row = found[SIZE_ROWS[i][0]];
      if (!row) { continue; }
      var y = top + i * rowH, acc = 0;
      VK.text(s, left - 10, y + 22, row.label || SIZE_ROWS[i][1], { "text-anchor": "end", "class": "vt vt-strong" });
      for (j = 0; j < CLASSES.length; j++) {
        var share = row.area_share[j];
        var g = VK.svg("g", { tabindex: "0" }, s);
        VK.svg("rect", { x: x(acc), y: y + 6, width: Math.max(0, x(acc + share) - x(acc)), height: 28, fill: CLASSES[j][2] }, g);
        VK.tip(g, (row.label || SIZE_ROWS[i][1]) + ", " + CLASSES[j][1] + ": " + VK.fmt(share * 100, 1) + " % of mapped area");
        acc += share;
      }
      var small = (row.area_share[0] + row.area_share[1]) * 100;
      VK.text(s, x(1) + 8, y + 24, "under 2 ha: " + VK.fmt(small, 1) + " %", { "class": "vt vt-strong" });
    }
    host.innerHTML = "";
    host.appendChild(s);
  }

  function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

  function links(host, cfg, runs, found) {
    var byId = {}, base = cfg.getAttribute("data-map"), a6 = cfg.getAttribute("data-a6");
    runs.forEach(function (r) { byId[r.run_id] = r; });
    var cards = [];
    var val = null;
    runs.forEach(function (r) { if (r.split === "val") { val = r; } });
    if (val) { cards.push({ run: val, title: "France", note: "Validation tiles (used to choose settings, not a result)", cmp: "A1&r=A6", img: a6 }); }
    var at = null;
    runs.forEach(function (r) { if (r.split === "at-test") { at = r; } });
    if (at) { cards.push({ run: at, title: "Austria", note: "Test tiles with map layers", cmp: "A1^T&r=A6^T" }); }
    [["pk", "Punjab, 6 tiles (unscored)"], ["block-fr", "Beauce, France"], ["block-at", "Marchfeld, Austria"], ["block-pk", "Sahiwal, Punjab"]].forEach(function (p) {
      var row = found[p[0]];
      if (row && byId[row.run_id]) { cards.push({ run: byId[row.run_id], title: p[1], note: "unscored", unscored: true }); }
    });
    host.innerHTML = cards.map(function (c) {
      var u = base + "?run=" + encodeURIComponent(c.run.run_id);
      var thumb = c.img ? "<img src=\"" + esc(c.img) + "\" alt=\"Fields found in a France tile\">" : esc(c.title);
      return "<div class=\"db-link\"><div class=\"db-thumb\">" + thumb + "</div><div class=\"db-body\"><h3>" + esc(c.title) + (c.unscored ? " <span class=\"db-tag\">unscored</span>" : "") + "</h3><p>" + esc(c.note) + "</p>" +
        "<a href=\"" + esc(u) + "\">Open map</a>" +
        (c.cmp ? "<a href=\"" + esc(u + "#mode=side&l=" + c.cmp) + "\">Compare one vs six months</a>" : "") + "</div></div>";
    }).join("");
  }

  function init() {
    var cfg = document.getElementById("db-cfg");
    if (!cfg || !window.VK) { return; }
    var resUrl = cfg.getAttribute("data-results"), regUrl = cfg.getAttribute("data-regions"), runUrl = cfg.getAttribute("data-runs");
    function set(id, v) { var e = document.getElementById(id); if (e) { e.textContent = v; } }
    VK.getJSON(resUrl).then(function (res) {
      set("n-tiles", VK.thousands(res.fr.n_tiles + res.at.n_tiles));
      set("n-tiles-sub", "France " + res.fr.n_tiles + " · Austria " + res.at.n_tiles);
      set("n-parcels", VK.thousands(res.fr.n_parcels));
      scores(document.getElementById("db-scores"), res.fr);
      h1chart(document.getElementById("db-h1"), res);
    }).catch(function () {});
    VK.getJSON(regUrl).then(function (reg) {
      var found = {};
      reg.groups.forEach(function (g) { g.rows.forEach(function (r) { if (EXCLUDE.indexOf(r.key) < 0) { found[r.key] = r; } }); });
      var tot = 0;
      ["block-fr", "block-at", "block-pk"].forEach(function (k) { if (found[k]) { tot += found[k].n_segments; } });
      set("n-found", VK.thousands(tot));
      sizes(document.getElementById("db-sizes"), found);
      VK.getJSON(runUrl).then(function (r) { links(document.getElementById("db-links"), cfg, r.runs || [], found); }).catch(function () {});
    }).catch(function () {});
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", init); } else { init(); }
})();
