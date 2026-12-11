"""Pruebas de las páginas estáticas para compartir (`docs/r/`)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

SITE = "https://alfocal.github.io/just-relax-and-write/"

RETO_W50 = """---
semana: 2026/w50
inicio: 2026-12-07
fin: 2026-12-13
tema: Brújula
categoria: Elemento obligatorio
restriccion: Debe aparecer una llave oxidada
---

# Semana 50 (2026): Brújula
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class SharePage(HTMLParser):
    """Recoge metadatos, redirecciones y texto visible de una página para compartir."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}
        self.links: list[str] = []
        self.scripts: list[str] = []
        self.title = ""
        self.text: list[str] = []
        self._in: str | None = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = attrs.get("property") or attrs.get("name") or attrs.get("http-equiv")
            if key:
                self.meta[key] = attrs.get("content", "")
        elif tag == "a":
            self.links.append(attrs.get("href", ""))
        if tag in ("script", "title"):
            self._in = tag

    def handle_endtag(self, tag):
        if tag == self._in:
            self._in = None

    def handle_data(self, data):
        if self._in == "script":
            self.scripts.append(data)
        elif self._in == "title":
            self.title += data
        elif data.strip():
            self.text.append(data.strip())


class SharePagesTest(unittest.TestCase):
    NOW = datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        self.week = self.repo / "retos" / "2026" / "w50"
        write(self.week / "reto.md", RETO_W50)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self) -> None:
        import build_site

        result = build_site.build_site(self.repo, now=self.NOW)
        self.assertEqual(result.errors, [])

    def page(self, *parts: str) -> SharePage:
        path = self.repo.joinpath("docs", "r", *parts, "index.html")
        self.assertTrue(path.is_file(), msg=f"Falta {path}")
        return SharePage(path.read_text(encoding="utf-8"))

    def assert_redirects_to(self, page: SharePage, target: str) -> None:
        self.assertEqual(page.meta["refresh"], f"0; url={target}")
        self.assertTrue(
            any(f"location.replace({target!r})" in s.replace('"', "'") for s in page.scripts),
            msg=f"Sin location.replace hacia {target}: {page.scripts}",
        )
        self.assertIn(target, page.links)

    def test_challenge_page_has_open_graph_card_and_relative_redirect(self) -> None:
        self.build()

        page = self.page("2026", "w50")

        title = "Semana 50 (2026): Brújula — Just Relax and Write"
        self.assertEqual(page.title, title)
        self.assertEqual(page.meta["og:title"], title)
        self.assertEqual(
            page.meta["og:description"],
            "Elemento obligatorio: Debe aparecer una llave oxidada · 7–13 de diciembre de 2026",
        )
        self.assertEqual(page.meta["og:url"], SITE + "r/2026/w50/")
        self.assertEqual(page.meta["og:image"], SITE + "og-image.png")
        self.assert_redirects_to(page, "../../../#/2026/w50")

    def test_story_page_uses_its_title_and_an_excerpt_by_its_author(self) -> None:
        body = (
            "Mi abuelo guardaba una brújula que nunca señalaba el norte, sino la casa "
            "de su infancia, al otro lado del mar. Cuando murió, la brújula giró sin "
            "descanso durante tres días y luego se quedó quieta, apuntando a mi pecho.\n"
        )
        write(self.week / "José" / "La Brújula.md", "---\ntitulo: La brújula\n---\n\n" + body)

        self.build()

        page = self.page("2026", "w50", "José", "la-brujula")
        self.assertEqual(page.meta["og:title"], "La brújula — Just Relax and Write")
        self.assertEqual(
            page.meta["og:description"],
            "Por José · Mi abuelo guardaba una brújula que nunca señalaba el norte, sino la "
            "casa de su infancia, al otro lado del mar. Cuando murió, la brújula giró sin "
            "descanso…",
        )
        self.assertEqual(page.meta["og:url"], SITE + "r/2026/w50/Jos%C3%A9/la-brujula/")
        self.assertEqual(page.meta["og:image"], SITE + "og-image.png")
        self.assert_redirects_to(page, "../../../../../#/2026/w50/Jos%C3%A9/la-brujula")

    def test_untitled_story_takes_its_first_six_words_as_title(self) -> None:
        write(self.week / "ana" / "sin-titulo.md", "La llave oxidada abría solo puertas cerradas.\n")
        write(self.week / "ana" / "corto.md", "Norte, dijo.\n")

        self.build()

        self.assertEqual(
            self.page("2026", "w50", "ana", "sin-titulo").meta["og:title"],
            "La llave oxidada abría solo puertas… — Just Relax and Write",
        )
        short = self.page("2026", "w50", "ana", "corto")
        self.assertEqual(short.meta["og:title"], "Norte, dijo. — Just Relax and Write")
        self.assertEqual(short.meta["og:description"], "Por ana · Norte, dijo.")

    def test_content_warning_replaces_the_excerpt_without_leaking_the_text(self) -> None:
        write(
            self.week / "ana" / "el-faro.md",
            "---\ntitulo: El faro\naviso: Duelo\n---\n\nNadie recordaba la lámpara del farero muerto.\n",
        )
        write(
            self.week / "zoe" / "sin-titulo.md",
            "---\naviso: Violencia explícita\n---\n\nLa sangre empapaba el mapa entero del capitán.\n",
        )

        self.build()

        titled = self.page("2026", "w50", "ana", "el-faro")
        self.assertEqual(titled.meta["og:title"], "El faro — Just Relax and Write")
        self.assertEqual(titled.meta["og:description"], "Aviso de contenido: Duelo")

        untitled_path = self.repo / "docs" / "r" / "2026" / "w50" / "zoe" / "sin-titulo" / "index.html"
        raw = untitled_path.read_text(encoding="utf-8")
        for word in ("sangre", "empapaba", "mapa", "capitán"):
            self.assertNotIn(word, raw)
        untitled = SharePage(raw)
        self.assertEqual(untitled.meta["og:title"], "Microrrelato de zoe — Just Relax and Write")
        self.assertEqual(untitled.meta["og:description"], "Aviso de contenido: Violencia explícita")

    def test_metadata_is_html_escaped(self) -> None:
        write(
            self.week / "ana" / "comillas.md",
            '---\ntitulo: "<b>Hola</b>" & adiós\n---\n\nTexto.\n',
        )

        self.build()

        path = self.repo / "docs" / "r" / "2026" / "w50" / "ana" / "comillas" / "index.html"
        raw = path.read_text(encoding="utf-8")
        self.assertNotIn("<b>", raw)
        self.assertEqual(
            SharePage(raw).meta["og:title"],
            '"<b>Hola</b>" & adiós — Just Relax and Write',
        )

    def test_retired_stories_lose_their_share_page(self) -> None:
        story = write(self.week / "ana" / "el-faro.md", "Texto.\n")
        self.build()
        story.unlink()

        self.build()

        self.assertFalse((self.repo / "docs" / "r" / "2026" / "w50" / "ana").exists())
        self.assertTrue((self.repo / "docs" / "r" / "2026" / "w50" / "index.html").is_file())


if __name__ == "__main__":
    unittest.main()
