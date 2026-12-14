/* Charts of "How it works". Hand-drawn SVG from two JSON files served by this site (no library, no network). */
(function () {
  "use strict";
  var VK = window.VK;
  var C = { A6: "#257de0", A1: "#f47230", C6: "#00b894", grey: "#8A958E", ink: "#16261F", violet: "#6a4ce2", yellow: "#f2a600",
            yellowEdge: "#B37A00", ctx: "#9AA59E" };
  var MONTH_FULL = ["March", "April", "May", "June", "July", "August"];
  var MONTH_ABBR = ["Mar", "Apr", "May", "Jun", "Jul", "Aug"];

  function mk(host, w, h, label) {
    var s = VK.svg("svg", { viewBox: "0 0 " + w + " " + h, "class": "viz-svg", role: "group", "aria-label": label, preserveAspectRatio: "xMidYMid meet" });
    host.appendChild(s);
    return s;
  }
  function bodyOf(h) { var e = h; while (e && !(e.classList && e.classList.contains("viz-body"))) { e = e.parentNode; } return e || h.parentNode; }
  function fx(v, d) { return VK.fmt(v, d === undefined ? 4 : d); }
  /* Push labels apart vertically (each item: {y, t}); keeps at least `gap` between neighbours. */
  function spread(items, gap, lo, hi) {
    items.sort(function (a, b) { return a.y - b.y; });
    var i;
    for (i = 1; i < items.length; i++) { if (items[i].y - items[i - 1].y < gap) { items[i].y = items[i - 1].y + gap; } }
    if (items.length && items[items.length - 1].y > hi) {
      items[items.length - 1].y = hi;
      for (i = items.length - 2; i >= 0; i--) { if (items[i + 1].y - items[i].y < gap) { items[i].y = items[i + 1].y - gap; } }
    }
    if (items.length && items[0].y < lo) { items[0].y = lo; }
    return items;
  }
  function legendRow(g, x, y, items) {
    var cx = x;
    items.forEach(function (it) {
      if (it.line) { VK.svg("line", { x1: cx, x2: cx + 22, y1: y - 4, y2: y - 4, stroke: it.color, "stroke-width": 2 }, g); cx += 28; }
      else { VK.svg("rect", { x: cx, y: y - 11, width: 12, height: 12, rx: 2, fill: it.color }, g); cx += 18; }
      VK.text(g, cx, y, it.label, {});
      cx += it.label.length * 6.6 + 18;
    });
  }

  /* ---------------------------------------------------------------- Figure 1 and 4: place the a / b letters */
  function placeLetters(m) {
    Array.prototype.forEach.call(document.querySelectorAll("[data-ab]"), function (el) {
      var p = m.pair[el.getAttribute("data-ab")].xy;
      el.style.left = (p[0] * 100) + "%";
      el.style.top = (p[1] * 100) + "%";
    });
  }

  /* ---------------------------------------------------------------- Figure 2: two neighbours across the season */
  function season(host, m) {
    var W = 640, H = 340, L = 56, R = 138, T = 34, B = 52, pw = W - L - R, ph = H - T - B;
    var s = mk(host, W, H, "Line chart: mean NDVI of segments a and b, March to August 2019");
    var x = function (i) { return L + i * pw / 5; };
    var y = VK.linear(0.3, 1.0, T + ph, T);
    var a = m.pair.a, b = m.pair.b, i;
    var g = VK.svg("g", null, s);
    var step = pw / 5;
    VK.svg("rect", { x: x(4) - step / 2, y: T, width: step, height: ph, fill: "#F0F2EC" }, g);
    VK.yAxis(g, y, [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], L, function (v) { return v.toFixed(1); }, { grid: [L, L + pw] });
    VK.svg("line", { x1: L, x2: L + pw, y1: T + ph, y2: T + ph, "class": "vaxis" }, g);
    for (i = 0; i < 6; i++) {
      VK.svg("line", { x1: x(i), x2: x(i), y1: T + ph, y2: T + ph + 4, "class": "vaxis" }, g);
      VK.text(g, x(i), T + ph + 18, MONTH_ABBR[i], { "text-anchor": "middle" });
    }
    VK.text(g, L + pw / 2, T + ph + 40, "Month (2019 composite)", { "text-anchor": "middle", "class": "vt vt-axis" });
    VK.text(g, 14, T + ph / 2, "Mean NDVI of the segment (unitless)", { "text-anchor": "middle", transform: "rotate(-90 14 " + (T + ph / 2) + ")", "class": "vt vt-axis" });
    VK.text(g, x(4), T + 14, "A1 sees only this month", { "text-anchor": "middle", "class": "vt vt-note" });
    legendRow(s, L, 16, [{ color: C.violet, label: "a" }, { color: C.yellow, label: "b" }, { color: C.ctx, label: "other neighbours", line: true }]);
    var ctxPath = function (c) { return c.mean.map(function (v, k) { return (k ? "L" : "M") + x(k) + " " + y(v); }).join(""); };
    m.context.forEach(function (c) { VK.svg("path", { d: ctxPath(c), fill: "none", stroke: C.ctx, "stroke-width": 1.5, "stroke-linejoin": "round" }, g); });
    [[a, C.violet, null], [b, C.yellow, C.yellowEdge]].forEach(function (z) {
      var seg = z[0], col = z[1], edge = z[2], up = [], dn = [];
      for (i = 0; i < 6; i++) { up.push(x(i) + " " + y(Math.min(1, seg.mean[i] + seg.sd[i]))); dn.unshift(x(i) + " " + y(Math.max(0.3, seg.mean[i] - seg.sd[i]))); }
      VK.svg("path", { d: "M" + up.join("L") + "L" + dn.join("L") + "Z", fill: col, "fill-opacity": 0.15 }, g);
      VK.svg("path", { d: seg.mean.map(function (v, k) { return (k ? "L" : "M") + x(k) + " " + y(v); }).join(""), fill: "none", stroke: col, "stroke-width": 2, "stroke-linejoin": "round" }, g);
      for (i = 0; i < 6; i++) { VK.svg("circle", { cx: x(i), cy: y(seg.mean[i]), r: 4, fill: col, stroke: edge || "#fff", "stroke-width": edge ? 1 : 2 }, g); }
    });
    var gap = Math.abs(a.mean[4] - b.mean[4]);
    VK.text(g, x(4), T + 30, fx(a.mean[4], 3) + " vs " + fx(b.mean[4], 3), { "text-anchor": "middle", "class": "vt vt-note vt-strong" });
    var labs = [{ y: y(a.mean[5]), t: "a (" + (a.px / 100).toFixed(1) + " ha)", c: C.ink }, { y: y(b.mean[5]), t: "b (" + (b.px / 100).toFixed(1) + " ha)", c: C.ink },
                { y: y(m.context[0].mean[5]), t: "other neighbours", c: "#4A5A52" }];
    spread(labs, 15, T + 6, T + ph - 4).forEach(function (l) { VK.text(g, x(5) + 12, l.y + 4, l.t, { fill: l.c }); });
    // hover: one column per month with a crosshair
    var cross = VK.svg("line", { x1: 0, x2: 0, y1: T, y2: T + ph, stroke: C.ink, "stroke-width": 1, "stroke-dasharray": "3 3", visibility: "hidden" }, g);
    for (i = 0; i < 6; i++) {
      (function (k) {
        var r = VK.hitRect(g, x(k) - step / 2, T, step, ph,
          MONTH_FULL[k] + ": a " + fx(a.mean[k], 3) + " ± " + fx(a.sd[k], 3) + ", b " + fx(b.mean[k], 3) + " ± " + fx(b.sd[k], 3) +
          ", gap " + fx(Math.abs(a.mean[k] - b.mean[k]), 3));
        r.addEventListener("mouseenter", function () { cross.setAttribute("x1", x(k)); cross.setAttribute("x2", x(k)); cross.setAttribute("visibility", "visible"); });
        r.addEventListener("focus", function () { cross.setAttribute("x1", x(k)); cross.setAttribute("x2", x(k)); cross.setAttribute("visibility", "visible"); });
        r.addEventListener("mouseleave", function () { cross.setAttribute("visibility", "hidden"); });
        r.addEventListener("blur", function () { cross.setAttribute("visibility", "hidden"); });
      })(i);
    }
    var rows = [];
    for (i = 0; i < 6; i++) { rows.push([MONTH_FULL[i], fx(a.mean[i], 3), fx(a.sd[i], 3), fx(b.mean[i], 3), fx(b.sd[i], 3)]); }
    VK.table(bodyOf(host), "Numbers", ["Month (2019)", "a mean", "a SD", "b mean", "b SD"], rows);
    void gap;
  }

  /* ---------------------------------------------------------------- Figure 3: Ward merge curve */
  function mergeCurve(host, mg, opts) {
    var W = 720, H = 400, L = 70, R = 26, T = 22, B = 56, pw = W - L - R, ph = H - T - B;
    var nmax = mg.n_sp;
    var s = mk(host, W, H, "Log-log chart: Ward merge cost against the number of segments left");
    var x = VK.log(1, nmax, L + pw, L), y = VK.log(1e-6, 1e3, T + ph, T);
    var g = VK.svg("g", null, s), i;
    var ys = [1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1, 10, 100, 1000];
    var yl = { 1e-6: "1e-6", 1e-5: "1e-5", 1e-4: "1e-4", 1e-3: "1e-3", 0.01: "0.01", 0.1: "0.1", 1: "1", 10: "10", 100: "100", 1000: "1000" };
    VK.yAxis(g, y, ys, L, function (v) { return yl[v]; }, { grid: [L, L + pw] });
    var xs = [10000, 1000, 100, 10, 1].filter(function (v) { return v <= nmax; });
    VK.xAxis(g, x, xs, T + ph, function (v) { return VK.thousands(v); }, { grid: [T, T + ph] });
    VK.svg("line", { x1: L, x2: L + pw, y1: T + ph, y2: T + ph, "class": "vaxis" }, g);
    VK.text(g, L + pw / 2, H - 10, "Segments left after the merge (log scale)", { "text-anchor": "middle", "class": "vt vt-axis" });
    VK.text(g, 14, T + ph / 2, "Ward merge cost Δ (log scale, mean squared NDVI difference × pixels)", { "text-anchor": "middle", transform: "rotate(-90 14 " + (T + ph / 2) + ")", "class": "vt vt-axis" });
    var pts = [];
    mg.envelope.forEach(function (e) {
      var lo = Math.max(e[1], 1e-6), hi = Math.max(e[2], lo * 1.0001);
      VK.svg("line", { x1: x(e[0]), x2: x(e[0]), y1: y(lo), y2: y(hi), stroke: "#C9D0C6", "stroke-width": 1 }, g);
      pts.push({ px: x(e[0]), msg: "Between " + VK.thousands(e[0] * 0.99) + " and " + VK.thousands(e[0] * 1.01) + " segments left: merge costs from " + e[1].toPrecision(3) + " to " + e[2].toPrecision(3), kind: "env" });
    });
    mg.exact_tail.forEach(function (t, ti) {
      VK.svg("circle", { cx: x(t[0]), cy: y(Math.max(t[1], 1e-6)), r: 1.5, fill: C.grey }, g);
      pts.push({ px: x(t[0]), msg: "After this merge: " + t[0] + " segments; cost " + t[1].toPrecision(4), kind: "tail" });
      if (ti % 25 === 0) { VK.hit(g, x(t[0]), y(Math.max(t[1], 1e-6)), "After this merge: " + t[0] + " segments; cost " + t[1].toPrecision(4), 8); }  // keyboard stops, every 25th tail merge
    });
    // tau line
    var yt = y(mg.tau);
    VK.svg("line", { x1: L, x2: L + pw, y1: yt, y2: yt, stroke: C.ink, "stroke-width": 1.5, "stroke-dasharray": "6 4" }, g);
    var tl = VK.text(g, L + 6, yt - 6, "τ = " + fx(mg.tau, 4) + (opts.frozen ? " (frozen)" : ""), { "class": "vt vt-strong" });
    VK.tip(tl, "Merge threshold tau = " + fx(mg.tau, 4));
    // the stop
    var sx = x(mg.segments_at_stop), sy = y(mg.cost_first_not_done);
    VK.svg("line", { x1: sx, x2: sx, y1: sy, y2: T + ph, stroke: C.ink, "stroke-width": 1, "stroke-dasharray": "2 3" }, g);
    VK.svg("circle", { cx: sx, cy: sy, r: 5, fill: C.ink, stroke: "#fff", "stroke-width": 2 }, g);
    var lab = VK.text(g, sx - 12, sy - 40, "first merge costing ≥ τ: not done", { "text-anchor": "end", "class": "vt vt-strong" });
    VK.text(g, sx - 12, sy - 25, "→ " + mg.segments_at_stop + " segments", { "text-anchor": "end", "class": "vt vt-strong" });
    void lab;
    var st = VK.hit(g, sx, sy, "The stop: the next merge would cost " + fx(mg.cost_first_not_done, 4) + ", which is at least tau (" + fx(mg.tau, 4) + "), so the replay ends with " + mg.segments_at_stop + " segments. The last merge made cost " + fx(mg.cost_last_done, 4) + ".", 12);
    void st;
    // hover anywhere: nearest mark by x
    var area = VK.svg("rect", { x: L, y: T, width: pw, height: ph, fill: "transparent" }, g);
    area.addEventListener("mousemove", function (e) {
      var r = s.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, best = null, d, bd = 1e9;
      pts.forEach(function (p) { d = Math.abs(p.px - px); if (d < bd) { bd = d; best = p; } });
      if (best) { VK.show(best.msg, e.clientX, e.clientY); }
    });
    area.addEventListener("mouseleave", VK.hideTip);
    VK.table(bodyOf(host), "Numbers", ["Quantity", "Value"], [
      ["Superpixels at the start", VK.thousands(mg.n_sp)], ["Merges in the full replay", VK.thousands(mg.K)],
      ["Merge threshold τ", fx(mg.tau, 4)], ["Segments at the stop", String(mg.segments_at_stop)],
      ["Cost of the last merge made", fx(mg.cost_last_done, 4)], ["Cost of the first merge not made", fx(mg.cost_first_not_done, 4)],
      ["Merges cheaper than the one before", VK.thousands(mg.n_decreases)]]);
  }

  /* ---------------------------------------------------------------- shared: dot-and-whisker helpers */
  function whisker(g, x, yy, lo, hi, col, w) {
    VK.svg("line", { x1: x(lo), x2: x(hi), y1: yy, y2: yy, stroke: col, "stroke-width": w || 2 }, g);
    VK.svg("line", { x1: x(lo), x2: x(lo), y1: yy - 3, y2: yy + 3, stroke: col, "stroke-width": w || 2 }, g);
    VK.svg("line", { x1: x(hi), x2: x(hi), y1: yy - 3, y2: yy + 3, stroke: col, "stroke-width": w || 2 }, g);
  }
  function colourOf(a) { return C[a] || C.grey; }

  /* ---------------------------------------------------------------- Figure 5: object F1 per arm */
  function f1Chart(host, R) {
    var rowH = 22, LBL = 178, PW = 272, GAP = 56, T = 54;
    var rows = [], h = T;
    R.groups.forEach(function (gr) { rows.push({ head: gr.title }); gr.arms.forEach(function (a) { rows.push({ arm: a }); }); });
    var H = T + rows.length * rowH + 58, W = LBL + 2 * (PW + GAP);
    var s = mk(host, W, H, "Dot-and-whisker chart: object F1 per method, masked and unmasked, France test");
    var g = VK.svg("g", null, s);
    var panels = [{ key: "masked", title: "Masked object F1", x0: LBL }, { key: "unmasked", title: "Unmasked object F1", x0: LBL + PW + GAP }];
    var ticks = [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35];
    var lh = {};
    panels.forEach(function (p) {
      var x = VK.linear(0, 0.35, p.x0, p.x0 + PW);
      VK.text(g, p.x0, 22, p.title, { "class": "vt vt-title" });
      VK.xAxis(g, x, ticks, H - 46, function (v) { return v.toFixed(2); }, { grid: [T - 10, H - 46] });
      VK.svg("line", { x1: p.x0, x2: p.x0 + PW, y1: H - 46, y2: H - 46, "class": "vaxis" }, g);
      VK.text(g, p.x0 + PW / 2, H - 8, "Object F1 (0 to 1; 1 = perfect)", { "text-anchor": "middle", "class": "vt vt-axis" });
      var yy = T;
      rows.forEach(function (r) {
        var cy = yy + rowH / 2;
        if (!r.head) {
          var a = r.arm, d = R.fr.arms[a][p.key], col = colourOf(a), hi = !!C[a] && (a === "A6" || a === "A1" || a === "C6");
          whisker(g, x, cy, d[1], d[2], col, 2);
          VK.svg("circle", { cx: x(d[0]), cy: cy, r: 4.5, fill: col, stroke: "#fff", "stroke-width": 2 }, g);
          if (hi) { VK.text(g, x(d[2]) + 8, cy + 4, fx(d[0], 4), { "class": "vt vt-strong" }); }
          VK.hit(g, x(d[0]), cy, a + ", " + p.key + " object F1: " + fx(d[0], 4) + " [" + fx(d[1], 4) + ", " + fx(d[2], 4) + "], TP " + VK.thousands(R.fr.arms[a].TP) + ". " + R.fr.arms[a].flags, 9);
        }
        yy += rowH;
      });
    });
    var yy = T;
    rows.forEach(function (r) {
      var cy = yy + rowH / 2;
      if (r.head) { VK.text(g, 0, cy + 4, r.head.toUpperCase(), { "class": "vt vt-head" }); }
      else {
        var lbl = r.arm === "A6" ? "A6 (our method)" : r.arm;
        VK.text(g, LBL - 12, cy + 4, lbl, { "text-anchor": "end", "class": (C[r.arm] ? "vt vt-strong" : "vt"), fill: C.ink });
        if (C[r.arm]) { VK.svg("rect", { x: 0, y: cy - 5, width: 10, height: 10, rx: 2, fill: C[r.arm] }, g); }
      }
      yy += rowH;
    });
    VK.text(g, LBL + 2 * (PW + GAP) - GAP, 42, "axis cut at 0.35; no method’s F1 exceeds 0.31", { "text-anchor": "end", "class": "vt vt-note" });
    void h; void lh;
  }

  /* ---------------------------------------------------------------- Figure 6: forest plot of the H1 contrast */
  function forest(host, R) {
    var W = 940, rowH = 26, T = 70, LBL = 160, PW = 200, GUT = 96, PANEL = LBL + PW + GUT, GAPP = 28;
    var fr = [["Masked, tile bootstrap", R.fr.h1.tile_masked], ["Masked, block bootstrap", R.fr.h1.block_masked],
              ["Unmasked, tile bootstrap", R.fr.h1.tile_unmasked], ["Unmasked, block bootstrap", R.fr.h1.block_unmasked]];
    var at = function (k) { var d = R.at.h1[k]; return [["Masked, tile bootstrap", d.tile_masked], ["Masked, block bootstrap", d.block_masked], ["Unmasked, tile bootstrap", d.tile_unmasked], ["Unmasked, block bootstrap", d.block_unmasked]]; };
    var nAt = 10, H = T + nAt * rowH + 66;
    var s = mk(host, W, H, "Forest plot: gain of six months over one month, France and Austria");
    var g = VK.svg("g", null, s);
    var ticks = [0, 0.04, 0.08, 0.12, 0.16];
    function panel(x0, title, groups) {
      var x = VK.linear(-0.02, 0.16, x0 + LBL, x0 + LBL + PW);
      VK.text(g, x0, 24, title, { "class": "vt vt-title" });
      var yb = T + nAt * rowH + 6;
      VK.xAxis(g, x, ticks, yb, function (v) { return v.toFixed(2); }, { grid: [T - 8, yb] });
      VK.svg("line", { x1: x0 + LBL, x2: x0 + LBL + PW, y1: yb, y2: yb, "class": "vaxis" }, g);
      VK.text(g, x0 + LBL + PW / 2, yb + 38, "ΔF1 = F1(A6) − F1(A1), object level", { "text-anchor": "middle", "class": "vt vt-axis" });
      VK.svg("line", { x1: x(0), x2: x(0), y1: T - 8, y2: yb, stroke: C.ink, "stroke-width": 2 }, g);
      VK.text(g, x(0) + 4, T - 12, "0 = no difference", { "class": "vt vt-note" });
      var yy = T;
      groups.forEach(function (gr) {
        if (gr.head) { VK.text(g, x0, yy + rowH / 2 + 4, gr.head, { "class": "vt vt-head" }); yy += rowH; }
        gr.rows.forEach(function (r) {
          var cy = yy + rowH / 2, d = r[1];
          VK.text(g, x0 + LBL - 10, cy + 4, r[0], { "text-anchor": "end" });
          whisker(g, x, cy, d.lo, d.hi, C.A6, 2);
          VK.svg("circle", { cx: x(d.point), cy: cy, r: 4.5, fill: C.A6, stroke: "#fff", "stroke-width": 2 }, g);
          VK.text(g, x0 + LBL + PW + 12, cy + 4, "✓ " + d.outcome, { "class": "vt vt-strong" });
          VK.hit(g, x(d.point), cy, title.split(",")[0] + ", " + r[0].toLowerCase() + ": " + fx(d.point, 4) + " [" + fx(d.lo, 4) + ", " + fx(d.hi, 4) + "], " + d.outcome, 9);
          yy += rowH;
        });
      });
    }
    panel(0, "France test, 269 tiles, 95% CI", [{ rows: fr }]);
    panel(PANEL + GAPP, "Austria test, 280 tiles, 97.5% CI (two primary hypotheses)",
          [{ head: "French settings (T)", rows: at("T") }, { head: "Austrian settings (L)", rows: at("L") }]);
  }

  /* ---------------------------------------------------------------- Figure 7: recall by parcel size */
  function recall(host, R, showMore) {
    host.innerHTML = "";
    var W = 720, H = 420, L = 62, Rt = 90, T = 24, B = 92, pw = W - L - Rt, ph = H - T - B;
    var s = mk(host, W, H, "Dot-and-whisker chart: recall by declared-parcel size, France test");
    var g = VK.svg("g", null, s);
    var bins = ["XS", "S", "M", "L"], names = ["XS", "S", "M", "L"], rng = ["under 0.5 ha", "0.5–2 ha", "2–10 ha", "10 ha or more"];
    var arms = showMore ? ["A6", "A1", "C6", "Amean", "B"] : ["A6", "A1", "C6"];
    var off = showMore ? [-24, -12, 0, 12, 24] : [-12, 0, 12];
    var x = function (i) { return L + pw * (i + 0.5) / 4; }, y = VK.linear(0, 0.6, T + ph, T);
    VK.yAxis(g, y, [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6], L, function (v) { return v.toFixed(1); }, { grid: [L, L + pw] });
    VK.svg("line", { x1: L, x2: L + pw, y1: T + ph, y2: T + ph, "class": "vaxis" }, g);
    VK.text(g, 14, T + ph / 2, "Recall: share of declared parcels found (0 to 1)", { "text-anchor": "middle", transform: "rotate(-90 14 " + (T + ph / 2) + ")", "class": "vt vt-axis" });
    bins.forEach(function (b, i) {
      VK.text(g, x(i), T + ph + 20, names[i] + " " + rng[i], { "text-anchor": "middle", "class": "vt vt-strong" });
      VK.text(g, x(i), T + ph + 36, "n = " + VK.thousands(R.fr.n_b[b]), { "text-anchor": "middle" });
    });
    VK.text(g, L + pw / 2, T + ph + 62, "Declared-parcel size class (hectares)", { "text-anchor": "middle", "class": "vt vt-axis" });
    var ends = [];
    arms.forEach(function (a, k) {
      var col = a === "Amean" ? "#B7C0B9" : (a === "B" ? "#6B7770" : colourOf(a)), d, pathD = "";
      bins.forEach(function (b, i) { d = R.fr.recall[a][b]; pathD += (i ? "L" : "M") + (x(i) + off[k]) + " " + y(d[0]); });
      VK.svg("path", { d: pathD, fill: "none", stroke: col, "stroke-width": 1, "stroke-opacity": 0.8 }, g);
      bins.forEach(function (b, i) {
        d = R.fr.recall[a][b];
        var cx = x(i) + off[k];
        VK.svg("line", { x1: cx, x2: cx, y1: y(d[1]), y2: y(d[2]), stroke: col, "stroke-width": 2 }, g);
        VK.svg("line", { x1: cx - 3, x2: cx + 3, y1: y(d[1]), y2: y(d[1]), stroke: col, "stroke-width": 2 }, g);
        VK.svg("line", { x1: cx - 3, x2: cx + 3, y1: y(d[2]), y2: y(d[2]), stroke: col, "stroke-width": 2 }, g);
        VK.svg("circle", { cx: cx, cy: y(d[0]), r: 4.5, fill: col, stroke: "#fff", "stroke-width": 2 }, g);
        VK.hit(g, cx, y(d[0]), a + ", " + names[i] + " (" + rng[i] + "): recall " + fx(d[0], 4) + " [" + fx(d[1], 4) + ", " + fx(d[2], 4) + "]", 9);
      });
      ends.push({ y: y(R.fr.recall[a].L[0]), t: a, c: col });
    });
    spread(ends, 15, T + 8, T + ph).forEach(function (e) { VK.text(g, x(3) + off[off.length - 1] + 22, e.y + 4, e.t, { "class": "vt vt-strong", fill: C.ink }); });
  }

  /* ---------------------------------------------------------------- Figure 8: tiles in the split to tiles scored */
  function funnel(host, R) {
    var W = 800, LBL = 190, maxW = 330, ramp = ["#84b9f3", "#338ced", "#1b64be"], rowH = 30, gapReason = 22, gT = 30;
    var nrows = 0;
    R.funnel.forEach(function (gr) { nrows += 1 + gr.stages.length; });
    var H = 14 + R.funnel.length * (gT + 20) + nrows * 0 + R.funnel.reduce(function (acc, gr) {
      return acc + gr.stages.length * rowH + gr.stages.reduce(function (a2, st, i) { return a2 + (st.drops.length ? gapReason + (st.drops.length > 1 ? 14 : 0) : 0); }, 0);
    }, 0);
    var s = mk(host, W, H, "Bar chart: tiles in each split and tiles scored");
    var g = VK.svg("g", null, s), y = 8;
    var scale = VK.linear(0, 330, 0, maxW);
    R.funnel.forEach(function (gr) {
      VK.text(g, 0, y + 16, gr.title, { "class": "vt vt-title" });
      y += gT;
      gr.stages.forEach(function (st, i) {
        VK.text(g, LBL - 10, y + 17, st.label, { "text-anchor": "end" });
        var w = scale(st.n), rect = VK.svg("rect", { x: LBL, y: y + 3, width: w, height: 20, rx: 3, fill: ramp[i === gr.stages.length - 1 ? 2 : Math.min(i, 1)] }, g);
        VK.tip(rect, gr.title + ": " + st.label + ", " + st.n + " tiles");
        VK.text(g, LBL + w + 8, y + 18, String(st.n), { "class": "vt vt-strong" });
        y += rowH;
        if (st.drops.length) {
          var txt = st.drops.map(function (d) { return "−" + d[1] + " " + d[0]; }).join("  ·  ");
          VK.text(g, LBL + 4, y + 8, "↓ " + txt, { "class": "vt vt-note" });
          y += gapReason + (st.drops.length > 1 ? 14 : 0);
        }
      });
      y += 20;
    });
    s.setAttribute("viewBox", "0 0 " + W + " " + (y + 4));
    VK.text(g, LBL, y - 6, "Each bar is a number of 2.56 km tiles.", { "class": "vt vt-note" });
    var rows = [];
    R.funnel.forEach(function (gr) { gr.stages.forEach(function (st) { rows.push([gr.title, st.label, String(st.n), st.drops.map(function (d) { return "−" + d[1] + " " + d[0]; }).join("; ") || "—"]); }); });
    VK.table(bodyOf(host), "Numbers", ["Set", "Stage", "Tiles", "Then removed"], rows);
  }

  /* ---------------------------------------------------------------- start */
  function failNote(host, err) {
    host.innerHTML = '<p class="viz-fallback">This chart could not be drawn (' + String(err.message || err) + ").</p>";
  }
  function init() {
    var cfg = document.getElementById("viz-cfg");
    if (!cfg || !window.VK) { return; }
    var need = { season: "method", merge: "method", "merge-worked": "method", letters: "method", f1: "results", forest: "results", recall: "results", funnel: "results" };
    var hosts = document.querySelectorAll("[data-viz]");
    var wanted = {};
    Array.prototype.forEach.call(hosts, function (h) { wanted[need[h.getAttribute("data-viz")]] = true; });
    var p = {};
    if (wanted.method) { p.method = VK.getJSON(cfg.getAttribute("data-method")); }
    if (wanted.results) { p.results = VK.getJSON(cfg.getAttribute("data-results")); }
    Array.prototype.forEach.call(hosts, function (h) {
      var kind = h.getAttribute("data-viz");
      p[need[kind]].then(function (d) {
        if (kind === "season") { season(h, d); }
        else if (kind === "merge") { mergeCurve(h, d.merge, { frozen: true }); }
        else if (kind === "merge-worked") { mergeCurve(h, d.merge_worked, { frozen: false }); }
        else if (kind === "letters") { placeLetters(d); }
        else if (kind === "f1") { f1Chart(h, d); }
        else if (kind === "forest") { forest(h, d); }
        else if (kind === "recall") {
          recall(h, d, false);
          var cb = document.getElementById("recall-more");
          if (cb) { cb.addEventListener("change", function () { recall(h, d, cb.checked); }); }
        } else if (kind === "funnel") { funnel(h, d); }
      }).catch(function (e) { failNote(h, e); });
    });
  }
  document.addEventListener("DOMContentLoaded", init);
})();
