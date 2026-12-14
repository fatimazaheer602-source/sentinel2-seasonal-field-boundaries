/* Small hand-written SVG helpers for the charts (ES5, no library, no network). */
(function (root) {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var tipEl = null;

  function svg(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag), k;
    if (attrs) { for (k in attrs) { if (Object.prototype.hasOwnProperty.call(attrs, k) && attrs[k] !== null && attrs[k] !== undefined) { e.setAttribute(k, attrs[k]); } } }
    if (parent) { parent.appendChild(e); }
    return e;
  }
  function text(parent, x, y, str, attrs) {
    var a = { x: x, y: y, "class": "vt" };
    var k;
    if (attrs) { for (k in attrs) { if (Object.prototype.hasOwnProperty.call(attrs, k)) { a[k] = attrs[k]; } } }
    var t = svg("text", a, parent);
    t.textContent = str;
    return t;
  }
  function linear(d0, d1, r0, r1) {
    return function (v) { return r0 + (v - d0) / (d1 - d0) * (r1 - r0); };
  }
  function logScale(d0, d1, r0, r1) {
    var l0 = Math.log(d0), l1 = Math.log(d1);
    return function (v) { return r0 + (Math.log(Math.max(v, d0 * 0.0001)) - l0) / (l1 - l0) * (r1 - r0); };
  }
  function fmt(v, d) { return (v === null || v === undefined || isNaN(v)) ? "n/a" : Number(v).toFixed(d === undefined ? 4 : d); }
  function thousands(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }

  function tooltip() {
    if (!tipEl) {
      tipEl = document.createElement("div");
      tipEl.className = "viz-tip";
      tipEl.setAttribute("role", "tooltip");
      tipEl.hidden = true;
      document.body.appendChild(tipEl);
    }
    return tipEl;
  }
  function showTip(msg, cx, cy) {
    var t = tooltip();
    t.textContent = msg;
    t.hidden = false;
    var w = t.offsetWidth, h = t.offsetHeight;
    var x = Math.min(Math.max(8, cx + 14), window.innerWidth - w - 8);
    var y = cy - h - 12 < 8 ? cy + 18 : cy - h - 12;
    t.style.left = x + "px";
    t.style.top = y + "px";
  }
  function hideTip() { if (tipEl) { tipEl.hidden = true; } }

  /* Give a mark a tooltip on hover and on keyboard focus, and the same text as its accessible name. */
  function tip(el, msg) {
    el.setAttribute("tabindex", "0");
    el.setAttribute("aria-label", msg);
    el.addEventListener("mousemove", function (e) { showTip(msg, e.clientX, e.clientY); });
    el.addEventListener("mouseleave", hideTip);
    el.addEventListener("focus", function () {
      var r = el.getBoundingClientRect();
      showTip(msg, r.left + r.width / 2, r.top);
    });
    el.addEventListener("blur", hideTip);
    el.addEventListener("keydown", function (e) { if (e.key === "Escape") { hideTip(); } });
  }
  /* An invisible hit target (at least 16 px across) over a mark. */
  function hit(parent, cx, cy, msg, r) {
    var c = svg("circle", { cx: cx, cy: cy, r: r || 10, fill: "transparent", "class": "hit" }, parent);
    tip(c, msg);
    return c;
  }
  function hitRect(parent, x, y, w, h, msg) {
    var c = svg("rect", { x: x, y: y, width: Math.max(w, 16), height: Math.max(h, 16), fill: "transparent", "class": "hit" }, parent);
    tip(c, msg);
    return c;
  }
  function xAxis(g, scale, ticks, y, labelFn, opts) {
    opts = opts || {};
    var i, v, x;
    for (i = 0; i < ticks.length; i++) {
      v = ticks[i];
      x = scale(v);
      if (opts.grid) { svg("line", { x1: x, x2: x, y1: opts.grid[0], y2: opts.grid[1], "class": "vgrid" }, g); }
      svg("line", { x1: x, x2: x, y1: y, y2: y + 4, "class": "vaxis" }, g);
      text(g, x, y + 17, labelFn ? labelFn(v) : String(v), { "text-anchor": "middle" });
    }
  }
  function yAxis(g, scale, ticks, x, labelFn, opts) {
    opts = opts || {};
    var i, v, y;
    for (i = 0; i < ticks.length; i++) {
      v = ticks[i];
      y = scale(v);
      if (opts.grid) { svg("line", { x1: opts.grid[0], x2: opts.grid[1], y1: y, y2: y, "class": "vgrid" }, g); }
      svg("line", { x1: x - 4, x2: x, y1: y, y2: y, "class": "vaxis" }, g);
      text(g, x - 8, y + 4, labelFn ? labelFn(v) : String(v), { "text-anchor": "end" });
    }
  }
  /* Build a plain <table> inside a <details>; rows is an array of arrays of strings. */
  function table(parent, summary, head, rows) {
    var d = document.createElement("details");
    d.className = "viz-table";
    var s = document.createElement("summary");
    s.textContent = summary;
    d.appendChild(s);
    var wrap = document.createElement("div");
    wrap.className = "table-scroll";
    var t = document.createElement("table");
    t.className = "data";
    var th = "<thead><tr>" + head.map(function (h, i) { return "<th" + (i ? ' class="n"' : "") + ">" + h + "</th>"; }).join("") + "</tr></thead>";
    var tb = "<tbody>" + rows.map(function (r) { return "<tr>" + r.map(function (c, i) { return "<td" + (i ? ' class="n"' : "") + ">" + c + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody>";
    t.innerHTML = th + tb;
    wrap.appendChild(t);
    d.appendChild(wrap);
    parent.appendChild(d);
    return d;
  }
  function getJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) { throw new Error(url + " " + r.status); } return r.json(); });
  }
  root.VK = { svg: svg, text: text, linear: linear, log: logScale, fmt: fmt, thousands: thousands, tip: tip, hit: hit,
              hitRect: hitRect, xAxis: xAxis, yAxis: yAxis, table: table, getJSON: getJSON, hideTip: hideTip, show: showTip };
})(window);
