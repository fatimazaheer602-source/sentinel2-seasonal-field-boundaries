/* "How it works": draws the formulas with the bundled KaTeX (no network) and marks the current section in the contents. */
(function () {
  "use strict";

  function renderMath() {
    var main = document.getElementById("method");
    if (!main || typeof renderMathInElement !== "function") return;
    renderMathInElement(main, {
      delimiters: [{ left: "$$", right: "$$", display: true }, { left: "$", right: "$", display: false }],
      throwOnError: false,
      strict: false,
      errorColor: "#B00020"
    });
    fitEquations();
    main.setAttribute("data-math", main.querySelector(".katex-error") ? "error" : "ok");
  }

  /* A long display formula is shrunk (down to 70%) to fit its box; if it still does not fit it scrolls. */
  function fitEquations() {
    Array.prototype.forEach.call(document.querySelectorAll(".eq .katex-display > .katex"), function (k) {
      var box = k.parentNode, need = box.scrollWidth, have = box.clientWidth;
      if (need > have + 1) k.style.fontSize = Math.max(0.7, (have / need) * 1.08 * 0.98).toFixed(3) + "em";
    });
  }

  /* Column headers follow their numbers: right-aligned when most cells below are numeric. */
  function alignHeaders() {
    Array.prototype.forEach.call(document.querySelectorAll("table.data"), function (t) {
      var ths = t.querySelectorAll("thead th"), rows = t.querySelectorAll("tbody tr");
      Array.prototype.forEach.call(ths, function (th, i) {
        var n = 0;
        Array.prototype.forEach.call(rows, function (r) { var c = r.children[i]; if (c && c.classList.contains("n")) n++; });
        if (i > 0 && rows.length && n / rows.length > 0.6) th.classList.add("n");
      });
    });
  }

  function trackToc() {
    var links = Array.prototype.slice.call(document.querySelectorAll("#toc a"));
    if (!links.length || !("IntersectionObserver" in window)) return;
    var byId = {};
    links.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var targets = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); }).filter(Boolean);
    var current = null;
    function setOn(a) {
      if (current === a) return;
      if (current) current.classList.remove("on");
      current = a;
      if (a) {
        a.classList.add("on");
        var box = document.querySelector(".m-side");
        if (box && box.scrollHeight > box.clientHeight) {
          var r = a.getBoundingClientRect(), b = box.getBoundingClientRect();
          if (r.top < b.top + 30 || r.bottom > b.bottom - 30) box.scrollTop += r.top - b.top - b.height / 3;
        }
      }
    }
    function update() {
      var best = null;
      targets.forEach(function (t) { if (t.getBoundingClientRect().top <= 120) best = t; });
      setOn(best ? byId[best.id] : links[0]);
    }
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (!ticking) { ticking = true; window.requestAnimationFrame(function () { ticking = false; update(); }); }
    }, { passive: true });
    update();
  }

  document.addEventListener("DOMContentLoaded", function () { renderMath(); alignHeaders(); trackToc(); });
  window.addEventListener("resize", function () { if (document.getElementById("method")) { Array.prototype.forEach.call(document.querySelectorAll(".eq .katex-display > .katex"), function (k) { k.style.fontSize = ""; }); fitEquations(); } });
})();
