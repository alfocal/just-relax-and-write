(function () {
  "use strict";

  var REPO_URL = "https://github.com/alfocal/just-relax-and-write";
  var APPEARANCES = {
    papel: { label: "Papel", themeColor: "#f6f1e7" },
    sepia: { label: "Sepia", themeColor: "#efe2c6" },
    noche: { label: "Noche", themeColor: "#1d2026" },
  };

  var colorSchemeQuery = window.matchMedia
    ? window.matchMedia("(prefers-color-scheme: dark)")
    : null;
  var manualAppearance = false;
  var currentAppearance =
    document.documentElement.dataset.appearance &&
    APPEARANCES[document.documentElement.dataset.appearance]
      ? document.documentElement.dataset.appearance
      : colorSchemeQuery && colorSchemeQuery.matches
        ? "noche"
        : "papel";

  function applyAppearance(name) {
    if (!APPEARANCES[name]) return;
    currentAppearance = name;
    document.documentElement.dataset.appearance = name;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute("content", APPEARANCES[name].themeColor);
    }
    document
      .querySelectorAll("[data-appearance-option]")
      .forEach(function (btn) {
        var active = btn.dataset.appearanceOption === name;
        btn.classList.toggle("on", active);
        btn.setAttribute("aria-pressed", active ? "true" : "false");
      });
  }

  function renderAppearanceControl() {
    return (
      '<span class="ap-ctl" role="group" aria-label="Apariencia">' +
      Object.keys(APPEARANCES)
        .map(function (key) {
          var label = APPEARANCES[key].label;
          var active = key === currentAppearance;
          return (
            '<button type="button" data-appearance-option="' +
            key +
            '" class="' +
            (active ? "on" : "") +
            '" title="' +
            label +
            '" aria-label="Apariencia ' +
            label +
            '" aria-pressed="' +
            (active ? "true" : "false") +
            '"></button>'
          );
        })
        .join("") +
      "</span>"
    );
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (ch) {
      return {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      }[ch];
    });
  }

  function renderEmptyState(repoUrl) {
    var safeRepoUrl =
      typeof repoUrl === "string" && /^https?:\/\//i.test(repoUrl)
        ? repoUrl
        : REPO_URL;
    return (
      '<header class="c-top sans">' +
      '<a class="c-brand" href="#/">Relax &amp; Write</a>' +
      renderAppearanceControl() +
      "</header>" +
      '<main class="c-page c-portada">' +
      '<div class="c-in">' +
      '<img class="c-emblem" src="favicon.svg" alt="" width="60" height="60">' +
      '<p class="sem">Próximamente</p>' +
      '<h1 class="titulo-vacio">Just Relax and Write</h1>' +
      '<p class="subtitulo">Microrrelatos semanales entre amigos</p>' +
      '<hr class="c-rule">' +
      '<p class="texto c-vacio-nota">Todavía no hemos estrenado el primer reto. Muy pronto aparecerá aquí la primera palabra para empezar a escribir.</p>' +
      '<nav class="c-enlaces sans" aria-label="Enlaces del proyecto">' +
      '<a href="feed.xml">Aviso semanal (Atom)</a>' +
      '<a href="' +
      escapeHtml(safeRepoUrl) +
      '" target="_blank" rel="noopener">Repositorio en GitHub</a>' +
      "</nav>" +
      "</div>" +
      "</main>"
    );
  }

  function bindEvents() {
    document.addEventListener("click", function (event) {
      var btn = event.target.closest("[data-appearance-option]");
      if (!btn) return;
      manualAppearance = true;
      applyAppearance(btn.dataset.appearanceOption);
    });

    if (colorSchemeQuery && colorSchemeQuery.addEventListener) {
      colorSchemeQuery.addEventListener("change", function (event) {
        if (manualAppearance) return;
        applyAppearance(event.matches ? "noche" : "papel");
      });
    }
  }

  function boot() {
    var app = document.getElementById("app");
    if (!app) return;

    applyAppearance(currentAppearance);
    bindEvents();

    fetch("data.json", { cache: "no-cache" })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (catalog) {
        var repoUrl =
          catalog && typeof catalog.repoUrl === "string"
            ? catalog.repoUrl
            : REPO_URL;
        app.innerHTML = renderEmptyState(repoUrl);
      })
      .catch(function () {
        app.innerHTML = renderEmptyState(REPO_URL);
      });
  }

  boot();
})();
