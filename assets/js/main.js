/* GC.LAB — site script. No tracking, no third-party code. */
(function () {
  "use strict";
  var WHATSAPP = "447407232149";
  var EMAIL = "office@gc-lab.uk";

  document.documentElement.classList.add("js");

  // Mobile menu
  var header = document.querySelector(".site-header");
  var toggle = document.querySelector(".nav-toggle");
  if (header && toggle) {
    toggle.addEventListener("click", function () {
      var open = header.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Print button (checklist page)
  document.querySelectorAll("[data-print]").forEach(function (b) {
    b.addEventListener("click", function () { window.print(); });
  });

  // Footer year
  document.querySelectorAll("[data-year]").forEach(function (el) {
    el.textContent = new Date().getFullYear();
  });

  // Reveal on scroll
  var reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add("in"); });
  }

  // Services: category chips + search
  var svcRoot = document.querySelector("[data-services]");
  if (svcRoot) {
    var chips = document.querySelectorAll("[data-filter]");
    var search = document.getElementById("svc-search");
    var groups = svcRoot.querySelectorAll(".svc-group");
    var empty = document.querySelector(".empty");
    var current = "all";

    var apply = function () {
      var q = (search && search.value || "").trim().toLowerCase();
      var shown = 0;
      groups.forEach(function (g) {
        var inCat = current === "all" || g.id === current;
        var groupShown = 0;
        g.querySelectorAll(".svc").forEach(function (card) {
          var match = inCat && (!q || card.textContent.toLowerCase().indexOf(q) !== -1);
          card.hidden = !match;
          if (match) groupShown++;
        });
        g.hidden = groupShown === 0;
        shown += groupShown;
      });
      if (empty) empty.classList.toggle("show", shown === 0);
    };

    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        current = chip.getAttribute("data-filter");
        chips.forEach(function (c) { c.setAttribute("aria-pressed", c === chip ? "true" : "false"); });
        apply();
      });
    });
    if (search) search.addEventListener("input", apply);

    // Open a category straight from a link like /services#modules
    var hash = location.hash.replace("#", "");
    if (hash) {
      chips.forEach(function (c) { if (c.getAttribute("data-filter") === hash) c.click(); });
    }
  }

  // Reviews: source filter
  var revRoot = document.querySelector("[data-reviews]");
  if (revRoot) {
    var revChips = document.querySelectorAll("[data-source]");
    revChips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        var src = chip.getAttribute("data-source");
        revChips.forEach(function (c) { c.setAttribute("aria-pressed", c === chip ? "true" : "false"); });
        revRoot.querySelectorAll(".review").forEach(function (r) {
          r.hidden = src !== "all" && r.getAttribute("data-from") !== src;
        });
      });
    });
  }

  // Booking form -> WhatsApp or email (nothing is stored on a server)
  var form = document.getElementById("booking");
  if (form) {
    var params = new URLSearchParams(location.search);
    var pre = params.get("service");
    var sel = form.querySelector("#f-service");
    if (pre && sel) {
      for (var i = 0; i < sel.options.length; i++) {
        if (sel.options[i].value.toLowerCase() === pre.toLowerCase()) { sel.selectedIndex = i; break; }
      }
    }
    var date = form.querySelector("#f-date");
    if (date) date.min = new Date().toISOString().slice(0, 10);

    var errorBox = form.querySelector(".form-error");

    var buildMessage = function () {
      var v = function (id) { var el = form.querySelector("#" + id); return el ? el.value.trim() : ""; };
      var loc = form.querySelector("input[name=location]:checked");
      var lines = [
        "Hi GC.LAB, I'd like to book a session.",
        "",
        "Name: " + v("f-name"),
        "Email: " + v("f-email"),
        "Phone: " + v("f-phone"),
        "BMW model: " + v("f-model"),
        "VIN / Reg: " + v("f-vin").toUpperCase(),
        "Service: " + v("f-service"),
        "Where: " + (loc ? loc.value : ""),
        "Preferred slot: " + v("f-date") + " " + v("f-time") + " (" + v("f-tz") + ")"
      ];
      if (v("f-notes")) lines.push("", "Notes: " + v("f-notes"));
      return lines.join("\n");
    };

    var validate = function () {
      var ok = true, first = null;
      form.querySelectorAll("[required]").forEach(function (el) {
        var bad = !el.value.trim();
        if (el.id === "f-vin" && !bad) {
          var id = el.value.trim().replace(/[\s-]/g, "");
          var isVin = /^[A-HJ-NPR-Z0-9]{17}$/i.test(id);
          var isReg = /^[A-Z0-9]{2,10}$/i.test(id) && /[A-Z]/i.test(id) && /[0-9]/.test(id) && id.length < 17;
          bad = !(isVin || isReg);
        }
        if (el.type === "email" && !bad) bad = !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(el.value.trim());
        el.setAttribute("aria-invalid", bad ? "true" : "false");
        if (bad && !first) first = el;
        if (bad) ok = false;
      });
      if (!ok) {
        errorBox.textContent = "Please check the highlighted fields. Enter your registration (e.g. AB12 CDE) or the full 17-character VIN.";
        first.focus();
      } else {
        errorBox.textContent = "";
      }
      return ok;
    };

    form.addEventListener("submit", function (e) { e.preventDefault(); });
    form.querySelectorAll("[data-send]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (!validate()) return;
        var msg = buildMessage();
        if (btn.getAttribute("data-send") === "whatsapp") {
          window.open("https://wa.me/" + WHATSAPP + "?text=" + encodeURIComponent(msg), "_blank", "noopener");
        } else {
          var subject = "Booking request: " + form.querySelector("#f-service").value;
          location.href = "mailto:" + EMAIL + "?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(msg);
        }
      });
    });
  }
})();
