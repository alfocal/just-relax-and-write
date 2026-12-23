(function () {
  "use strict";

  var REPO_URL = "https://github.com/alfocal/just-relax-and-write";
  var SITE_URL = "https://alfocal.github.io/just-relax-and-write/";
  var PIXEL_ART_URL = "https://alfocal.github.io/just-relax-and-have-fun/";
  var COPIED_MS = 2000;
  var SITE_TITLE = "Just Relax and Write";
  var WORD_TARGET = 250;
  var SWIPE_MIN = 60;
  var GITHUB_USER = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/;
  var PARTICIPATION_TEMPLATE =
    "---\ntitulo:\naviso:\nnota:\n---\n\nEscribe aquí tu microrrelato (hasta 250 palabras).\n";
  var MONTHS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
  ];
  var APPEARANCES = {
    papel: { label: "Papel", themeColor: "#f6f1e7" },
    sepia: { label: "Sepia", themeColor: "#efe2c6" },
    noche: { label: "Noche", themeColor: "#1d2026" },
  };

  // Claves de localStorage (index.html lee la de Apariencia antes de pintar)
  var STORAGE = {
    appearance: "relax-and-write:apariencia",
    user: "relax-and-write:usuario",
    participationSeen: "relax-and-write:participacion-vista",
  };

  function readStorage(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (e) {
      return null;
    }
  }

  function writeStorage(key, value) {
    try {
      if (value === null || value === "") window.localStorage.removeItem(key);
      else window.localStorage.setItem(key, value);
    } catch (e) {
      // Sin localStorage (modo privado estricto): la elección dura solo esta visita.
    }
  }

  var colorSchemeQuery = window.matchMedia
    ? window.matchMedia("(prefers-color-scheme: dark)")
    : null;
  var savedAppearance = readStorage(STORAGE.appearance);
  var manualAppearance = !!APPEARANCES[savedAppearance];
  var currentAppearance = manualAppearance
    ? savedAppearance
    : colorSchemeQuery && colorSchemeQuery.matches
      ? "noche"
      : "papel";

  var state = {
    catalog: null, // docs/data.json una vez cargado
    repoUrl: REPO_URL,
    siteUrl: SITE_URL,
    book: null, // Cuadernillo visible: { hashes: [], index: n }
    authors: null, // Autores agrupados, calculados una vez por catálogo
    menuOpen: false,
    query: "", // Texto del buscador del menú (#/buscar/<texto>)
    menuReturn: null, // Ruta a la que vuelve el menú al cerrarse tras buscar
    revealed: {}, // Avisos de contenido ya abiertos en esta visita
    participation: null, // Hoja de participación abierta: { week, trigger }
    rendered: false,
  };

  // ---------- Utilidades ----------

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

  // Titular de portada: style.css ajusta el tamaño a su palabra más larga (--letras)
  // para que no se parta, ni en escritorio ni en el móvil.
  function titular(className, text) {
    var letras = String(text).split(/\s+/).reduce(function (max, word) {
      return Math.max(max, Array.from(word).length);
    }, 1);
    return '<h1 class="' + className + '" style="--letras: ' + letras + '">' + escapeHtml(text) + "</h1>";
  }

  function plural(n, singular, pluralForm) {
    return n + " " + (n === 1 ? singular : pluralForm);
  }

  function parseDate(iso) {
    var parts = String(iso).split("-").map(Number);
    return { year: parts[0], month: parts[1] - 1, day: parts[2] };
  }

  function dateRange(week) {
    var a = parseDate(week.startDate);
    var b = parseDate(week.endDate);
    if (a.year !== b.year) {
      return a.day + " de " + MONTHS[a.month] + " de " + a.year + " – " +
        b.day + " de " + MONTHS[b.month] + " de " + b.year;
    }
    if (a.month !== b.month) {
      return a.day + " de " + MONTHS[a.month] + " – " +
        b.day + " de " + MONTHS[b.month] + " de " + b.year;
    }
    return a.day + "–" + b.day + " de " + MONTHS[b.month] + " de " + b.year;
  }

  function weekHash(week) {
    return "#/" + week.id;
  }

  function endHash(week) {
    return "#/" + week.id + "/fin";
  }

  function storyHash(week, story) {
    return "#/" + week.id + "/" + encodeURIComponent(story.author) + "/" +
      encodeURIComponent(story.slug);
  }

  function storyKey(week, story) {
    return week.id + "/" + story.author + "/" + story.slug;
  }

  // URL pública de la página para compartir (`sharePath`), con la carpeta de Autor codificada.
  function shareUrl(item) {
    return state.siteUrl + item.sharePath.split("/").map(encodeURIComponent).join("/");
  }

  function authorHash(author) {
    return "#/autor/" + encodeURIComponent(author.name);
  }

  function authorStoryHash(author, entry) {
    return authorHash(author) + "/" + entry.week.id + "/" + encodeURIComponent(entry.story.slug);
  }

  function guideUrl() {
    return state.repoUrl + "/blob/main/retos/README.md";
  }

  // Usuario de GitHub escrito a mano: sin espacios ni @ inicial; "" si está vacío.
  function cleanUser(value) {
    var user = String(value || "").trim().replace(/^@+/, "");
    if (!user) return { ok: true, user: "" };
    if (user.toLowerCase() === "tu-usuario" || !GITHUB_USER.test(user)) return { ok: false, user: "" };
    return { ok: true, user: user };
  }

  function savedUser() {
    return cleanUser(readStorage(STORAGE.user)).user;
  }

  function participationUrl(week, user) {
    var folder = user === undefined ? savedUser() : user;
    return state.repoUrl + "/new/main/retos/" + week.id +
      "?filename=" + encodeURIComponent((folder || "tu-usuario") + "/mi-microrrelato.md") +
      "&value=" + encodeURIComponent(PARTICIPATION_TEMPLATE);
  }

  // ---------- Apariencia ----------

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
            '<button type="button" data-appearance-option="' + key +
            '" class="' + (active ? "on" : "") +
            '" title="' + label +
            '" aria-label="Apariencia ' + label +
            '" aria-pressed="' + (active ? "true" : "false") +
            '"></button>'
          );
        })
        .join("") +
      "</span>"
    );
  }

  // ---------- Rutas ----------

  function weeks() {
    return (state.catalog && state.catalog.weeks) || [];
  }

  function findWeek(id) {
    return weeks().filter(function (w) {
      return w.id === id;
    })[0];
  }

  // Autores agrupados sin distinguir mayúsculas, con la grafía de su llegada más reciente.
  function authors() {
    if (state.authors && state.authors.catalog === state.catalog) return state.authors.list;
    var groups = {};
    weeks().forEach(function (week) {
      week.stories.forEach(function (story) {
        var key = story.author.toLowerCase();
        if (!groups[key]) groups[key] = { key: key, entries: [] };
        groups[key].entries.push({ week: week, story: story });
      });
    });
    var list = Object.keys(groups).map(function (key) {
      var author = groups[key];
      author.entries.sort(function (a, b) {
        if (a.story.arrivedAt !== b.story.arrivedAt) return a.story.arrivedAt < b.story.arrivedAt ? 1 : -1;
        if (a.week.id !== b.week.id) return a.week.id < b.week.id ? 1 : -1;
        return a.story.filename < b.story.filename ? -1 : a.story.filename > b.story.filename ? 1 : 0;
      });
      author.name = author.entries[0].story.author;
      return author;
    });
    list.sort(function (a, b) {
      return a.name.localeCompare(b.name, "es", { sensitivity: "base" });
    });
    state.authors = { catalog: state.catalog, list: list };
    return list;
  }

  function findAuthor(name) {
    var key = String(name).toLowerCase();
    return authors().filter(function (a) {
      return a.key === key;
    })[0];
  }

  function decode(part) {
    try {
      return decodeURIComponent(part);
    } catch (e) {
      return part;
    }
  }

  // #/  ·  #/<YYYY>/w<WW>  ·  #/<YYYY>/w<WW>/fin  ·  #/<YYYY>/w<WW>/<autor>/<slug>
  // #/autor/<autor>  ·  #/autor/<autor>/<YYYY>/w<WW>/<slug>  ·  #/buscar/<texto>
  function searchQuery(hash) {
    var match = /^#\/?buscar(?:\/(.*))?$/.exec(String(hash || ""));
    return match ? decode(match[1] || "") : null;
  }

  function currentRoute() {
    return routeFor(location.hash);
  }

  function routeFor(hash) {
    var parts = String(hash || "")
      .replace(/^#\/?/, "")
      .split("/")
      .filter(Boolean)
      .map(decode);
    var latest = weeks()[0];
    if (parts[0] === "autor" && parts.length >= 2) {
      var author = findAuthor(parts[1]);
      if (author) {
        var entry = parts.length === 5
          ? author.entries.filter(function (e) {
            return e.week.id === parts[2] + "/" + parts[3] && e.story.slug === parts[4];
          })[0]
          : null;
        return entry ? { author: author, entry: entry } : { author: author };
      }
    }
    if (parts.length >= 2 && /^\d{4}$/.test(parts[0]) && /^w\d{2}$/.test(parts[1])) {
      var week = findWeek(parts[0] + "/" + parts[1]);
      if (week) {
        if (parts.length === 3 && parts[2] === "fin") return { week: week, end: true };
        if (parts.length === 4) {
          var story = week.stories.filter(function (s) {
            return s.author === parts[2] && s.slug === parts[3];
          })[0];
          if (story) return { week: week, story: story };
        }
        return { week: week };
      }
    }
    return latest ? { week: latest } : null;
  }

  function weekBook(route) {
    var week = route.week;
    var hashes = [weekHash(week)]
      .concat(week.stories.map(function (s) {
        return storyHash(week, s);
      }))
      .concat([endHash(week)]);
    var index = 0;
    if (route.story) index = week.stories.indexOf(route.story) + 1;
    else if (route.end) index = hashes.length - 1;
    return { hashes: hashes, index: index };
  }

  function authorBook(route) {
    var author = route.author;
    var hashes = [authorHash(author)].concat(author.entries.map(function (e) {
      return authorStoryHash(author, e);
    }));
    var index = route.entry ? author.entries.indexOf(route.entry) + 1 : 0;
    return { hashes: hashes, index: index };
  }

  function goTo(offset) {
    var book = state.book;
    if (!book || state.menuOpen || state.participation) return;
    var next = book.index + offset;
    if (next < 0 || next >= book.hashes.length) return;
    location.hash = book.hashes[next];
  }

  // ---------- Buscador ----------

  // Minúsculas y sin tildes, conservando la posición de cada carácter original.
  function fold(text) {
    var out = "";
    var positions = [];
    var source = String(text || "");
    for (var i = 0; i < source.length; i++) {
      var piece = source[i].normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      for (var k = 0; k < piece.length; k++) positions.push(i);
      out += piece;
    }
    positions.push(source.length);
    return { text: out, positions: positions };
  }

  // Microrrelatos por título, texto, Autor, Tema o Restricción; y cada Reto por su Tema,
  // su Restricción o su categoría cuando ninguno de sus Microrrelatos ha salido ya.
  function searchArchive(query) {
    var needle = fold(query.trim()).text;
    if (!needle) return [];
    function matches(parts) {
      return fold(parts.join("\n")).text.indexOf(needle) !== -1;
    }
    var found = [];
    weeks().forEach(function (week) {
      var challenge = week.challenge;
      var stories = week.stories.filter(function (story) {
        return matches([story.title, story.plainText, story.author, challenge.theme, challenge.restriction]);
      });
      stories.forEach(function (story) {
        found.push({ week: week, story: story });
      });
      if (!stories.length && matches([challenge.theme, challenge.restriction, challenge.category])) {
        found.push({ week: week, story: null });
      }
    });
    return found;
  }

  function excerpt(text, query) {
    var source = String(text || "").replace(/\s+/g, " ").trim();
    var folded = fold(source);
    var needle = fold(query.trim()).text;
    var at = needle ? folded.text.indexOf(needle) : -1;
    if (at === -1) {
      return escapeHtml(source.length > 140 ? source.slice(0, 140).replace(/\s+\S*$/, "") + "…" : source);
    }
    var start = folded.positions[at];
    var end = folded.positions[at + needle.length];
    var from = Math.max(0, start - 50);
    var to = Math.min(source.length, end + 80);
    return (from > 0 ? "…" : "") + escapeHtml(source.slice(from, start)) +
      "<mark>" + escapeHtml(source.slice(start, end)) + "</mark>" +
      escapeHtml(source.slice(end, to)) + (to < source.length ? "…" : "");
  }

  function storyLabel(story) {
    if (story.title) return escapeHtml(story.title);
    if (story.contentWarning) return "Microrrelato de @" + escapeHtml(story.author);
    var words = story.plainText.split(/\s+/).filter(Boolean);
    return "<i>«" + escapeHtml(words.slice(0, 6).join(" ")) + (words.length > 6 ? "…" : "") + "»</i>";
  }

  function renderSearchResults(query) {
    if (!query.trim()) return "";
    var found = searchArchive(query);
    if (!found.length) {
      return '<p class="c-sheet-vacio">Sin resultados para «' + escapeHtml(query.trim()) + "».</p>";
    }
    return (
      '<h2 class="c-sheet-h">' + plural(found.length, "resultado", "resultados") + "</h2>" +
      '<ul class="c-sheet-list c-resultados">' +
      found
        .map(function (hit) {
          var story = hit.story;
          var week = hit.week;
          if (!story) return renderWeekResult(week, query);
          var detail = story.contentWarning
            ? "<b>Aviso de contenido:</b> " + escapeHtml(story.contentWarning)
            : excerpt(story.plainText, query);
          return '<li><a href="' + storyHash(week, story) + '" data-close-menu>' +
            '<span class="serif">' + storyLabel(story) + "</span>" +
            '<span class="c-extracto">' + detail + "</span>" +
            '<span class="muted">@' + escapeHtml(story.author) + " · Semana " + week.week +
            " · " + escapeHtml(week.challenge.theme) + "</span></a></li>";
        })
        .join("") +
      "</ul>"
    );
  }

  function renderWeekResult(week, query) {
    var challenge = week.challenge;
    var n = week.stories.length;
    return '<li><a href="' + weekHash(week) + '" data-close-menu>' +
      '<span class="serif">' + excerpt(challenge.theme, query) + "</span>" +
      '<span class="c-extracto">' + excerpt(challenge.category + " · " + challenge.restriction, query) +
      "</span>" +
      '<span class="muted">Reto · Semana ' + week.week + " · " +
      (n ? plural(n, "microrrelato", "microrrelatos") : "Aún sin microrrelatos") + "</span></a></li>";
  }

  function updateSearch(query) {
    state.query = query;
    var target = query.trim()
      ? "#/buscar/" + encodeURIComponent(query)
      : state.menuReturn || "#/";
    if (location.hash !== target) history.replaceState(null, "", target);
    var holder = document.querySelector("[data-search-results]");
    if (holder) holder.innerHTML = renderSearchResults(query);
  }

  // ---------- Páginas del Cuadernillo ----------

  function renderTopBar() {
    return (
      '<header class="c-top sans">' +
      '<a class="c-brand" href="#/">Relax &amp; Write</a>' +
      '<button type="button" class="c-menu-btn" data-menu aria-label="Menú" aria-haspopup="dialog" aria-expanded="' +
      (state.menuOpen ? "true" : "false") + '">☰</button>' +
      "</header>"
    );
  }

  function renderCover(week) {
    var n = week.stories.length;
    var challenge = week.challenge;
    var participate =
      '<a class="' + (n ? "part" : "empezar") + ' sans" href="' +
      escapeHtml(participationUrl(week)) + '" data-participate="' + escapeHtml(week.id) +
      '" target="_blank" rel="noopener">Participa con el tuyo</a>';
    return (
      '<main class="c-page c-portada" tabindex="-1">' +
      '<div class="c-in">' +
      '<p class="sem">Semana ' + week.week + " · " + dateRange(week) + "</p>" +
      titular("titular", challenge.theme) +
      '<p class="restr"><span class="chip">' + escapeHtml(challenge.category) +
      "</span><br>" + escapeHtml(challenge.restriction) + "</p>" +
      (n
        ? '<a class="empezar sans" href="' + storyHash(week, week.stories[0]) + '">Leer ' +
          plural(n, "microrrelato", "microrrelatos") + " →</a>" + participate
        : '<p class="c-vacio-nota texto">Aún no hay microrrelatos esta semana. ¿Escribes el primero?</p>' +
          participate) +
      "</div>" +
      "</main>"
    );
  }

  function renderWords(story) {
    var label = plural(story.wordCount, "palabra", "palabras");
    if (story.wordCount > WORD_TARGET) {
      return '<span class="excede" title="Supera el objetivo orientativo de ' + WORD_TARGET +
        ' palabras">' + label + "</span>";
    }
    return label;
  }

  function renderStoryContent(story) {
    var note = story.authorNoteHtml
      ? '<aside class="nota sans" aria-label="Nota del autor"><b>Nota del autor:</b> ' +
        story.authorNoteHtml + "</aside>"
      : "";
    return '<div class="texto" data-story-text tabindex="-1">' + story.bodyHtml + "</div>" + note;
  }

  function renderStory(week, story) {
    var key = storyKey(week, story);
    var content = renderStoryContent(story);
    var body = story.contentWarning && !state.revealed[key]
      ? '<div class="aviso-gate" data-gate>' +
        '<div class="aviso-box sans"><b>Aviso de contenido:</b> ' +
        escapeHtml(story.contentWarning) + "<br>" +
        '<button type="button" class="btn-link" data-reveal="' + escapeHtml(key) +
        '">Leer el microrrelato</button></div>' +
        '<div class="oculto" hidden>' + content + "</div></div>"
      : content;
    var heading = story.title
      ? '<h1 class="c-titulo">' + escapeHtml(story.title) + "</h1>"
      : '<h1 class="sr-only">Microrrelato de @' + escapeHtml(story.author) + "</h1>";
    return (
      '<main class="c-page c-rel" tabindex="-1">' +
      '<article class="c-in">' +
      heading +
      body +
      '<footer class="by sans">' +
      '<span>de <a href="#/autor/' + encodeURIComponent(story.author) + '">@' +
      escapeHtml(story.author) + "</a> · " + renderWords(story) + "</span>" +
      '<span><a href="' + weekHash(week) + '">Semana ' + week.week + " · " +
      escapeHtml(week.challenge.theme) + "</a></span>" +
      '<span><button type="button" class="btn-link" data-copy-link="' +
      escapeHtml(shareUrl(story)) + '">Copiar enlace</button>' +
      '<span class="sr-only" role="status" data-copy-status></span></span>' +
      "</footer>" +
      "</article>" +
      "</main>"
    );
  }

  function renderAuthorCover(author) {
    var n = author.entries.length;
    var weekIds = {};
    author.entries.forEach(function (e) {
      weekIds[e.week.id] = true;
    });
    return (
      '<main class="c-page c-portada" tabindex="-1">' +
      '<div class="c-in">' +
      '<p class="sem">Autor</p>' +
      titular("titular titular-autor", "@" + author.name) +
      '<p class="restr">' + plural(n, "microrrelato", "microrrelatos") + " en " +
      plural(Object.keys(weekIds).length, "semana", "semanas") + "</p>" +
      '<a class="empezar sans" href="' + authorStoryHash(author, author.entries[0]) + '">Leer →</a>' +
      "</div>" +
      "</main>"
    );
  }

  function renderEnd(week) {
    var list = weeks();
    var older = list[list.indexOf(week) + 1];
    return (
      '<main class="c-page c-portada" tabindex="-1">' +
      '<div class="c-in">' +
      '<h1 class="sem">Fin de la semana ' + week.week + "</h1>" +
      '<p class="fleuron" aria-hidden="true">❦</p>' +
      (older
        ? '<a class="empezar sans" href="' + weekHash(older) + '">Semana ' + older.week +
          " · " + escapeHtml(older.challenge.theme) + " →</a>"
        : "") +
      '<a class="part sans" href="' + escapeHtml(participationUrl(week)) +
      '" data-participate="' + escapeHtml(week.id) +
      '" target="_blank" rel="noopener">Participa con el tuyo</a>' +
      '<a class="part sans" href="' + weekHash(week) + '">Volver a la portada</a>' +
      "</div>" +
      "</main>"
    );
  }

  function renderPager(book) {
    var prev = book.index > 0
      ? '<a href="' + book.hashes[book.index - 1] + '" rel="prev" aria-label="Página anterior">‹</a>'
      : '<span class="off" aria-hidden="true">‹</span>';
    var next = book.index < book.hashes.length - 1
      ? '<a href="' + book.hashes[book.index + 1] + '" rel="next" aria-label="Página siguiente">›</a>'
      : '<span class="off" aria-hidden="true">›</span>';
    var dots = book.hashes
      .map(function (_, k) {
        return '<i class="' + (k === book.index ? "on" : "") + '"></i>';
      })
      .join("");
    return (
      '<nav class="c-pager sans" aria-label="Páginas del cuadernillo">' +
      prev +
      '<span class="c-dots" aria-hidden="true">' + dots + "</span>" +
      '<span class="sr-only">Página ' + (book.index + 1) + " de " + book.hashes.length + "</span>" +
      next +
      "</nav>"
    );
  }

  function renderEmptyState() {
    return (
      '<main class="c-page c-portada" tabindex="-1">' +
      '<div class="c-in">' +
      '<img class="c-emblem" src="favicon.svg" alt="" width="60" height="60">' +
      '<p class="sem">Próximamente</p>' +
      '<h1 class="titulo-vacio">Just Relax and Write</h1>' +
      '<p class="subtitulo">Microrrelatos semanales entre amigos</p>' +
      '<hr class="c-rule">' +
      '<p class="texto c-vacio-nota">Todavía no hemos estrenado el primer reto. Muy pronto aparecerá aquí la primera palabra para empezar a escribir.</p>' +
      '<nav class="c-enlaces sans" aria-label="Enlaces del proyecto">' +
      '<a href="feed.xml">Aviso semanal (Atom)</a>' +
      '<a href="' + escapeHtml(state.repoUrl) + '" target="_blank" rel="noopener">Repositorio en GitHub</a>' +
      "</nav>" +
      "</div>" +
      "</main>"
    );
  }

  // ---------- Menú ☰ ----------

  function renderMenu() {
    var list = weeks();
    var weekList = list.length
      ? '<h2 class="c-sheet-h">Semanas</h2><ul class="c-sheet-list">' +
        list
          .map(function (w) {
            return '<li><a href="' + weekHash(w) + '" data-close-menu>' +
              '<span class="serif">' + escapeHtml(w.challenge.theme) + "</span>" +
              '<span class="muted">Semana ' + w.week + " · " + w.year + " · " +
              plural(w.stories.length, "microrrelato", "microrrelatos") + "</span></a></li>";
          })
          .join("") +
        "</ul>"
      : "";
    var authorList = authors().length
      ? '<h2 class="c-sheet-h">Autores</h2><ul class="c-sheet-list" data-author-list>' +
        authors()
          .map(function (a) {
            return '<li><a href="' + authorHash(a) + '" data-close-menu>' +
              "<span>@" + escapeHtml(a.name) + "</span>" +
              '<span class="muted">' + a.entries.length + "</span></a></li>";
          })
          .join("") +
        "</ul>"
      : "";
    return (
      '<div class="c-sheet sans" role="dialog" aria-modal="true" aria-label="Menú">' +
      '<div class="c-sheet-in">' +
      '<div class="c-sheet-top"><button type="button" class="c-cerrar" data-menu aria-label="Cerrar el menú">×</button></div>' +
      '<form class="c-buscar" role="search" data-search-form>' +
      '<label class="sr-only" for="c-buscar-q">Buscar en todo el archivo</label>' +
      '<input id="c-buscar-q" type="search" data-search autocomplete="off" enterkeyhint="search" ' +
      'placeholder="Buscar en títulos, textos, autores y temas" value="' + escapeHtml(state.query) + '">' +
      "</form>" +
      '<div data-search-results aria-live="polite">' + renderSearchResults(state.query) + "</div>" +
      weekList +
      authorList +
      '<h2 class="c-sheet-h">Participar</h2>' +
      '<form class="c-usuario" data-user-form novalidate>' +
      '<label for="c-usuario">Tu usuario de GitHub</label>' +
      '<div class="c-usuario-fila">' +
      '<input id="c-usuario" type="text" name="usuario" autocomplete="off" autocapitalize="none" data-1p-ignore ' +
      'spellcheck="false" placeholder="tu-usuario" aria-describedby="c-usuario-estado" value="' +
      escapeHtml(savedUser()) + '">' +
      '<button type="submit">Guardar</button>' +
      "</div>" +
      '<p class="c-usuario-estado" id="c-usuario-estado" data-user-status aria-live="polite">' +
      "Solo se guarda en este navegador, para rellenar tu carpeta al participar.</p>" +
      "</form>" +
      '<ul class="c-sheet-list">' +
      '<li><a href="' + escapeHtml(guideUrl()) + '" target="_blank" rel="noopener">Cómo participar</a></li>' +
      '<li><a href="' + escapeHtml(state.repoUrl + "/issues/new?template=proponer-reto.yml") +
      '" target="_blank" rel="noopener">Proponer un Tema o una Restricción</a></li>' +
      "</ul>" +
      '<h2 class="c-sheet-h">Apariencia</h2>' +
      renderAppearanceControl() +
      '<div class="c-avisos" data-avisos>' +
      '<h2 class="c-sheet-h">Avisos</h2>' +
      "<p>Un Reto nuevo cada lunes: " +
      '<a href="feed.xml">feed Atom</a> · ' +
      '<a href="' + escapeHtml(state.repoUrl + "/releases") +
      '" target="_blank" rel="noopener">GitHub Releases</a></p>' +
      "</div>" +
      '<h2 class="c-sheet-h">También</h2>' +
      '<ul class="c-sheet-list">' +
      '<li><a href="' + PIXEL_ART_URL + '" target="_blank" rel="noopener">' +
      '<span>Just Relax and Have Fun</span><span class="muted">Retos de pixel art</span></a></li>' +
      "</ul>" +
      "</div>" +
      "</div>"
    );
  }

  function setMenu(open) {
    var searching = searchQuery(location.hash) !== null;
    if (open && !state.menuOpen && !searching) state.menuReturn = location.hash || "#/";
    if (!open) {
      // Al cerrar tras buscar, la ruta vuelve a la página que quedó debajo del menú.
      if (searching) history.replaceState(null, "", state.menuReturn || "#/");
      state.query = "";
      state.menuReturn = null;
    }
    state.menuOpen = open;
    var holder = document.getElementById("menu");
    if (!holder) return;
    holder.innerHTML = open ? renderMenu() : "";
    document.body.style.overflow = open ? "hidden" : "";
    var toggle = document.querySelector(".c-top [data-menu]");
    if (toggle) toggle.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      var input = holder.querySelector("[data-search]");
      if (input && state.query) {
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
      } else {
        var close = holder.querySelector(".c-cerrar");
        if (close) close.focus();
      }
    } else if (toggle) {
      toggle.focus({ preventScroll: true });
    }
  }

  // ---------- Hoja de participación ----------

  function renderParticipation(week) {
    return (
      '<div class="c-hoja-fondo" data-close-participation></div>' +
      '<div class="c-hoja sans" role="dialog" aria-modal="true" aria-labelledby="c-hoja-titulo" data-participation>' +
      '<button type="button" class="c-cerrar" data-close-participation aria-label="Cerrar">×</button>' +
      '<h2 id="c-hoja-titulo" class="c-hoja-titulo">Participa con el tuyo</h2>' +
      "<p>Escribirás tu microrrelato en el editor de GitHub, dentro de la carpeta de la semana " +
      week.week + ".</p>" +
      '<form data-participation-form novalidate>' +
      '<label for="c-hoja-usuario">Tu usuario de GitHub <span class="muted">(opcional)</span></label>' +
      '<input id="c-hoja-usuario" type="text" autocomplete="off" autocapitalize="none" data-1p-ignore spellcheck="false" ' +
      'placeholder="tu-usuario" aria-describedby="c-hoja-estado" data-participation-user>' +
      '<p class="c-usuario-estado" id="c-hoja-estado" data-participation-status aria-live="polite">' +
      "Lo guardamos en este navegador para nombrar tu carpeta.</p>" +
      '<a class="empezar" href="' + escapeHtml(participationUrl(week, "")) +
      '" target="_blank" rel="noopener" data-participation-go>Ir al editor de GitHub →</a>' +
      "</form>" +
      '<p class="c-hoja-guia"><a href="' + escapeHtml(guideUrl()) +
      '" target="_blank" rel="noopener">¿Primera vez? Lee la guía</a></p>' +
      "</div>"
    );
  }

  function openParticipation(week, trigger) {
    var holder = document.getElementById("participa");
    if (!holder) return;
    state.participation = { week: week, trigger: trigger };
    holder.innerHTML = renderParticipation(week);
    var input = holder.querySelector("[data-participation-user]");
    if (input) input.focus();
  }

  function closeParticipation() {
    var holder = document.getElementById("participa");
    var trigger = state.participation && state.participation.trigger;
    state.participation = null;
    if (holder) holder.innerHTML = "";
    if (trigger && trigger.isConnected) trigger.focus({ preventScroll: true });
  }

  function showUserCheck(input, status, check, okText) {
    input.setAttribute("aria-invalid", check.ok ? "false" : "true");
    status.classList.toggle("error", !check.ok);
    status.textContent = check.ok
      ? okText
      : "Escribe tu usuario de GitHub tal cual: letras, números y guiones.";
  }

  function participationInput(input) {
    var sheet = input.closest("[data-participation]");
    var check = cleanUser(input.value);
    sheet.querySelector("[data-participation-go]").href =
      participationUrl(state.participation.week, check.user);
    showUserCheck(input, sheet.querySelector("[data-participation-status]"), check,
      "Lo guardamos en este navegador para nombrar tu carpeta.");
  }

  // Devuelve false si el usuario escrito no vale y hay que quedarse en la hoja.
  function confirmParticipation() {
    var sheet = document.querySelector("[data-participation]");
    var input = sheet.querySelector("[data-participation-user]");
    var check = cleanUser(input.value);
    if (!check.ok) {
      participationInput(input);
      input.focus();
      return false;
    }
    if (check.user) writeStorage(STORAGE.user, check.user);
    writeStorage(STORAGE.participationSeen, "1");
    // El enlace tiene que seguir en el documento mientras el navegador lo abre.
    setTimeout(closeParticipation, 0);
    return true;
  }

  function saveMenuUser(form) {
    var input = form.querySelector("input");
    var check = cleanUser(input.value);
    if (check.ok) {
      writeStorage(STORAGE.user, check.user || null);
      input.value = check.user;
    }
    showUserCheck(input, form.querySelector("[data-user-status]"), check,
      check.user ? "Guardado: @" + check.user + "." : "Sin usuario guardado.");
  }

  // ---------- Pintado ----------

  function pageTitle(route) {
    if (!route) return SITE_TITLE;
    if (route.author) {
      var who = "@" + route.author.name;
      if (route.entry) return (route.entry.story.title || "Microrrelato de " + who) + " — " + who + " — " + SITE_TITLE;
      return who + " — " + SITE_TITLE;
    }
    var week = route.week;
    var base = "Semana " + week.week + " · " + week.challenge.theme;
    if (route.story) {
      var label = route.story.title || "Microrrelato de @" + route.story.author;
      return label + " — " + base + " — " + SITE_TITLE;
    }
    if (route.end) return "Fin de la semana " + week.week + " — " + SITE_TITLE;
    return base + " — " + SITE_TITLE;
  }

  function render() {
    var app = document.getElementById("app");
    if (!app) return;
    var query = searchQuery(location.hash);
    if (query !== null) {
      // #/buscar/<texto> abre el menú con el buscador sobre la página previa.
      state.query = query;
      state.menuOpen = true;
    }
    var route = query !== null ? routeFor(state.menuReturn || "#/") : currentRoute();
    var page;
    if (!route) {
      state.book = null;
      page = renderEmptyState();
    } else {
      state.book = route.author ? authorBook(route) : weekBook(route);
      if (route.author) {
        page = route.entry
          ? renderStory(route.entry.week, route.entry.story)
          : renderAuthorCover(route.author);
      } else if (route.story) page = renderStory(route.week, route.story);
      else if (route.end) page = renderEnd(route.week);
      else page = renderCover(route.week);
    }
    app.innerHTML =
      renderTopBar() +
      page +
      (state.book ? renderPager(state.book) : "") +
      '<div id="menu"></div>' +
      '<div id="participa"></div>';
    state.participation = null;
    document.title = pageTitle(route);
    if (state.menuOpen) setMenu(true);
    window.scrollTo(0, 0);
    if (state.rendered && !state.menuOpen) {
      var main = app.querySelector("main");
      if (main) main.focus({ preventScroll: true });
    }
    state.rendered = true;
  }

  function reveal(button) {
    state.revealed[button.dataset.reveal] = true;
    var gate = button.closest("[data-gate]");
    if (!gate) return;
    var hidden = gate.querySelector(".oculto");
    gate.replaceWith.apply(gate, Array.prototype.slice.call(hidden.childNodes));
    var text = document.querySelector("[data-story-text]");
    if (text) text.focus({ preventScroll: true });
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    // Sin portapapeles asíncrono (p. ej. la vista previa por HTTP en el móvil).
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e) {
      ok = false;
    }
    area.remove();
    return ok ? Promise.resolve() : Promise.reject(new Error("copy"));
  }

  function copyLink(button) {
    var url = button.dataset.copyLink;
    var status = button.parentNode.querySelector("[data-copy-status]");
    copyText(url).then(
      function () {
        button.textContent = "Enlace copiado";
        button.classList.add("copiado");
        if (status) status.textContent = "Enlace copiado al portapapeles";
        clearTimeout(button._copiedTimer);
        button._copiedTimer = setTimeout(function () {
          button.textContent = "Copiar enlace";
          button.classList.remove("copiado");
          if (status) status.textContent = "";
        }, COPIED_MS);
      },
      function () {
        window.prompt("Copia este enlace:", url);
      }
    );
  }

  // ---------- Eventos ----------

  function bindEvents() {
    document.addEventListener("click", function (event) {
      var target = event.target.closest(
        "[data-appearance-option],[data-menu],[data-reveal],[data-close-menu],[data-copy-link]," +
        "[data-participate],[data-participation-go],[data-close-participation]"
      );
      if (!target) return;
      if (target.dataset.participate) {
        var week = findWeek(target.dataset.participate);
        if (!week) return;
        if (!savedUser() && !readStorage(STORAGE.participationSeen)) {
          event.preventDefault();
          openParticipation(week, target);
        } else {
          target.href = participationUrl(week);
        }
      } else if ("participationGo" in target.dataset) {
        if (!confirmParticipation()) event.preventDefault();
      } else if ("closeParticipation" in target.dataset) {
        closeParticipation();
      } else if (target.dataset.appearanceOption) {
        manualAppearance = true;
        applyAppearance(target.dataset.appearanceOption);
        writeStorage(STORAGE.appearance, currentAppearance);
      } else if ("menu" in target.dataset) {
        setMenu(!state.menuOpen);
      } else if (target.dataset.reveal) {
        reveal(target);
      } else if ("closeMenu" in target.dataset) {
        setMenu(false);
      } else if (target.dataset.copyLink) {
        copyLink(target);
      }
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && state.participation) {
        closeParticipation();
        return;
      }
      if (event.key === "Escape" && state.menuOpen) {
        setMenu(false);
        return;
      }
      if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      if (event.target.closest && event.target.closest("input, textarea, select, [contenteditable]")) return;
      if (event.key === "ArrowLeft") goTo(-1);
      else if (event.key === "ArrowRight") goTo(1);
    });

    var touchStart = null;
    window.addEventListener("touchstart", function (event) {
      touchStart = event.touches.length === 1
        ? { x: event.touches[0].clientX, y: event.touches[0].clientY }
        : null;
    }, { passive: true });
    window.addEventListener("touchend", function (event) {
      if (!touchStart || state.menuOpen || state.participation) return;
      var dx = event.changedTouches[0].clientX - touchStart.x;
      var dy = event.changedTouches[0].clientY - touchStart.y;
      touchStart = null;
      if (Math.abs(dx) < SWIPE_MIN || Math.abs(dx) < Math.abs(dy) * 1.5) return;
      goTo(dx < 0 ? 1 : -1);
    }, { passive: true });

    document.addEventListener("input", function (event) {
      if (!event.target.matches) return;
      if (event.target.matches("[data-search]")) updateSearch(event.target.value);
      else if (event.target.matches("[data-participation-user]")) participationInput(event.target);
    });

    document.addEventListener("submit", function (event) {
      var form = event.target;
      if (form.matches("[data-search-form]")) {
        event.preventDefault();
        var input = form.querySelector("[data-search]");
        if (input) input.blur();
      } else if (form.matches("[data-user-form]")) {
        event.preventDefault();
        saveMenuUser(form);
      } else if (form.matches("[data-participation-form]")) {
        // Intro en el campo equivale a pulsar «Ir al editor de GitHub».
        event.preventDefault();
        var go = form.querySelector("[data-participation-go]");
        if (go) go.click();
      }
    });

    window.addEventListener("hashchange", function () {
      if (state.catalog) render();
    });

    if (colorSchemeQuery && colorSchemeQuery.addEventListener) {
      colorSchemeQuery.addEventListener("change", function (event) {
        if (manualAppearance) return;
        applyAppearance(event.matches ? "noche" : "papel");
      });
    }
  }

  function boot() {
    if (!document.getElementById("app")) return;

    applyAppearance(currentAppearance);
    bindEvents();

    fetch("data.json", { cache: "no-cache" })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (catalog) {
        if (catalog && /^https?:\/\//i.test(catalog.repoUrl)) state.repoUrl = catalog.repoUrl;
        if (catalog && /^https?:\/\/.*\/$/i.test(catalog.siteUrl)) state.siteUrl = catalog.siteUrl;
        state.catalog = catalog && Array.isArray(catalog.weeks) ? catalog : { weeks: [] };
        render();
      })
      .catch(function () {
        state.catalog = { weeks: [] };
        render();
      });
  }

  boot();
})();
