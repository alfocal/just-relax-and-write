#!/usr/bin/env python3
"""Generador estático de Just Relax and Write."""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SITE_URL = "https://alfocal.github.io/just-relax-and-write/"
REPO_URL = "https://github.com/alfocal/just-relax-and-write"
SITE_TITLE = "Just Relax and Write"
SITE_SUBTITLE = "Microrrelatos semanales entre amigos"
FEED_ID = "tag:alfocal.github.io,2026:just-relax-and-write:feed"
ATOM_NS = "http://www.w3.org/2005/Atom"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


@dataclass
class BuildResult:
    weeks: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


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
    generated_at = _format_utc(now or datetime.now(timezone.utc))
    docs_dir = root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    catalog = {
        "generatedAt": generated_at,
        "siteUrl": SITE_URL,
        "repoUrl": REPO_URL,
        "weeks": [],
    }
    (docs_dir / "data.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (docs_dir / "feed.xml").write_text(
        _render_atom_feed(generated_at),
        encoding="utf-8",
    )

    return BuildResult(weeks=[])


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
    if args.strict and result.errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
