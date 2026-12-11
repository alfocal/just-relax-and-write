#!/usr/bin/env python3
"""Sorteo semanal del Reto de Just Relax and Write."""

from __future__ import annotations

import argparse
import os
import random
import re
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from build_site import (
    BANK_PATH,
    CATEGORIES,
    PLACEHOLDER_AUTHOR,
    REPO_URL,
    SITE_URL,
    WEEK_DIR,
    YEAR_DIR,
    load_bank,
    normalize_text,
)
from frontmatter import FrontmatterError, parse_frontmatter

MADRID = ZoneInfo("Europe/Madrid")
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)
# La misma plantilla que PARTICIPATION_TEMPLATE en docs/app.js (lo comprueban las pruebas).
PARTICIPATION_TEMPLATE = (
    "---\ntitulo:\naviso:\nnota:\n---\n\nEscribe aquí tu microrrelato (hasta 250 palabras).\n"
)
WEEK_ID = re.compile(r"^(\d{4})/w(\d{2})$")

MIN_THEMES = 12
MIN_RESTRICTIONS = 3


class GenerationError(Exception):
    """El Reto no se puede generar con los datos dados (mensaje para quien lo lanza)."""


def _pending(candidates: list[str], drawn: list[str]) -> list[str]:
    """Textos de `candidates` que aún no han salido en la vuelta actual.

    Recorre lo ya sorteado en orden: cuando una vuelta agota `candidates`, empieza otra.
    Lo sorteado que no está en `candidates` (retos manuales) no cuenta.
    """
    keys = {normalize_text(text) for text in candidates}
    used: set[str] = set()
    for text in drawn:
        key = normalize_text(text)
        if key in keys:
            used.add(key)
            if used >= keys:
                used.clear()
    return [text for text in candidates if normalize_text(text) not in used]


def available_themes(bank: dict, history: list[dict]) -> list[str]:
    return _pending(bank["temas"], [past["tema"] for past in history])


def available_restrictions(bank: dict, history: list[dict], category: str) -> list[str]:
    drawn = [past["restriccion"] for past in history if past["categoria"] == category]
    return _pending(bank["restricciones"].get(category, []), drawn)


def low_reserve(bank: dict, history: list[dict]) -> list[str]:
    """Avisos de reserva baja del Banco tras el historial dado (vacío si hay de sobra)."""
    notes = []
    themes = len(available_themes(bank, history))
    if themes < MIN_THEMES:
        notes.append(f"Quedan {themes} Temas por sortear (mínimo {MIN_THEMES}).")
    for category in CATEGORIES:
        left = len(available_restrictions(bank, history, category))
        if left < MIN_RESTRICTIONS:
            notes.append(
                f"Quedan {left} Restricciones por sortear en «{category}» (mínimo {MIN_RESTRICTIONS})."
            )
    return notes


def draw(
    bank: dict,
    history: list[dict],
    rng: random.Random,
    *,
    tema: str | None = None,
    categoria: str | None = None,
    restriccion: str | None = None,
) -> dict:
    """Sortea el siguiente Reto a partir del Banco y del historial en orden cronológico.

    Lo que llega a mano (`tema`, `categoria`, `restriccion`) se respeta y solo se sortea el resto.
    """
    if tema is None:
        themes = available_themes(bank, history)
        if not themes:
            raise GenerationError("El Banco de retos no tiene Temas que sortear.")
        tema = rng.choice(themes)
    if restriccion is not None and categoria is None:
        categoria, restriccion = _find_restriction(bank, restriccion)
    elif restriccion is None:
        if categoria is None:
            categories = [cat for cat, items in bank["restricciones"].items() if items]
            if not categories:
                raise GenerationError("El Banco de retos no tiene Restricciones que sortear.")
            previous = history[-1]["categoria"] if history else None
            categoria = rng.choice([cat for cat in categories if cat != previous] or categories)
        candidates = available_restrictions(bank, history, categoria)
        if not candidates:
            raise GenerationError(
                f"El Banco de retos no tiene Restricciones en «{categoria}»: "
                "elige otra categoria o da también la restriccion."
            )
        restriccion = rng.choice(candidates)
    return {"tema": tema, "categoria": categoria, "restriccion": restriccion}


def _find_restriction(bank: dict, text: str) -> tuple[str, str]:
    """Categoría y grafía del Banco de una Restricción dada a mano."""
    key = normalize_text(text)
    for category, items in bank["restricciones"].items():
        for item in items:
            if normalize_text(item) == key:
                return category, item
    raise GenerationError(
        f"«{text}» no está en el Banco de retos: indica también su categoria."
    )

@dataclass
class Generation:
    """Resultado de `generate`: la ficha del Reto de la semana y si se ha escrito ahora."""

    year: int
    week: int
    path: Path
    challenge: dict
    content: str
    created: bool
    low_reserve: list[str] = field(default_factory=list)

    @property
    def week_id(self) -> str:
        return f"{self.year}/w{self.week:02d}"


def read_history(root: Path) -> dict[tuple[int, int], dict]:
    """Retos ya publicados en `retos/<YYYY>/w<WW>/reto.md`, por `(año, semana)`.

    Las fichas ilegibles o incompletas no cuentan: `build_site.py --strict` ya las señala.
    """
    history: dict[tuple[int, int], dict] = {}
    for reto in sorted((root / "retos").glob("*/*/reto.md")):
        week_dir = reto.parent
        match = WEEK_DIR.match(week_dir.name)
        if not (match and YEAR_DIR.match(week_dir.parent.name)):
            continue
        try:
            meta = parse_frontmatter(reto.read_text(encoding="utf-8"))[0]
        except (UnicodeDecodeError, FrontmatterError):
            continue
        if all(key in meta for key in ("tema", "categoria", "restriccion")):
            history[(int(week_dir.parent.name), int(match.group(1)))] = {
                "tema": meta["tema"],
                "categoria": meta["categoria"],
                "restriccion": meta["restriccion"],
            }
    return history


def _frontmatter_value(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _spanish_range(start: date, end: date) -> str:
    """«Del 7 al 13 de diciembre de 2026», con mes y año solo donde cambian."""
    def day(d: date, month: bool, year: bool) -> str:
        text = str(d.day)
        if month:
            text += f" de {MONTHS[d.month - 1]}"
        if year:
            text += f" de {d.year}"
        return text

    same_year = start.year == end.year
    same_month = same_year and start.month == end.month
    return f"Del {day(start, not same_month, not same_year)} al {day(end, True, True)}"


def participation_link(year: int, week: int) -> str:
    """Editor de GitHub con la carpeta de la semana y la plantilla de la web ya puestas."""
    query = "filename=" + quote(f"{PLACEHOLDER_AUTHOR}/mi-microrrelato.md", safe="/")
    query += "&value=" + quote(PARTICIPATION_TEMPLATE, safe="")
    return f"{REPO_URL}/new/main/retos/{year}/w{week:02d}?{query}"


def render_challenge(year: int, week: int, challenge: dict) -> str:
    """Contenido de `reto.md`: frontmatter completo y cuerpo legible en GitHub."""
    start = date.fromisocalendar(year, week, 1)
    end = date.fromisocalendar(year, week, 7)
    tema, categoria, restriccion = (
        " ".join(challenge[key].split()) for key in ("tema", "categoria", "restriccion")
    )
    return "\n".join(
        [
            "---",
            f"semana: {year}/w{week:02d}",
            f"inicio: {start.isoformat()}",
            f"fin: {end.isoformat()}",
            f"tema: {_frontmatter_value(tema)}",
            f"categoria: {_frontmatter_value(categoria)}",
            f"restriccion: {_frontmatter_value(restriccion)}",
            "---",
            "",
            f"# Semana {week} ({year}): {tema}",
            "",
            f"{_spanish_range(start, end)}.",
            "",
            f"- **Tema**: {tema}",
            f"- **Restricción** ({categoria}): {restriccion}",
            "",
            f"**[Participa con tu microrrelato]({participation_link(year, week)})**: "
            f"abre el editor de GitHub en la carpeta de esta semana. Cambia `{PLACEHOLDER_AUTHOR}` "
            "por tu usuario de GitHub y `mi-microrrelato` por el nombre que quieras darle.",
            "",
            "¿Primera vez? Lee la [guía de participación](../../README.md).",
            "",
            f"Lee los microrrelatos de la semana en {SITE_URL}r/{year}/w{week:02d}/",
            "",
        ]
    )


def parse_week(text: str) -> tuple[int, int]:
    """`YYYY/wWW` → `(año, semana)` si es una semana ISO que existe."""
    match = WEEK_ID.match(text.strip())
    if match:
        year, week = int(match.group(1)), int(match.group(2))
        try:
            date.fromisocalendar(year, week, 1)
            return year, week
        except ValueError:
            pass
    raise GenerationError(f"«{text}» no es una semana válida: usa el formato YYYY/wWW (por ejemplo, 2026/w50).")


def _bank_for_draw(root: Path) -> dict:
    bank, problems = load_bank(root)
    if problems:
        raise GenerationError(
            f"{BANK_PATH} tiene errores: revísalo con python3 scripts/build_site.py --strict."
        )
    if bank is None:
        raise GenerationError(
            f"Falta {BANK_PATH}: sin Banco de retos hay que dar a mano tema, categoria y restriccion."
        )
    return bank


def generate(
    root: Path,
    *,
    semana: str | None = None,
    tema: str | None = None,
    categoria: str | None = None,
    restriccion: str | None = None,
    forzar: bool = False,
    dry_run: bool = False,
    now: datetime | None = None,
    rng: random.Random | None = None,
) -> Generation:
    """Sortea y escribe la ficha del Reto de la semana (por defecto, la actual en Madrid).

    Si la semana ya tiene `reto.md`, no lo toca salvo con `forzar`; con `dry_run` no escribe nada.
    """
    rng = rng or random.Random()
    if semana:
        year, week = parse_week(semana)
    else:
        now = now or datetime.now(timezone.utc)
        year, week, _ = now.astimezone(MADRID).isocalendar()
    path = root / "retos" / str(year) / f"w{week:02d}" / "reto.md"
    history = read_history(root)
    if path.exists() and not forzar:
        existing = history.get((year, week))
        if existing is None:
            raise GenerationError(
                f"{path.relative_to(root)} ya existe pero no se puede leer: arréglalo o usa --forzar."
            )
        generation = Generation(year, week, path, existing, path.read_text(encoding="utf-8"), created=False)
        generation.low_reserve = _reserve_after(root, history)
        return generation

    previous = [history[key] for key in sorted(history) if key < (year, week)]
    manual = {"tema": tema, "categoria": categoria, "restriccion": restriccion}
    manual = {key: " ".join((value or "").split()) or None for key, value in manual.items()}
    if all(manual.values()):
        challenge = manual
    else:
        challenge = draw(_bank_for_draw(root), previous, rng, **manual)
    content = render_challenge(year, week, challenge)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    generation = Generation(year, week, path, challenge, content, created=not dry_run)
    generation.low_reserve = _reserve_after(root, {**history, (year, week): challenge})
    return generation


def _reserve_after(root: Path, history: dict[tuple[int, int], dict]) -> list[str]:
    """Avisos de reserva baja con el historial dado; sin Banco válido no hay nada que avisar."""
    bank = load_bank(root)[0]
    return low_reserve(bank, [history[key] for key in sorted(history)]) if bank else []


def release_notes(generation: Generation) -> str:
    """Cuerpo de la GitHub Release semanal (el Aviso semanal)."""
    challenge = generation.challenge
    return "\n".join(
        [
            f"**Tema**: {challenge['tema']}",
            f"**Restricción** ({challenge['categoria']}): {challenge['restriccion']}",
            "",
            f"Lee y comparte el Reto: {SITE_URL}r/{generation.week_id}/",
            f"¿Primera vez? Cómo participar: {REPO_URL}/blob/main/retos/README.md",
        ]
    )


def _github_outputs(generation: Generation, root: Path) -> dict[str, str]:
    return {
        "creado": "true" if generation.created else "false",
        "semana": generation.week_id,
        "etiqueta": f"{generation.year}-w{generation.week:02d}",
        "ruta": generation.path.relative_to(root).as_posix(),
        "titulo_release": f"Semana {generation.week} ({generation.year}) — {generation.challenge['tema']}",
        "notas_release": release_notes(generation),
        "reserva_baja": "true" if generation.low_reserve else "false",
        "reserva_detalle": "\n".join(f"- {note}" for note in generation.low_reserve),
    }


def write_github_outputs(path: str, outputs: dict[str, str]) -> None:
    """Añade las salidas al archivo `GITHUB_OUTPUT` (las de varias líneas, con delimitador)."""
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                delimiter = f"FIN_{uuid.uuid4().hex}"
                handle.write(f"{key}<<{delimiter}\n{value}\n{delimiter}\n")
            else:
                handle.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sortea el Reto semanal y escribe retos/<YYYY>/w<WW>/reto.md. "
        "Los parámetros vacíos cuentan como no dados."
    )
    parser.add_argument("--semana", help="Semana ISO YYYY/wWW (por defecto, la actual en Madrid).")
    parser.add_argument("--tema", help="Tema a mano en vez de sorteado.")
    parser.add_argument("--categoria", help="Categoría de la Restricción (sortea dentro de ella si no das restricción).")
    parser.add_argument("--restriccion", help="Restricción a mano (sin categoría, se busca en el Banco).")
    parser.add_argument("--forzar", action="store_true", help="Reescribe el Reto aunque la semana ya lo tenga.")
    parser.add_argument("--dry-run", action="store_true", help="Muestra la ficha sin escribir nada.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Directorio raíz del repositorio.",
    )
    args = parser.parse_args(argv)
    try:
        generation = generate(
            args.root,
            semana=args.semana or None,
            tema=args.tema,
            categoria=args.categoria,
            restriccion=args.restriccion,
            forzar=args.forzar,
            dry_run=args.dry_run,
        )
    except GenerationError as exc:
        prefix = "::error::" if os.environ.get("GITHUB_ACTIONS") == "true" else "Error: "
        print(f"{prefix}{exc}", file=sys.stderr)
        return 1

    ruta = generation.path.relative_to(args.root).as_posix()
    if args.dry_run:
        print(f"Sin escribir nada (--dry-run). Así quedaría {ruta}:\n")
        print(generation.content)
    elif generation.created:
        print(f"Reto de la semana {generation.week_id} escrito en {ruta}.")
    else:
        print(f"La semana {generation.week_id} ya tiene Reto en {ruta}: no se toca (usa --forzar para rehacerlo).")
    for note in generation.low_reserve:
        print(f"Reserva baja en el Banco de retos: {note}")

    outputs_path = os.environ.get("GITHUB_OUTPUT")
    if outputs_path and not args.dry_run:
        write_github_outputs(outputs_path, _github_outputs(generation, args.root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
