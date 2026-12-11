"""Pruebas unitarias de scripts/build_site.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ATOM_NS = "http://www.w3.org/2005/Atom"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))


class BuildSiteEmptyRepoTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        (self.repo / "retos").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_generates_empty_catalog_when_no_challenges_exist(self) -> None:
        import build_site

        fixed_now = datetime(2026, 12, 7, 7, 17, 30, tzinfo=timezone.utc)
        build_site.build_site(self.repo, now=fixed_now)

        data_path = self.repo / "docs" / "data.json"
        self.assertTrue(data_path.is_file())
        data = json.loads(data_path.read_text(encoding="utf-8"))
        self.assertEqual(
            data,
            {
                "generatedAt": "2026-12-07T07:17:30Z",
                "siteUrl": "https://alfocal.github.io/just-relax-and-write/",
                "repoUrl": "https://github.com/alfocal/just-relax-and-write",
                "weeks": [],
            },
        )

    def test_generates_valid_empty_atom_feed_when_no_challenges_exist(self) -> None:
        import build_site

        fixed_now = datetime(2026, 12, 7, 7, 17, 30, tzinfo=timezone.utc)
        build_site.build_site(self.repo, now=fixed_now)

        feed_path = self.repo / "docs" / "feed.xml"
        self.assertTrue(feed_path.is_file())
        raw = feed_path.read_text(encoding="utf-8")
        self.assertTrue(raw.startswith('<?xml version="1.0" encoding="utf-8"?>'))

        root = ET.fromstring(raw)
        self.assertEqual(root.tag, f"{{{ATOM_NS}}}feed")
        self.assertEqual(root.attrib.get(XML_LANG), "es")
        self.assertEqual(
            root.findtext(f"{{{ATOM_NS}}}id"),
            "tag:alfocal.github.io,2026:just-relax-and-write:feed",
        )
        self.assertEqual(
            root.findtext(f"{{{ATOM_NS}}}title"),
            "Just Relax and Write",
        )
        self.assertEqual(
            root.findtext(f"{{{ATOM_NS}}}subtitle"),
            "Microrrelatos semanales entre amigos",
        )
        self.assertEqual(
            root.findtext(f"{{{ATOM_NS}}}updated"),
            "2026-12-07T07:17:30Z",
        )
        self.assertEqual(
            root.findtext(f"{{{ATOM_NS}}}author/{{{ATOM_NS}}}name"),
            "Just Relax and Write",
        )

        links = {
            el.attrib.get("rel"): el.attrib
            for el in root.findall(f"{{{ATOM_NS}}}link")
        }
        self.assertEqual(
            links["alternate"]["href"],
            "https://alfocal.github.io/just-relax-and-write/",
        )
        self.assertEqual(
            links["self"]["href"],
            "https://alfocal.github.io/just-relax-and-write/feed.xml",
        )
        self.assertEqual(links["self"]["type"], "application/atom+xml")
        self.assertEqual(root.findall(f"{{{ATOM_NS}}}entry"), [])

    def test_cli_builds_empty_repo_in_strict_mode(self) -> None:
        (self.repo / "retos" / "LICENSE").write_text("CC BY-NC-ND 4.0\n", encoding="utf-8")

        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "build_site.py"),
                "--strict",
                "--root",
                str(self.repo),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads((self.repo / "docs" / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(data["weeks"], [])
        ET.fromstring((self.repo / "docs" / "feed.xml").read_text(encoding="utf-8"))

    def test_builds_cleanly_when_retos_dir_is_missing(self) -> None:
        import build_site

        (self.repo / "retos").rmdir()
        build_site.build_site(self.repo)
        data = json.loads((self.repo / "docs" / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(data["weeks"], [])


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


class CatalogTest(unittest.TestCase):
    NOW = datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        self.week = self.repo / "retos" / "2026" / "w50"
        write(self.week / "reto.md", RETO_W50)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self):
        import build_site

        result = build_site.build_site(self.repo, now=self.NOW)
        data = json.loads((self.repo / "docs" / "data.json").read_text(encoding="utf-8"))
        return result, data

    def story(self, data: dict, slug: str) -> dict:
        stories = [s for w in data["weeks"] for s in w["stories"] if s["slug"] == slug]
        self.assertEqual(len(stories), 1, msg=f"No hay un único relato {slug}")
        return stories[0]

    def test_week_contains_challenge_and_rendered_story(self) -> None:
        write(
            self.week / "ana" / "el-faro.md",
            "---\ntitulo: El faro\naviso: Duelo\nnota: |\n  Escrito en un *tren*.\n  Sin batería.\n---\n\n"
            "Nadie recordaba la lámpara.\nSeguía apagada.\n\nFin <b>aquí</b>.\n",
        )

        result, data = self.build()

        self.assertEqual(result.errors, [])
        self.assertEqual(len(data["weeks"]), 1)
        week = data["weeks"][0]
        self.assertEqual(
            {k: v for k, v in week.items() if k != "stories"},
            {
                "id": "2026/w50",
                "year": 2026,
                "week": 50,
                "startDate": "2026-12-07",
                "endDate": "2026-12-13",
                "sharePath": "r/2026/w50/",
                "challenge": {
                    "theme": "Brújula",
                    "category": "Elemento obligatorio",
                    "restriction": "Debe aparecer una llave oxidada",
                },
            },
        )
        self.assertEqual(
            week["stories"],
            [
                {
                    "slug": "el-faro",
                    "author": "ana",
                    "filename": "el-faro.md",
                    "title": "El faro",
                    "contentWarning": "Duelo",
                    "authorNoteHtml": "Escrito en un <em>tren</em>.<br>Sin batería.",
                    "bodyHtml": "<p>Nadie recordaba la lámpara.<br>Seguía apagada.</p>"
                    "<p>Fin &lt;b&gt;aquí&lt;/b&gt;.</p>",
                    "plainText": "Nadie recordaba la lámpara.\nSeguía apagada.\n\nFin <b>aquí</b>.",
                    "wordCount": 8,
                    "arrivedAt": "2026-12-11T10:00:00Z",
                    "sharePath": "r/2026/w50/ana/el-faro/",
                }
            ],
        )

    def test_challenge_keys_tolerate_accents_and_any_category(self) -> None:
        write(
            self.repo / "retos" / "2026" / "w51" / "reto.md",
            "---\nSemana: 2026/w51\nTema: Nieve\nCategoría: Especial\nRestricción: Escrito a cuatro manos\n---\n",
        )

        result, data = self.build()

        self.assertEqual(result.errors, [])
        week = data["weeks"][0]
        self.assertEqual(week["id"], "2026/w51")
        self.assertEqual(
            week["challenge"],
            {"theme": "Nieve", "category": "Especial", "restriction": "Escrito a cuatro manos"},
        )
        # Sin inicio/fin en la ficha, las fechas salen de la semana ISO.
        self.assertEqual((week["startDate"], week["endDate"]), ("2026-12-14", "2026-12-20"))

    def test_weeks_are_sorted_newest_first(self) -> None:
        write(self.repo / "retos" / "2026" / "w49" / "reto.md", RETO_W50.replace("Brújula", "Marea"))
        write(self.repo / "retos" / "2027" / "w01" / "reto.md", RETO_W50.replace("Brújula", "Enero"))
        write(self.repo / "retos" / "2025" / "w52" / "reto.md", RETO_W50.replace("Brújula", "Viejo"))

        _, data = self.build()

        self.assertEqual(
            [w["id"] for w in data["weeks"]],
            ["2027/w01", "2026/w50", "2026/w49", "2025/w52"],
        )

    def test_title_comes_from_frontmatter_first(self) -> None:
        write(self.week / "ana" / "a.md", "---\ntitulo: Norte\n---\nTexto.\n")
        self.assertEqual(self.story(self.build()[1], "a")["title"], "Norte")

    def test_leading_heading_becomes_title_without_repeating_it_in_body(self) -> None:
        write(self.week / "ana" / "b.md", "\n# La llave oxidada\n\nMi abuelo guardaba una brújula.\n")
        story = self.story(self.build()[1], "b")
        self.assertEqual(story["title"], "La llave oxidada")
        self.assertEqual(story["bodyHtml"], "<p>Mi abuelo guardaba una brújula.</p>")
        self.assertEqual(story["wordCount"], 5)

    def test_heading_duplicating_frontmatter_title_is_removed(self) -> None:
        write(self.week / "ana" / "c.md", "---\ntitulo: Inventario\n---\n# inventario\n\nUn billete.\n")
        story = self.story(self.build()[1], "c")
        self.assertEqual(story["title"], "Inventario")
        self.assertEqual(story["bodyHtml"], "<p>Un billete.</p>")

    def test_story_without_title_is_never_named_after_the_file(self) -> None:
        write(self.week / "pabloq" / "sin-titulo.md", "Le regalé una brújula para que volviera.\n")
        story = self.story(self.build()[1], "sin-titulo")
        self.assertIsNone(story["title"])
        self.assertIsNone(story["contentWarning"])
        self.assertIsNone(story["authorNoteHtml"])

    def test_slug_is_lowercase_ascii_with_hyphens(self) -> None:
        write(self.week / "Lucía" / "El último  Farero (v2).md", "Texto.\n")
        story = self.story(self.build()[1], "el-ultimo-farero-v2")
        self.assertEqual(story["author"], "Lucía")
        self.assertEqual(story["filename"], "El último  Farero (v2).md")
        self.assertEqual(story["sharePath"], "r/2026/w50/Lucía/el-ultimo-farero-v2/")

    def test_uncommitted_stories_arrive_now_and_tie_break_by_author_and_filename(self) -> None:
        write(self.week / "zoe" / "a.md", "Uno.\n")
        write(self.week / "ana" / "z.md", "Dos.\n")
        write(self.week / "ana" / "b.md", "Tres.\n")

        _, data = self.build()

        self.assertEqual(
            [(s["author"], s["filename"]) for s in data["weeks"][0]["stories"]],
            [("ana", "b.md"), ("ana", "z.md"), ("zoe", "a.md")],
        )

    def test_broken_story_is_skipped_and_reported(self) -> None:
        write(self.week / "ana" / "roto.md", "---\ntitulo: Sin cierre\n\nTexto.\n")
        write(self.week / "ana" / "bien.md", "Texto.\n")

        result, data = self.build()

        self.assertEqual([s["slug"] for s in data["weeks"][0]["stories"]], ["bien"])
        self.assertEqual(
            [(e.path, e.code) for e in result.errors],
            [("retos/2026/w50/ana/roto.md", "frontmatter-sin-cierre")],
        )

    def test_week_without_valid_challenge_is_skipped_and_reported(self) -> None:
        write(self.repo / "retos" / "2026" / "w51" / "reto.md", "---\ntema: Nieve\n---\n")
        write(self.repo / "retos" / "2026" / "w51" / "ana" / "x.md", "Texto.\n")

        result, data = self.build()

        self.assertEqual([w["id"] for w in data["weeks"]], ["2026/w50"])
        self.assertEqual(
            [(e.path, e.code) for e in result.errors],
            [
                ("retos/2026/w51/reto.md", "reto-incompleto"),
                ("retos/2026/w51/ana/x.md", "semana-sin-reto"),
            ],
        )

    def test_ignores_system_files_next_to_stories(self) -> None:
        write(self.week / "ana" / ".DS_Store", "x")
        write(self.week / "ana" / "bien.md", "Texto.\n")
        write(self.week / ".DS_Store", "x")

        result, data = self.build()

        self.assertEqual(result.errors, [])
        self.assertEqual([s["slug"] for s in data["weeks"][0]["stories"]], ["bien"])


def git(repo: Path, *args: str, date: str | None = None) -> None:
    env = {
        "GIT_AUTHOR_NAME": "Prueba",
        "GIT_AUTHOR_EMAIL": "prueba@example.com",
        "GIT_COMMITTER_NAME": "Prueba",
        "GIT_COMMITTER_EMAIL": "prueba@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "HOME": str(repo),
    }
    if date:
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)


class ArrivalFromGitTest(unittest.TestCase):
    NOW = datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        self.week = self.repo / "retos" / "2026" / "w50"
        write(self.week / "reto.md", RETO_W50)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "Reto", date="2026-12-07T07:17:00+01:00")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_stories_are_ordered_by_first_commit_that_added_them(self) -> None:
        import build_site

        original = "Mi abuelo guardaba una brújula que nunca señalaba el norte.\n" * 4
        write(self.week / "zoe" / "primero.md", original)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "Primero", date="2026-12-07T09:12:00+01:00")

        write(self.week / "ana" / "segundo.md", "Dos.\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "Segundo", date="2026-12-08T19:05:00+01:00")

        # Editar y renombrar no cambia la llegada del primer relato.
        (self.week / "zoe" / "primero.md").write_text(original + "Fin.\n", encoding="utf-8")
        git(self.repo, "mv", "retos/2026/w50/zoe/primero.md", "retos/2026/w50/zoe/el-primero.md")
        git(self.repo, "commit", "-q", "-am", "Edita", date="2026-12-09T08:30:00+01:00")

        write(self.week / "ana" / "borrador.md", "Tres.\n")

        build_site.build_site(self.repo, now=self.NOW)
        data = json.loads((self.repo / "docs" / "data.json").read_text(encoding="utf-8"))

        self.assertEqual(
            [(s["slug"], s["arrivedAt"]) for s in data["weeks"][0]["stories"]],
            [
                ("el-primero", "2026-12-07T08:12:00Z"),
                ("segundo", "2026-12-08T18:05:00Z"),
                ("borrador", "2026-12-11T10:00:00Z"),
            ],
        )


class StaticSiteAssetsTest(unittest.TestCase):
    def test_manifest_and_referenced_icons_exist_with_relative_paths(self) -> None:
        docs_dir = ROOT / "docs"
        manifest = json.loads(
            (docs_dir / "manifest.webmanifest").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["short_name"], "Relax & Write")
        self.assertEqual(manifest["lang"], "es")
        self.assertEqual(manifest["display"], "standalone")
        self.assertFalse(manifest["start_url"].startswith("/"))

        purposes = set()
        for icon in manifest["icons"]:
            src = icon["src"]
            self.assertFalse(src.startswith("/"), msg=f"Ruta no relativa: {src}")
            self.assertFalse(src.startswith("http"), msg=f"Ruta externa: {src}")
            self.assertTrue((docs_dir / src).is_file(), msg=f"Falta icono: {src}")
            purposes.add(icon.get("purpose", "any"))
        self.assertIn("maskable", purposes)

    def test_self_hosted_fonts_and_appearances_without_external_requests(self) -> None:
        docs_dir = ROOT / "docs"
        html = (docs_dir / "index.html").read_text(encoding="utf-8")
        css = (docs_dir / "style.css").read_text(encoding="utf-8")

        self.assertIn('lang="es"', html)
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertNotIn("fonts.gstatic.com", html)
        self.assertNotIn("fonts.googleapis.com", css)
        self.assertNotIn("fonts.gstatic.com", css)
        self.assertNotIn("data-theme", css)
        self.assertNotIn("data-theme", html)

        for appearance in ("papel", "sepia", "noche"):
            self.assertIn(f'[data-appearance="{appearance}"]', css)

        for font_file in (
            "fonts/literata-latin.woff2",
            "fonts/literata-latin-ext.woff2",
            "fonts/literata-italic-latin.woff2",
            "fonts/literata-italic-latin-ext.woff2",
            "fonts/OFL.txt",
            "apple-touch-icon.png",
            "og-image.png",
        ):
            self.assertTrue((docs_dir / font_file).is_file(), msg=f"Falta {font_file}")


if __name__ == "__main__":
    unittest.main()
