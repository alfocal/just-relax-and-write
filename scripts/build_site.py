#!/usr/bin/env python3
"""Generador estático de Just Relax and Write."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import messages
from frontmatter import FrontmatterError, key_lines, normalize_key, parse_frontmatter
from markdown_lite import plain_text, render_body, render_note, word_count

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
STORY_KEYS = ("titulo", "aviso", "nota")
WORD_TARGET = 250
PLACEHOLDER_AUTHOR = "tu-usuario"
RETOS_ROOT_FILES = {"README.md", "LICENSE"}


@dataclass
class Issue:
    """Problema de validación localizado en un archivo del repositorio."""

    path: str
    code: str
    message: str
    line: int | None = None


BANK_PATH = "banco/retos.json"
CATEGORIES = (
    "Tono o género",
    "Elemento obligatorio",
    "Inicio o cierre",
    "Voz / punto de vista",
    "Regla formal ligera",
)
_JSON_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')


def _bank_issue(code: str, line: int | None = None, **params: object) -> Issue:
    return Issue(BANK_PATH, code, messages.texto(code, **params), line)


def normalize_text(text: str) -> str:
    """Forma de comparar textos del Banco: sin tildes, mayúsculas ni espacios de más."""
    decomposed = unicodedata.normalize("NFKD", text)
    bare = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(bare.casefold().split())


def load_bank(root: Path) -> tuple[dict | None, list[Issue]]:
    """Lee y valida `banco/retos.json`.

    Devuelve `(banco, problemas)`. Sin archivo devuelve `(None, [])`: el Banco
    de retos es opcional para construir la web. Con problemas, `banco` es None.
    """
    path = root / BANK_PATH
    if not path.is_file():
        return None, []
    try:
        raw = path.read_text(encoding="utf-8")
        bank = json.loads(raw)
    except UnicodeDecodeError:
        return None, [_bank_issue("banco-ilegible", detalle="no está guardado en UTF-8")]
    except json.JSONDecodeError as exc:
        detalle = f"{exc.msg} (línea {exc.lineno}, columna {exc.colno})"
        return None, [_bank_issue("banco-ilegible", exc.lineno, detalle=detalle)]

    def shape(detalle: str) -> tuple[None, list[Issue]]:
        return None, [_bank_issue("banco-estructura", detalle=detalle)]

    if not isinstance(bank, dict):
        return shape("El archivo debe ser un objeto JSON con `temas` y `restricciones`.")
    extra = sorted(set(bank) - {"temas", "restricciones"})
    if extra:
        return shape(f"Sobran claves en la raíz: {', '.join(extra)}; solo valen `temas` y `restricciones`.")
    temas = bank.get("temas")
    restricciones = bank.get("restricciones")
    if not _is_text_list(temas):
        return shape("`temas` debe ser una lista de textos.")
    if not isinstance(restricciones, dict):
        return shape("`restricciones` debe ser un objeto con una lista por categoría.")
    for category, items in restricciones.items():
        if not _is_text_list(items):
            return shape(f"`restricciones` → «{category}» debe ser una lista de textos.")

    issues: list[Issue] = []
    for category in restricciones:
        if category not in CATEGORIES:
            issues.append(_bank_issue("banco-categoria-desconocida", categoria=category))
    for category in CATEGORIES:
        if category not in restricciones:
            issues.append(_bank_issue("banco-categoria-ausente", categoria=category))

    lines: dict[str, list[int]] = {}
    for match in _JSON_STRING.finditer(raw):
        lines.setdefault(json.loads(match.group()), []).append(raw.count("\n", 0, match.start()) + 1)

    def line_of(text: str) -> int | None:
        found = lines.get(text)
        return found.pop(0) if found else None

    groups = [("`temas`", {"": temas})]
    groups.append(("`restricciones`", restricciones))
    for label, by_category in groups:
        seen: dict[str, str] = {}
        for category, items in by_category.items():
            donde = f"{label} → «{category}»" if category else label
            for text in items:
                line = line_of(text)
                key = normalize_text(text)
                if not key:
                    issues.append(_bank_issue("banco-texto-vacio", line, donde=donde))
                elif key in seen:
                    issues.append(
                        _bank_issue("banco-duplicado", line, texto=text, donde=donde, original=seen[key])
                    )
                else:
                    seen[key] = text
    return (None if issues else bank), issues


def _is_text_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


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


def _is_markdown(path: Path) -> bool:
    return path.suffix.lower() == ".md"


def _visible_files(folder: Path) -> list[Path]:
    """Archivos de una carpeta y sus subcarpetas, sin los ignorados en silencio."""
    files: list[Path] = []
    for path in sorted(folder.iterdir()):
        if _is_ignored(path):
            continue
        files.extend(_visible_files(path) if path.is_dir() else [path])
    return files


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

    def error(self, path: Path, code: str, line: int | None = None, **params: object) -> None:
        self.result.errors.append(Issue(self.rel(path), code, messages.texto(code, **params), line))

    def warning(self, path: Path, code: str, line: int | None = None, **params: object) -> None:
        self.result.warnings.append(Issue(self.rel(path), code, messages.texto(code, **params), line))

    def read(self, path: Path) -> str | None:
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            self.error(path, "utf8-invalido")
            return None

    def parse(self, path: Path) -> tuple[dict[str, str], str, str] | None:
        """Devuelve `(metadatos, cuerpo, texto completo)` o None si no se puede leer."""
        text = self.read(path)
        if text is None:
            return None
        try:
            return (*parse_frontmatter(text), text)
        except FrontmatterError as exc:
            self.error(path, exc.code, exc.line, linea=exc.line)
            return None

    def weeks(self) -> list[dict]:
        retos = self.root / "retos"
        found: list[tuple[int, int, Path]] = []
        if retos.is_dir():
            for top in sorted(retos.iterdir()):
                if _is_ignored(top) or (top.is_file() and top.name in RETOS_ROOT_FILES):
                    continue
                if not (top.is_dir() and YEAR_DIR.match(top.name)):
                    self.misplaced(top)
                    continue
                for week_dir in sorted(top.iterdir()):
                    match = WEEK_DIR.match(week_dir.name)
                    if _is_ignored(week_dir):
                        continue
                    if week_dir.is_dir() and match:
                        found.append((int(top.name), int(match.group(1)), week_dir))
                    else:
                        self.misplaced(week_dir)
        weeks = []
        for year, number, week_dir in sorted(found, reverse=True):
            week = self.week(year, number, week_dir)
            if week is not None:
                weeks.append(week)
        return weeks

    def misplaced(self, path: Path) -> None:
        """Todo lo que cuelga de `retos/` fuera de `retos/<YYYY>/w<WW>/`."""
        for file in (_visible_files(path) if path.is_dir() else [path]) or [path]:
            self.error(file, "semana-mal-ubicada", ruta=self.rel(file))

    def challenge(self, year: int, number: int, reto: Path) -> tuple[dict, date, date] | None:
        """Ficha del Reto con sus fechas, o None si falta o no es válida."""
        if not reto.is_file():
            return None
        parsed = self.parse(reto)
        if parsed is None:
            return None
        meta = parsed[0]
        missing = [key for key in CHALLENGE_KEYS if key not in meta]
        if missing:
            self.error(reto, "reto-incompleto", faltan=", ".join(missing))
            return None
        try:
            start = date.fromisocalendar(year, number, 1)
            end = date.fromisocalendar(year, number, 7)
            start = date.fromisoformat(meta["inicio"]) if "inicio" in meta else start
            end = date.fromisoformat(meta["fin"]) if "fin" in meta else end
        except ValueError:
            self.error(reto, "reto-fechas")
            return None
        return meta, start, end

    def week(self, year: int, number: int, week_dir: Path) -> dict | None:
        week_id = f"{year}/w{number:02d}"
        reto = week_dir / "reto.md"
        entries = [p for p in sorted(week_dir.iterdir()) if p != reto and not _is_ignored(p)]
        challenge = self.challenge(year, number, reto)
        if challenge is None:
            files = [f for p in entries for f in (_visible_files(p) if p.is_dir() else [p])]
            if not reto.is_file() and not files:
                self.error(reto, "reto-ausente")
            for file in files:
                self.error(file, "semana-sin-reto", semana=week_id)
            return None
        meta, start, end = challenge

        stories = []
        for path in entries:
            if path.is_dir():
                stories.extend(self.author(week_id, path))
            elif _is_markdown(path):
                self.error(path, "relato-sin-carpeta", archivo=path.name, semana=week_id)
            else:
                self.warning(path, "archivo-extra", archivo=path.name)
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

    def author(self, week_id: str, author_dir: Path) -> list[dict]:
        """Microrrelatos válidos de una carpeta de Autor."""
        entries = [p for p in sorted(author_dir.iterdir()) if not _is_ignored(p)]
        files = [p for p in entries if p.is_file()]
        md_files = [p for p in files if _is_markdown(p)]
        if author_dir.name.casefold() == PLACEHOLDER_AUTHOR:
            for path in md_files or files or [author_dir]:
                self.error(path, "carpeta-tu-usuario")
            return []
        for sub in (p for p in entries if p.is_dir()):
            for path in _visible_files(sub) or [sub]:
                self.error(path, "autor-subcarpeta", archivo=self.rel(path))
        for path in files:
            if not md_files:
                self.error(path, "autor-sin-md", autor=author_dir.name)
            elif not _is_markdown(path):
                self.warning(path, "archivo-extra", archivo=path.name)
        if not files and not any(p.is_dir() for p in entries):
            self.error(author_dir, "autor-sin-md", autor=author_dir.name)

        by_slug: dict[str, list[Path]] = {}
        for path in md_files:
            by_slug.setdefault(slugify(path.stem), []).append(path)
        stories = []
        for path in md_files:
            slug = slugify(path.stem)
            same = [p for p in by_slug[slug] if p != path]
            if slug and same:
                others = ", ".join(f"`{p.name}`" for p in same)
                self.error(path, "slug-duplicado", archivo=path.name, slug=slug, otros=others)
                continue
            story = self.story(week_id, author_dir.name, path)
            if story is not None:
                stories.append(story)
        return stories

    def story(self, week_id: str, author: str, path: Path) -> dict | None:
        parsed = self.parse(path)
        if parsed is None:
            return None
        meta, body, text = parsed
        slug = slugify(path.stem)
        if not slug:
            self.error(path, "slug-vacio", archivo=path.name)
            return None
        title, body = resolve_title(meta.get("titulo"), body)
        if not body.strip():
            self.error(path, "cuerpo-vacio")
            return None
        lines = key_lines(text)
        for key in sorted((k for k in meta if k not in STORY_KEYS), key=lambda k: lines.get(k, 0)):
            self.warning(path, "clave-desconocida", lines.get(key), clave=key)
        words = word_count(body)
        if words > WORD_TARGET:
            self.warning(path, "palabras-de-mas", palabras=words)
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
            "wordCount": words,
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
    builder.result.errors.extend(load_bank(root)[1])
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

    builder.result.weeks = weeks
    return builder.result


def read_changed_files(source: str) -> list[str]:
    """Lista de rutas (una por línea) desde un archivo o desde stdin con `-`."""
    text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip()]


def report(result: BuildResult, changed_files: list[str] | None = None) -> None:
    """Cuenta los problemas: anotaciones en GitHub Actions y texto legible en local.

    Con la lista de archivos de la Pull Request escribe además el Job Summary.
    """
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for issue in result.errors:
            print(messages.anotacion(issue, "error"))
        for issue in result.warnings:
            print(messages.anotacion(issue, "warning"))
    else:
        for issue in result.errors:
            print(messages.linea(issue, "error"), file=sys.stderr)
        for issue in result.warnings:
            print(messages.linea(issue, "warning"), file=sys.stderr)
        if result.errors or result.warnings:
            print(messages.recuento(len(result.errors), len(result.warnings)), file=sys.stderr)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and changed_files is not None:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(messages.resumen(result.errors, result.warnings, changed_files))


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
    parser.add_argument(
        "--changed-files",
        metavar="ARCHIVO",
        help="Archivo con las rutas modificadas en la Pull Request, una por línea "
        "(o '-' para leerlas de stdin). Centra el Job Summary en ellas.",
    )
    args = parser.parse_args(argv)
    changed = read_changed_files(args.changed_files) if args.changed_files else None
    result = build_site(args.root, strict=args.strict)
    report(result, changed)
    if args.strict and result.errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
