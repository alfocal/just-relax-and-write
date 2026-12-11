"""Pruebas del Aviso semanal por Atom (`docs/feed.xml`, RFC 4287)."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

A = "{http://www.w3.org/2005/Atom}"
SITE = "https://alfocal.github.io/just-relax-and-write/"
RFC3339 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")
IRI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:\S+$")
TEXT_TYPES = {"text", "html", "xhtml"}


def reto(year: int, week: int, tema: str = "Brújula") -> str:
    start = date.fromisocalendar(year, week, 1)
    end = date.fromisocalendar(year, week, 7)
    return (
        f"---\nsemana: {year}/w{week:02d}\ninicio: {start}\nfin: {end}\ntema: {tema}\n"
        "categoria: Elemento obligatorio\nrestriccion: Debe aparecer una llave oxidada\n---\n"
    )


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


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


class AtomAssertions(unittest.TestCase):
    """Comprobaciones de las reglas obligatorias de RFC 4287."""

    def assert_date(self, el: ET.Element | None, where: str) -> None:
        self.assertIsNotNone(el, msg=f"{where}: falta la fecha")
        self.assertRegex(el.text or "", RFC3339, msg=f"{where}: fecha no RFC 3339")

    def assert_text_construct(self, el: ET.Element | None, where: str) -> None:
        self.assertIsNotNone(el, msg=f"{where}: falta el texto")
        self.assertIn(el.get("type", "text"), TEXT_TYPES, msg=where)
        self.assertTrue((el.text or "").strip(), msg=f"{where}: texto vacío")

    def assert_one(self, parent: ET.Element, tag: str, where: str) -> ET.Element:
        found = parent.findall(A + tag)
        self.assertEqual(len(found), 1, msg=f"{where}: debe haber exactamente un atom:{tag}")
        return found[0]

    def assert_links(self, parent: ET.Element, where: str) -> list[ET.Element]:
        links = parent.findall(A + "link")
        for link in links:
            self.assertRegex(link.get("href", ""), IRI, msg=f"{where}: link sin href IRI")
        alternates = Counter(
            (l.get("type"), l.get("hreflang")) for l in links if l.get("rel", "alternate") == "alternate"
        )
        self.assertTrue(all(n == 1 for n in alternates.values()), msg=f"{where}: alternates repetidos")
        return links

    def assert_valid_atom(self, raw: str) -> ET.Element:
        self.assertTrue(raw.startswith('<?xml version="1.0" encoding="utf-8"?>'))
        feed = ET.fromstring(raw)
        self.assertEqual(feed.tag, A + "feed")

        self.assertRegex(self.assert_one(feed, "id", "feed").text or "", IRI)
        self.assert_text_construct(self.assert_one(feed, "title", "feed"), "feed/title")
        self.assert_date(self.assert_one(feed, "updated", "feed"), "feed/updated")
        self.assertLessEqual(len(feed.findall(A + "subtitle")), 1)
        self.assertLessEqual(len(feed.findall(A + "rights")), 1)
        links = self.assert_links(feed, "feed")
        self.assertTrue(any(l.get("rel") == "self" for l in links), msg="feed sin link self")

        feed_has_author = bool(feed.findall(A + "author"))
        for author in feed.findall(A + "author"):
            self.assert_one(author, "name", "feed/author")

        entries = feed.findall(A + "entry")
        ids = [e.findtext(A + "id") for e in entries]
        self.assertEqual(len(ids), len(set(ids)), msg="ids de entrada repetidos")
        for entry in entries:
            where = f"entry {entry.findtext(A + 'id')}"
            self.assertRegex(self.assert_one(entry, "id", where).text or "", IRI)
            self.assert_text_construct(self.assert_one(entry, "title", where), where + "/title")
            self.assert_date(self.assert_one(entry, "updated", where), where + "/updated")
            for published in entry.findall(A + "published"):
                self.assert_date(published, where + "/published")
            self.assertLessEqual(len(entry.findall(A + "published")), 1)
            self.assertLessEqual(len(entry.findall(A + "summary")), 1)
            links = self.assert_links(entry, where)
            has_alternate = any(l.get("rel", "alternate") == "alternate" for l in links)
            self.assertTrue(has_alternate or entry.find(A + "content") is not None, msg=where)
            if not feed_has_author:
                self.assertTrue(entry.findall(A + "author"), msg=f"{where}: sin autor")
        return feed


class FeedTest(AtomAssertions):
    NOW = datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build_feed(self) -> ET.Element:
        import build_site

        result = build_site.build_site(self.repo, now=self.NOW)
        self.assertEqual(result.errors, [])
        return self.assert_valid_atom((self.repo / "docs" / "feed.xml").read_text(encoding="utf-8"))

    def test_empty_feed_is_valid_atom(self) -> None:
        feed = self.build_feed()

        self.assertEqual(feed.findall(A + "entry"), [])
        self.assertEqual(feed.findtext(A + "updated"), "2026-12-11T10:00:00Z")

    def test_one_entry_per_challenge_never_per_story(self) -> None:
        week = self.repo / "retos" / "2026" / "w50"
        write(week / "reto.md", reto(2026, 50))
        write(week / "ana" / "uno.md", "Uno.\n")
        write(week / "zoe" / "dos.md", "Dos.\n")

        entries = self.build_feed().findall(A + "entry")

        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(
            entry.findtext(A + "id"), "tag:alfocal.github.io,2026:just-relax-and-write:2026/w50"
        )
        self.assertEqual(entry.findtext(A + "title"), "Semana 50 (2026): Brújula")
        self.assertEqual(
            entry.findtext(A + "summary"),
            "Elemento obligatorio: Debe aparecer una llave oxidada · 7–13 de diciembre de 2026",
        )
        alternate = entry.find(A + "link")
        self.assertEqual(alternate.get("href"), SITE + "r/2026/w50/")
        self.assertEqual(alternate.get("rel"), "alternate")

    def test_uncommitted_challenge_falls_back_to_monday_0717_in_madrid(self) -> None:
        write(self.repo / "retos" / "2026" / "w50" / "reto.md", reto(2026, 50))
        write(self.repo / "retos" / "2026" / "w27" / "reto.md", reto(2026, 27))

        feed = self.build_feed()

        dates = {
            e.findtext(A + "id").rsplit(":", 1)[1]: (e.findtext(A + "published"), e.findtext(A + "updated"))
            for e in feed.findall(A + "entry")
        }
        # 7 de diciembre (CET, +01:00) y 29 de junio (CEST, +02:00) a las 07:17.
        self.assertEqual(dates["2026/w50"], ("2026-12-07T06:17:00Z", "2026-12-07T06:17:00Z"))
        self.assertEqual(dates["2026/w27"], ("2026-06-29T05:17:00Z", "2026-06-29T05:17:00Z"))
        self.assertEqual(feed.findtext(A + "updated"), "2026-12-07T06:17:00Z")

    def test_publishes_only_the_latest_52_challenges(self) -> None:
        weeks = [(2025, n) for n in range(1, 53)] + [(2026, 1), (2026, 2)]
        for year, number in weeks:
            write(self.repo / "retos" / str(year) / f"w{number:02d}" / "reto.md", reto(year, number))

        entries = self.build_feed().findall(A + "entry")

        ids = [e.findtext(A + "id").rsplit(":", 1)[1] for e in entries]
        self.assertEqual(len(ids), 52)
        self.assertEqual(ids[:3], ["2026/w02", "2026/w01", "2025/w52"])
        self.assertEqual(ids[-1], "2025/w03")
        self.assertNotIn("2025/w02", ids)


class FeedArrivalFromGitTest(AtomAssertions):
    def test_challenge_dates_come_from_the_commit_that_added_reto_md(self) -> None:
        import build_site

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "docs").mkdir()
            write(repo / "retos" / "2026" / "w50" / "reto.md", reto(2026, 50))
            git(repo, "init", "-q", "-b", "main")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "Reto", date="2026-12-07T07:21:44+01:00")

            build_site.build_site(repo, now=datetime(2026, 12, 11, tzinfo=timezone.utc))
            feed = self.assert_valid_atom((repo / "docs" / "feed.xml").read_text(encoding="utf-8"))

        entry = feed.find(A + "entry")
        self.assertEqual(entry.findtext(A + "published"), "2026-12-07T06:21:44Z")
        self.assertEqual(entry.findtext(A + "updated"), "2026-12-07T06:21:44Z")


if __name__ == "__main__":
    unittest.main()
