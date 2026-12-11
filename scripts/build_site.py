#!/usr/bin/env python3
"""Generador estático de Just Relax and Write."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from frontmatter import FrontmatterError, normalize_key, parse_frontmatter
from markdown_lite import plain_text, render_body, render_note, word_count
from share_pages import write_share_pages

SITE_URL = "https://alfocal.github.io/just-relax-and-write/"
REPO_URL = "https://github.com/alfocal/just-relax-and-write"
SITE_TITLE = "Just Relax and Write"
SITE_SUBTITLE = "Microrrelatos semanales entre amigos"
FEED_ID = "tag:alfocal.github.io,2026:just-relax-and-write:feed"
ATOM_NS = "http://www.w3.org/2005/Atom"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


YEAR_DIR = re.compile(r"^\d{4}$")
WEEK_DIR = re.compile(r"^w(\d{2})$")
HEADING = re.compile(r"^#(?!#)\s+(.+?)\s*#*\s*$")
IGNORED_FILES = {".DS_Store", "Thumbs.db"}
COPY_DIR = re.compile(r"\s(?:copia|copy)(?:\s\d+)?$", re.IGNORECASE)
CHALLENGE_KEYS = ("tema", "categoria", "restriccion")


@dataclass
class Issue:
    """Problema de validación localizado en un archivo del repositorio."""

    path: str
    code: str
    message: str
    line: int | None = None


@dataclass
class BuildResult:
    weeks: list[dict] = field(default_factory=list)
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)


def slugify(name: str) -> str:
    """Normaliza un nombre a minúsculas ASCII con guiones."""
    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    )
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def _is_ignored(path: Path) -> bool:
    return path.name in IGNORED_FILES or (path.is_dir() and bool(COPY_DIR.search(path.name)))


def resolve_title(meta_title: str | None, body: str) -> tuple[str | None, str]:
    """Aplica la prioridad `titulo:` → primer `# Título` del cuerpo → sin título.

    El encabezado inicial se quita del cuerpo cuando pasa a ser el título o
    cuando repite el `titulo:` del frontmatter.
    """
    lines = body.split("\n")
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    heading = HEADING.match(lines[first].strip()) if first is not None else None
    if heading:
        text = heading.group(1).strip()
        if meta_title is None or normalize_key(text) == normalize_key(meta_title):
            body = "\n".join(lines[first + 1 :])
            return meta_title or text, body
    return meta_title, body


def git_arrival(root: Path, path: Path) -> datetime | None:
    """Fecha del primer commit que añadió el archivo (siguiendo renombrados)."""
    try:
        proc = subprocess.run(
            [
                "git",
                "log",
                "--follow",
                "--diff-filter=A",
                "--format=%cI",
                "--",
                path.relative_to(root).as_posix(),
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    dates = proc.stdout.split() if proc.returncode == 0 else []
    return datetime.fromisoformat(dates[-1]) if dates else None


class _CatalogBuilder:
    def __init__(self, root: Path, now: datetime) -> None:
        self.root = root
        self.now = now
        self.result = BuildResult()

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def error(self, path: Path, code: str, message: str, line: int | None = None) -> None:
        self.result.errors.append(Issue(self.rel(path), code, message, line))

    def read(self, path: Path) -> str | None:
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            self.error(path, "utf8-invalido", "El archivo no está guardado en UTF-8 válido.")
            return None

    def parse(self, path: Path) -> tuple[dict[str, str], str] | None:
        text = self.read(path)
        if text is None:
            return None
        try:
            return parse_frontmatter(text)
        except FrontmatterError as exc:
            self.error(path, exc.code, str(exc), exc.line)
            return None

    def weeks(self) -> list[dict]:
        retos = self.root / "retos"
        found: list[tuple[int, int, Path]] = []
        if retos.is_dir():
            for year_dir in retos.iterdir():
                if not (year_dir.is_dir() and YEAR_DIR.match(year_dir.name)):
                    continue
                for week_dir in year_dir.iterdir():
                    match = WEEK_DIR.match(week_dir.name)
                    if week_dir.is_dir() and match:
                        found.append((int(year_dir.name), int(match.group(1)), week_dir))
        weeks = []
        for year, number, week_dir in sorted(found, reverse=True):
            week = self.week(year, number, week_dir)
            if week is not None:
                weeks.append(week)
        return weeks

    def week(self, year: int, number: int, week_dir: Path) -> dict | None:
        reto = week_dir / "reto.md"
        if not reto.is_file():
            self.error(reto, "reto-ausente", "La semana no tiene ficha reto.md.")
            return None
        parsed = self.parse(reto)
        if parsed is None:
            return None
        meta, _ = parsed
        missing = [key for key in CHALLENGE_KEYS if key not in meta]
        if missing:
            self.error(
                reto,
                "reto-incompleto",
                "A la ficha del Reto le faltan claves: " + ", ".join(missing) + ".",
            )
            return None
        try:
            start = date.fromisocalendar(year, number, 1)
            end = date.fromisocalendar(year, number, 7)
            start = date.fromisoformat(meta["inicio"]) if "inicio" in meta else start
            end = date.fromisoformat(meta["fin"]) if "fin" in meta else end
        except ValueError:
            self.error(reto, "reto-fechas", "La semana o las fechas inicio/fin no son válidas.")
            return None

        week_id = f"{year}/w{number:02d}"
        stories = []
        for author_dir in sorted(p for p in week_dir.iterdir() if p.is_dir()):
            if _is_ignored(author_dir):
                continue
            for path in sorted(author_dir.glob("*.md")):
                story = self.story(week_id, author_dir.name, path)
                if story is not None:
                    stories.append(story)
        stories.sort(key=lambda s: (s["arrivedAt"], s["author"].casefold(), s["author"], s["filename"]))

        return {
            "id": week_id,
            "year": year,
            "week": number,
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "sharePath": f"r/{week_id}/",
            "challenge": {
                "theme": meta["tema"],
                "category": meta["categoria"],
                "restriction": meta["restriccion"],
            },
            "stories": stories,
        }

    def story(self, week_id: str, author: str, path: Path) -> dict | None:
        parsed = self.parse(path)
        if parsed is None:
            return None
        meta, body = parsed
        slug = slugify(path.stem)
        if not slug:
            self.error(path, "slug-vacio", "El nombre del archivo no tiene letras ni números.")
            return None
        title, body = resolve_title(meta.get("titulo"), body)
        if not body.strip():
            self.error(path, "cuerpo-vacio", "El cuerpo del microrrelato está vacío.")
            return None
        note = meta.get("nota")
        return {
            "slug": slug,
            "author": author,
            "filename": path.name,
            "title": title,
            "contentWarning": meta.get("aviso"),
            "authorNoteHtml": render_note(note) if note else None,
            "bodyHtml": render_body(body),
            "plainText": plain_text(body),
            "wordCount": word_count(body),
            "arrivedAt": _format_utc(git_arrival(self.root, path) or self.now),
            "sharePath": f"r/{week_id}/{author}/{slug}/",
        }


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _render_atom_feed(updated: str) -> str:
    ET.register_namespace("", ATOM_NS)
    feed = ET.Element(f"{{{ATOM_NS}}}feed", {XML_LANG: "es"})

    def add(tag: str, text: str | None = None, attrib: dict[str, str] | None = None) -> ET.Element:
        el = ET.SubElement(feed, f"{{{ATOM_NS}}}{tag}", attrib or {})
        if text is not None:
            el.text = text
        return el

    add("id", FEED_ID)
    add("title", SITE_TITLE)
    add("subtitle", SITE_SUBTITLE)
    add("link", attrib={"href": SITE_URL, "rel": "alternate", "type": "text/html"})
    add("link", attrib={"href": f"{SITE_URL}feed.xml", "rel": "self", "type": "application/atom+xml"})
    add("updated", updated)
    author = add("author")
    ET.SubElement(author, f"{{{ATOM_NS}}}name").text = SITE_TITLE
    add("rights", "CC BY-NC-ND 4.0")

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def build_site(
    root: Path,
    *,
    strict: bool = False,
    now: datetime | None = None,
) -> BuildResult:
    """Construye el catálogo estático y el feed Atom de la web en `docs/`."""
    now = now or datetime.now(timezone.utc)
    generated_at = _format_utc(now)
    builder = _CatalogBuilder(root, now)
    weeks = builder.weeks()
    docs_dir = root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    catalog = {
        "generatedAt": generated_at,
        "siteUrl": SITE_URL,
        "repoUrl": REPO_URL,
        "weeks": weeks,
    }
    (docs_dir / "data.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (docs_dir / "feed.xml").write_text(
        _render_atom_feed(generated_at),
        encoding="utf-8",
    )
    write_share_pages(weeks, docs_dir)

    builder.result.weeks = weeks
    return builder.result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera docs/data.json y docs/feed.xml para Just Relax and Write."
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Devuelve código de salida 1 si hay errores de validación.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Directorio raíz del repositorio.",
    )
    args = parser.parse_args(argv)
    result = build_site(args.root, strict=args.strict)
    for issue in result.errors:
        print(f"error: {issue.path}: {issue.message}", file=sys.stderr)
    if args.strict and result.errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
