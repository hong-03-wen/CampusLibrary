/* ==========================================================================
   校园图书借阅平台 · 交互层
   只做四件事：滚动状态、入场观察、数字滚动、按钮波纹。
   没有依赖，出错也不影响页面本身可用。
   ========================================================================== */
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.add("js");

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- 1. 顶栏滚动状态 + 阅读进度 ---------- */

  var topbar = document.querySelector(".topbar");

  function onScroll() {
    if (!topbar) return;
    var y = window.pageYOffset || root.scrollTop;
    topbar.classList.toggle("is-scrolled", y > 8);
    var doc = document.documentElement;
    var max = doc.scrollHeight - doc.clientHeight;
    var p = max > 0 ? Math.min(1, y / max) : 0;
    topbar.style.setProperty("--scroll-progress", p.toFixed(4));
  }

  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return;
    ticking = true;
    window.requestAnimationFrame(function () {
      onScroll();
      ticking = false;
    });
  }, { passive: true });
  onScroll();

  /* ---------- 2. 入场观察 ---------- */

  var revealTargets = document.querySelectorAll(
    ".book-grid > .book-card, .stat-card, .section-title, .card-soft, .table-card, .filter-bar, .empty-state"
  );

  if (revealTargets.length) {
    if (reduceMotion || !("IntersectionObserver" in window)) {
      // 不做动画时直接可见
    } else {
      revealTargets.forEach(function (el, i) {
        el.classList.add("reveal");
        // 同一行内的卡片错开 40ms，最多错开 5 个位置，避免"排队"太长
        var delay = (i % 5) * 0.04;
        el.style.setProperty("--reveal-delay", delay.toFixed(2) + "s");
      });

      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        });
      }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });

      revealTargets.forEach(function (el) { io.observe(el); });
    }
  }

  /* ---------- 3. 数字滚动 ---------- */

  function animateNumber(el) {
    var node = null;
    for (var i = 0; i < el.childNodes.length; i++) {
      var n = el.childNodes[i];
      if (n.nodeType === 3 && /\d/.test(n.nodeValue)) { node = n; break; }
    }
    if (!node) return;

    var raw = node.nodeValue;
    var match = raw.match(/^(\s*)([\d,]+)([\s\S]*)$/);
    if (!match) return;

    var target = parseInt(match[2].replace(/,/g, ""), 10);
    if (!isFinite(target) || target <= 0) return;

    var prefix = match[1];
    var suffix = match[3];
    var duration = 720;
    var start = null;

    node.nodeValue = prefix + "0" + suffix;

    function frame(ts) {
      if (start === null) start = ts;
      var t = Math.min(1, (ts - start) / duration);
      // ease-out-quad，跟主题的入场曲线一致
      var eased = 1 - (1 - t) * (1 - t);
      node.nodeValue = prefix + Math.round(target * eased) + suffix;
      if (t < 1) window.requestAnimationFrame(frame);
    }

    window.requestAnimationFrame(frame);
  }

  if (!reduceMotion) {
    var counters = document.querySelectorAll(".stat-card .stat-value, .hero-stats .hero-stat-value");
    if (counters.length && "IntersectionObserver" in window) {
      var seen = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          animateNumber(entry.target);
          seen.unobserve(entry.target);
        });
      }, { threshold: 0.4 });
      counters.forEach(function (el) { seen.observe(el); });
    }
  }

  /* ---------- 4. 按钮波纹 ---------- */

  if (!reduceMotion) {
    document.addEventListener("pointerdown", function (e) {
      var btn = e.target.closest ? e.target.closest(".btn") : null;
      if (!btn || btn.disabled || btn.classList.contains("disabled")) return;

      var rect = btn.getBoundingClientRect();
      var size = Math.max(rect.width, rect.height);
      var ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.width = ripple.style.height = size + "px";
      ripple.style.left = (e.clientX - rect.left - size / 2) + "px";
      ripple.style.top = (e.clientY - rect.top - size / 2) + "px";
      btn.appendChild(ripple);
      ripple.addEventListener("animationend", function () { ripple.remove(); });
    });
  }

  /* ---------- 5. 快捷键："/" 聚焦搜索，Esc 失焦 ---------- */

  var search = document.getElementById("globalSearch");

  if (search) {
    document.addEventListener("keydown", function (e) {
      var tag = (e.target.tagName || "").toLowerCase();
      var typing = tag === "input" || tag === "textarea" || e.target.isContentEditable;

      if (e.key === "/" && !typing) {
        e.preventDefault();
        search.focus();
        search.select();
      }

      if (e.key === "Escape" && document.activeElement === search) {
        search.blur();
      }
    });
  }
})();
