"""Páginas estáticas para compartir cada Reto y cada Microrrelato (`docs/r/`).

Cada página lleva la tarjeta Open Graph con URL absolutas de producción y
redirige de forma relativa al Cuadernillo, porque la web vive bajo
`/just-relax-and-write/`.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote

SITE_URL = "https://alfocal.github.io/just-relax-and-write/"
TITLE_WORDS = 6
EXCERPT_CHARS = 160
ELLIPSIS = "…"
SITE_TITLE = "Just Relax and Write"
OG_IMAGE = SITE_URL + "og-image.png"
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def date_range(start_iso: str, end_iso: str) -> str:
    """Rango de fechas en español, igual que la portada del Cuadernillo."""
    a, b = date.fromisoformat(start_iso), date.fromisoformat(end_iso)
    if a.year != b.year:
        return f"{a.day} de {MONTHS[a.month - 1]} de {a.year} – {b.day} de {MONTHS[b.month - 1]} de {b.year}"
    if a.month != b.month:
        return f"{a.day} de {MONTHS[a.month - 1]} – {b.day} de {MONTHS[b.month - 1]} de {b.year}"
    return f"{a.day}–{b.day} de {MONTHS[b.month - 1]} de {b.year}"


def week_title(week: dict) -> str:
    return f"Semana {week['week']} ({week['year']}): {week['challenge']['theme']}"


def week_description(week: dict) -> str:
    challenge = week["challenge"]
    return (
        f"{challenge['category']}: {challenge['restriction']} · "
        f"{date_range(week['startDate'], week['endDate'])}"
    )


def _with_ellipsis(text: str) -> str:
    return text.rstrip(" ,;:—–-") + ELLIPSIS


def first_words(text: str, count: int = TITLE_WORDS) -> str:
    """Primeras palabras del texto, con «…» si se corta."""
    words = text.split()
    if len(words) <= count:
        return " ".join(words)
    return _with_ellipsis(" ".join(words[:count]))


def excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    """Extracto de hasta `limit` caracteres cortado entre palabras, con «…» si se corta."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[: limit + 1].rsplit(" ", 1)[0]
    return _with_ellipsis(cut)


def story_title(story: dict) -> str:
    """Título propio; si no hay, ~6 primeras palabras (o el Autor, si hay Aviso de contenido)."""
    if story["title"]:
        return story["title"]
    if story["contentWarning"]:
        return f"Microrrelato de {story['author']}"
    return first_words(story["plainText"])


def story_description(story: dict) -> str:
    """Con Aviso de contenido, la tarjeta no muestra nada del texto del Microrrelato."""
    if story["contentWarning"]:
        return f"Aviso de contenido: {story['contentWarning']}"
    return f"Por {story['author']} · {excerpt(story['plainText'])}"


def public_url(share_path: str) -> str:
    """URL absoluta de producción de una ruta compartible (`sharePath`)."""
    return SITE_URL + quote(share_path, safe="/")


def _js_string(value: str) -> str:
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _render_page(*, title: str, description: str, share_path: str, target: str) -> str:
    t, d, url, to = (escape(v) for v in (title, description, public_url(share_path), target))
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<meta name="description" content="{d}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{SITE_TITLE}">
<meta property="og:locale" content="es_ES">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Plumín de {SITE_TITLE} sobre papel">
<meta name="twitter:card" content="summary_large_image">
<meta http-equiv="refresh" content="0; url={to}">
<script>location.replace({_js_string(target)});</script>
</head>
<body>
<p><a href="{to}">Ir a {SITE_TITLE}</a></p>
</body>
</html>
"""


def render_week_page(week: dict) -> str:
    return _render_page(
        title=f"{week_title(week)} — {SITE_TITLE}",
        description=week_description(week),
        share_path=week["sharePath"],
        target=f"../../../#/{week['id']}",
    )


def render_story_page(week: dict, story: dict) -> str:
    author, slug = quote(story["author"], safe=""), quote(story["slug"], safe="")
    return _render_page(
        title=f"{story_title(story)} — {SITE_TITLE}",
        description=story_description(story),
        share_path=story["sharePath"],
        target=f"../../../../../#/{week['id']}/{author}/{slug}",
    )


def _write(docs_dir: Path, share_path: str, html: str) -> None:
    path = docs_dir.joinpath(*share_path.strip("/").split("/"), "index.html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def write_share_pages(weeks: list[dict], docs_dir: Path) -> None:
    """Regenera `docs/r/` desde cero con una página por Reto y Microrrelato."""
    out = docs_dir / "r"
    shutil.rmtree(out, ignore_errors=True)
    for week in weeks:
        _write(docs_dir, week["sharePath"], render_week_page(week))
        for story in week["stories"]:
            _write(docs_dir, story["sharePath"], render_story_page(week, story))
