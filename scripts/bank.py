"""Banco de retos: lectura y validación de `banco/retos.json`.

Lo usan `build_site.py` (que señala sus problemas en cada Pull Request) y
`generate_challenge.py` (que sortea de él el Reto de cada semana).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import messages
from frontmatter import normalize_key
from messages import Issue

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
    return " ".join(normalize_key(text).split())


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
