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
