/* Cookie consent (Consent Mode v2) + lightweight engagement tracking. */
    (function () {
      "use strict";

      var KEY = "ac-consent";
      var banner = document.getElementById("consent");

      function read() {
        try { return localStorage.getItem(KEY); } catch (e) { return null; }
      }

      function store(value) {
        try { localStorage.setItem(KEY, value); } catch (e) {}
      }

      function apply(value) {
        if (typeof window.gtag === "function") {
          window.gtag("consent", "update", {
            ad_storage: value,
            ad_user_data: value,
            ad_personalization: value,
            analytics_storage: value
          });
        }
        if (value === "granted") {
          if (typeof window.loadAnalytics === "function") window.loadAnalytics();
          /* The first page_view was sent cookieless while consent was denied.
             Send it again now that this session can be measured with cookies. */
          if (typeof window.gtag === "function") {
            window.gtag("event", "page_view", {
              page_location: window.location.href,
              page_title: document.title
            });
          }
        }
      }

      function hide() {
        if (!banner) return;
        banner.classList.add("is-hiding");
        window.setTimeout(function () { banner.hidden = true; }, 250);
      }

      if (banner) {
        banner.addEventListener("click", function (event) {
          var btn = event.target.closest("[data-consent]");
          if (!btn) return;
          var value = btn.getAttribute("data-consent");
          store(value);
          apply(value);
          hide();
          if (typeof window.gtag === "function") {
            window.gtag("event", "consent_choice", { choice: value });
          }
        });

        if (read() === null) {
          window.setTimeout(function () { banner.hidden = false; }, 1200);
        }
      }

      /* Outbound + engagement events for Google Analytics. */
      document.addEventListener("click", function (event) {
        var link = event.target.closest && event.target.closest("a[href]");
        if (!link || typeof window.gtag !== "function") return;

        var href = link.getAttribute("href") || "";
        if (/^mailto:/i.test(href)) {
          window.gtag("event", "contact_click", { method: "email" });
          return;
        }
        if (href.indexOf("http") !== 0) return;

        var url;
        try { url = new URL(href); } catch (e) { return; }
        if (url.hostname === window.location.hostname) return;

        var inArticles = !!link.closest("#articles");
        var payload = {
          link_domain: url.hostname,
          link_url: url.href,
          link_text: (link.textContent || "").trim().slice(0, 80)
        };
        var card = link.closest("article");
        if (card) {
          var title = card.querySelector(".card__title");
          if (title) payload.article_title = title.textContent.trim();
        }
        window.gtag("event", inArticles ? "article_click" : "click_outbound", payload);
      }, true);
    })();

document.getElementById("year").textContent = new Date().getFullYear();

/* André Claudino — profile page interactions:
   theme toggle, mobile nav, scroll reveal, animated counters, skill bars,
   Mermaid rendering (re-rendered on theme change) and active-nav highlight. */
(function () {
  "use strict";

  var root = document.documentElement;
  var STORAGE_KEY = "ac-theme";

  /* ---------- Theme ---------- */
  function preferredTheme() {
    try {
      var stored = window.localStorage.getItem(STORAGE_KEY);
      if (stored === "light" || stored === "dark") return stored;
    } catch (e) {
      /* storage unavailable */
    }
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch (e) {
      /* storage unavailable */
    }
    var button = document.getElementById("theme-toggle");
    if (button) {
      button.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
      button.setAttribute("title", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    }
    if (window.mermaid && typeof window.renderMermaid === "function") {
      window.renderMermaid();
    }
  }

  applyTheme(preferredTheme());

  document.addEventListener("DOMContentLoaded", function () {
    var toggle = document.getElementById("theme-toggle");
    if (toggle) {
      toggle.addEventListener("click", function () {
        applyTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
      });
    }

    /* ---------- Mobile nav ---------- */
    var navToggle = document.getElementById("nav-toggle");
    var nav = document.getElementById("nav");
    if (navToggle && nav) {
      navToggle.addEventListener("click", function () {
        var open = nav.classList.toggle("is-open");
        navToggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
      nav.querySelectorAll("a").forEach(function (link) {
        link.addEventListener("click", function () {
          nav.classList.remove("is-open");
          navToggle.setAttribute("aria-expanded", "false");
        });
      });
    }

    /* ---------- Scroll reveal ---------- */
    var reveals = document.querySelectorAll(".reveal");
    var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function animateCount(element) {
      var target = parseFloat(element.getAttribute("data-target")) || 0;
      var prefix = element.getAttribute("data-prefix") || "";
      var suffix = element.getAttribute("data-suffix") || "";
      var decimals = parseInt(element.getAttribute("data-decimals") || "0", 10);
      if (reduceMotion) {
        element.textContent = prefix + target.toFixed(decimals) + suffix;
        return;
      }
      var start = null;
      function step(timestamp) {
        if (!start) start = timestamp;
        var progress = Math.min((timestamp - start) / 1100, 1);
        var eased = 1 - Math.pow(1 - progress, 3);
        element.textContent = prefix + (target * eased).toFixed(decimals) + suffix;
        if (progress < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    }

    function fillBar(bar) {
      var value = bar.getAttribute("data-value") || "0";
      requestAnimationFrame(function () {
        bar.style.width = value + "%";
      });
    }

    if ("IntersectionObserver" in window && !reduceMotion) {
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
            entry.target.querySelectorAll(".js-count").forEach(animateCount);
            entry.target.querySelectorAll(".skillbar__fill").forEach(fillBar);
          });
        },
        { threshold: 0.12 }
      );
      reveals.forEach(function (element) {
        observer.observe(element);
      });
    } else {
      reveals.forEach(function (element) {
        element.classList.add("is-visible");
      });
      document.querySelectorAll(".js-count").forEach(animateCount);
      document.querySelectorAll(".skillbar__fill").forEach(fillBar);
    }

    /* ---------- Active nav link ---------- */
    var sections = Array.prototype.slice.call(document.querySelectorAll("section[id]"));
    var navLinks = Array.prototype.slice.call(document.querySelectorAll('.nav__link[href^="#"]'));
    if (sections.length && navLinks.length && "IntersectionObserver" in window) {
      var spy = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            var id = entry.target.getAttribute("id");
            navLinks.forEach(function (link) {
              link.classList.toggle("is-active", link.getAttribute("href") === "#" + id);
            });
          });
        },
        { rootMargin: "-45% 0px -50% 0px" }
      );
      sections.forEach(function (section) {
        spy.observe(section);
      });
    }
  });

  /* ---------- Mermaid ---------- */
  var diagramSources = [];

  function captureDiagrams() {
    document.querySelectorAll("pre.mermaid").forEach(function (node) {
      diagramSources.push({ node: node, source: node.textContent.trim() });
    });
  }

  function mermaidVariables() {
    var dark = root.getAttribute("data-theme") === "dark";
    return dark
      ? {
          background: "#151519",
          primaryColor: "#2e1a4d",
          primaryTextColor: "#ede9fe",
          primaryBorderColor: "#7c3aed",
          lineColor: "#71717a",
          secondaryColor: "#14263f",
          secondaryTextColor: "#dbeafe",
          secondaryBorderColor: "#3b82f6",
          tertiaryColor: "#0f2e26",
          tertiaryTextColor: "#d1fae5",
          tertiaryBorderColor: "#10b981",
          fontSize: "15px",
          fontFamily: "Inter, system-ui, sans-serif"
        }
      : {
          background: "#ffffff",
          primaryColor: "#ede9fe",
          primaryTextColor: "#3b0764",
          primaryBorderColor: "#7c3aed",
          lineColor: "#a1a1aa",
          secondaryColor: "#dbeafe",
          secondaryTextColor: "#0c4a6e",
          secondaryBorderColor: "#3b82f6",
          tertiaryColor: "#d1fae5",
          tertiaryTextColor: "#064e3b",
          tertiaryBorderColor: "#10b981",
          fontSize: "15px",
          fontFamily: "Inter, system-ui, sans-serif"
        };
  }

  window.renderMermaid = function () {
    if (!window.mermaid) return;
    window.mermaid.initialize({
      startOnLoad: false,
      securityLevel: "loose",
      theme: "base",
      themeVariables: mermaidVariables(),
      flowchart: { curve: "basis", htmlLabels: false },
      sequence: { useMaxWidth: true },
      state: { useMaxWidth: true },
      er: { useMaxWidth: true }
    });
    diagramSources.forEach(function (entry) {
      entry.node.removeAttribute("data-processed");
      entry.node.innerHTML = entry.source;
    });
    try {
      window.mermaid.run({ nodes: diagramSources.map(function (e) { return e.node; }) });
    } catch (e) {
      /* leave sources visible as text if rendering fails */
    }
  };

  function bootMermaid() {
    captureDiagrams();
    function start() {
      if (window.mermaid) {
        window.renderMermaid();
        return;
      }
      // Mermaid may still be loading. Wait briefly; if it never arrives, hide
      // the raw source so no code block is shown.
      var tries = 0;
      var timer = setInterval(function () {
        if (window.mermaid) {
          clearInterval(timer);
          window.renderMermaid();
          return;
        }
        if (++tries > 40) {
          clearInterval(timer);
          document.querySelectorAll("pre.mermaid").forEach(function (node) {
            node.style.display = "none";
          });
        }
      }, 250);
    }
    // Wait for web fonts first: Mermaid measures label widths with the actual
    // font, so the node boxes fit the text instead of overflowing.
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(start);
    } else {
      start();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootMermaid);
  } else {
    bootMermaid();
  }
})();

/* Obfuscated email links: the address is assembled at runtime so scrapers do not see it. */
(function () {
  "use strict";
  document.querySelectorAll("a.js-email").forEach(function (a) {
    var user = a.getAttribute("data-user");
    var domain = a.getAttribute("data-domain");
    if (!user || !domain) return;
    a.setAttribute("href", "mailto:" + user + "@" + domain);
  });
})();
