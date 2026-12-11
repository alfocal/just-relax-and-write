"""Frontmatter YAML ligero sin dependencias para Retos y Microrrelatos.

Admite pares `clave: valor` en una línea, valores entre comillas, bloques
multilínea `clave: |` con sangría y comentarios `#`. Las claves se normalizan
a minúsculas sin tildes y los valores vacíos se tratan como ausentes.
"""

from __future__ import annotations

import re
import unicodedata

FENCE = "---"
_KEY_LINE = re.compile(r"^([^\s:#][^:]*?)\s*:(?:\s+(.*)|\s*)$")
_BLOCK_INDICATOR = re.compile(r"^[|>][+-]?$")


class FrontmatterError(ValueError):
    """El frontmatter está abierto sin cerrar o contiene líneas no válidas."""

    def __init__(self, code: str, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.line = line


def normalize_key(key: str) -> str:
    """Sin tildes ni mayúsculas: así se comparan claves, títulos y textos del Banco de retos."""
    decomposed = unicodedata.normalize("NFKD", key.strip().casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_newlines(text: str) -> str:
    return text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        inner = value[1:-1]
        if value[0] == '"':
            return inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner.replace("''", "'")
    return value


def _dedent_block(lines: list[str]) -> str:
    indents = [len(line) - len(line.lstrip(" ")) for line in lines if line.strip()]
    cut = min(indents) if indents else 0
    return "\n".join(line[cut:] if line.strip() else "" for line in lines).strip("\n")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Separa el frontmatter opcional del cuerpo.

    Devuelve `(metadatos, cuerpo)`. Lanza `FrontmatterError` si el bloque se
    abre con `---` y no se cierra, o si contiene una línea sin `clave:`.
    """
    text = normalize_newlines(text)
    lines = text.split("\n")
    if not lines or lines[0].strip() != FENCE:
        return {}, text

    try:
        closing = next(i for i in range(1, len(lines)) if lines[i].strip() == FENCE)
    except StopIteration:
        raise FrontmatterError(
            "frontmatter-sin-cierre",
            "El frontmatter empieza con '---' pero no tiene el '---' de cierre.",
            line=1,
        ) from None

    meta: dict[str, str] = {}
    i = 1
    while i < closing:
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        match = _KEY_LINE.match(line)
        if not match or line[0].isspace():
            raise FrontmatterError(
                "frontmatter-linea-invalida",
                f"La línea {i + 1} del frontmatter no tiene el formato 'clave: valor'.",
                line=i + 1,
            )
        key = normalize_key(match.group(1))
        raw = (match.group(2) or "").strip()
        i += 1
        if _BLOCK_INDICATOR.match(raw):
            block: list[str] = []
            while i < closing and (not lines[i].strip() or lines[i][0].isspace()):
                block.append(lines[i])
                i += 1
            value = _dedent_block(block)
            if raw.startswith(">"):
                value = re.sub(r"(?<!\n)\n(?!\n)", " ", value)
        else:
            value = _unquote(raw).strip()
        if value:
            meta[key] = value

    body = "\n".join(lines[closing + 1 :])
    return meta, body


def key_lines(text: str) -> dict[str, int]:
    """Línea (contando desde 1) de cada clave normalizada del frontmatter."""
    lines = normalize_newlines(text).split("\n")
    found: dict[str, int] = {}
    if not lines or lines[0].strip() != FENCE:
        return found
    for i, line in enumerate(lines[1:], start=2):
        if line.strip() == FENCE:
            break
        match = _KEY_LINE.match(line)
        if match and not line[0].isspace():
            found.setdefault(normalize_key(match.group(1)), i)
    return found
