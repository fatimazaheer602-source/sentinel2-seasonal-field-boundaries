/* Overview page charts. Numbers are read from results.json and regions.json; nothing is hard-coded. ES5, offline. */
(function () {
  "use strict";
  var ARMS = [["A6", "Our method (six months)"], ["C6", "Edge baseline (CEWS-inspired)"], ["B", "Boundary-first watershed"], ["A1", "One month only (July)"]];
  var BARS = [["masked", "inside declared farmland", "#24569E"], ["unmasked", "whole tile", "#7FA3D1"]];

  function chart(host, fr) {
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

  function table(host, fr) {
    var h = "<table class=\"data\"><thead><tr><th>Method</th><th>Inside declared farmland: F1 [95 % CI]</th><th>Whole tile: F1 [95 % CI]</th></tr></thead><tbody>";
    ARMS.forEach(function (a) {
      var r = fr.arms[a[0]];
      function c(v) { return VK.fmt(v[0], 4) + " [" + VK.fmt(v[1], 4) + ", " + VK.fmt(v[2], 4) + "]"; }
      h += "<tr><td>" + a[1] + "</td><td>" + c(r.masked) + "</td><td>" + c(r.unmasked) + "</td></tr>";
    });
    host.innerHTML = h + "</tbody></table>";
  }

  function sizes(host, reg) {
    var rows = [["block-fr", "Beauce, France"], ["block-at", "Marchfeld, Austria"], ["block-pk", "Sahiwal, Punjab (unscored)"]];
    var found = {}, W = 460, H = 150, left = 170, right = 40, top = 24;
    reg.groups.forEach(function (g) { g.rows.forEach(function (r) { found[r.key] = r; }); });
    var x = VK.linear(0, 0.3, left, W - right);
    var s = VK.svg("svg", { "class": "viz-svg", viewBox: "0 0 " + W + " " + H, role: "img" });
    VK.text(s, 0, 12, "Share of mapped area in fields under 2 ha", { "class": "vt vt-title" });
    rows.forEach(function (r, i) {
      var row = found[r[0]];
      if (!row) { return; }
      var v = row.area_share[0] + row.area_share[1], y = top + 8 + i * 36;
      var g = VK.svg("g", { tabindex: "0" }, s);
      VK.text(s, left - 8, y + 14, r[1], { "text-anchor": "end", "class": "vt" });
      VK.svg("rect", { x: left, y: y, width: x(v) - left, height: 20, fill: i === 2 ? "#B5651D" : "#24569E" }, g);
      VK.text(s, x(v) + 6, y + 14, VK.fmt(v * 100, 1) + " %", { "class": "vt vt-strong" });
      VK.tip(g, r[1] + ": " + VK.fmt(v * 100, 1) + " % of mapped area is in fields under 2 ha");
    });
    host.innerHTML = "";
    host.appendChild(s);
  }

  function init() {
    var cfg = document.getElementById("ov-cfg");
    if (!cfg || !window.VK) { return; }
    var url = cfg.getAttribute("data-results");
    VK.getJSON(url).then(function (res) {
      chart(document.getElementById("ov-chart"), res.fr);
      table(document.getElementById("ov-table"), res.fr);
    }).catch(function () {});
    VK.getJSON(url.replace("method/results.json", "regions.json")).then(function (reg) {
      sizes(document.getElementById("ov-size"), reg);
    }).catch(function () {});
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", init); } else { init(); }
})();
