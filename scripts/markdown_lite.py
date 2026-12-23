"""Markdown mínimo y seguro para el cuerpo y la Nota del autor de un Microrrelato.

Es la única implementación que produce `bodyHtml`, `authorNoteHtml`,
`plainText` y `wordCount`. Todo HTML crudo se escapa y nunca se renderizan
imágenes: de `![alt](url)` solo queda el texto alternativo.

Cuerpo: párrafos separados por línea en blanco, saltos simples como `<br>`,
*cursiva*, **negrita**, ~~tachado~~, citas (`>`), separadores de escena
(`---`, `* * *`) y listas simples (`-`, `*`). Nota del autor: formato en línea,
saltos de línea y enlaces http(s). En ambos, `---` junto a texto es una raya (—).
"""

from __future__ import annotations

import html
import re

_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_STRONG = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_EM_STAR = re.compile(r"\*(?=\S)(.+?)(?<=\S)\*")
_EM_UNDERSCORE = re.compile(r"(?<!\w)_(?=\S)(.+?)(?<=\S)_(?!\w)")
_EM_DASH = re.compile(r"(?<!-)---(?!-)")
_SCENE = re.compile(r"^\s*(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$")
_LIST_ITEM = re.compile(r"^\s*[-*+]\s+")
_QUOTE = re.compile(r"^\s*>\s?")

SCENE_HTML = '<p class="escena">* * *</p>'


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def _emphasis(text: str) -> str:
    text = _EM_DASH.sub("—", text)
    text = _STRIKE.sub(r"<del>\1</del>", text)
    text = _STRONG.sub(r"<strong>\1</strong>", text)
    text = _EM_STAR.sub(r"<em>\1</em>", text)
    return _EM_UNDERSCORE.sub(r"<em>\1</em>", text)


def _inline(text: str, *, links: bool = False) -> str:
    text = _IMAGE.sub(r"\1", text)
    escaped = _escape(text)
    if not links:
        return _emphasis(escaped)

    anchors: list[str] = []

    def keep(match: re.Match[str]) -> str:
        anchors.append(
            f'<a href="{match.group(2)}" rel="noopener nofollow" target="_blank">'
            f"{_emphasis(match.group(1))}</a>"
        )
        return f"\x00{len(anchors) - 1}\x00"

    with_tokens = _emphasis(_LINK.sub(keep, escaped))
    return re.sub(r"\x00(\d+)\x00", lambda m: anchors[int(m.group(1))], with_tokens)


def _strip_inline(text: str) -> str:
    text = _EM_DASH.sub("—", _IMAGE.sub(r"\1", text))
    for pattern in (_STRIKE, _STRONG, _EM_STAR, _EM_UNDERSCORE):
        text = pattern.sub(r"\1", text)
    return text


def _blocks(source: str) -> list[tuple[str, list[str]]]:
    """Divide el cuerpo en bloques `(tipo, líneas)`: escena, lista, cita o párrafo."""
    source = source.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    blocks: list[tuple[str, list[str]]] = []
    for chunk in re.split(r"\n[ \t]*\n", source):
        current: list[str] = []
        for line in chunk.split("\n"):
            line = line.rstrip()
            if _SCENE.match(line):
                if current:
                    blocks.append(("parrafo", current))
                    current = []
                blocks.append(("escena", []))
            elif line.strip():
                current.append(line)
        if current:
            blocks.append(("parrafo", current))

    typed: list[tuple[str, list[str]]] = []
    for kind, lines in blocks:
        if kind == "parrafo" and all(_LIST_ITEM.match(line) for line in lines):
            typed.append(("lista", [_LIST_ITEM.sub("", line) for line in lines]))
        elif kind == "parrafo" and all(_QUOTE.match(line) for line in lines):
            typed.append(("cita", [_QUOTE.sub("", line) for line in lines]))
        else:
            typed.append((kind, [line.strip() for line in lines]))
    return typed


def render_body(source: str) -> str:
    """Convierte el cuerpo de un Microrrelato en HTML seguro."""
    parts: list[str] = []
    for kind, lines in _blocks(source):
        if kind == "escena":
            parts.append(SCENE_HTML)
        elif kind == "lista":
            items = "".join(f"<li>{_inline(line)}</li>" for line in lines)
            parts.append(f"<ul>{items}</ul>")
        elif kind == "cita":
            parts.append("<blockquote>" + "<br>".join(_inline(l) for l in lines) + "</blockquote>")
        else:
            parts.append("<p>" + "<br>".join(_inline(l) for l in lines) + "</p>")
    return "".join(parts)


def render_note(source: str) -> str:
    """Convierte la Nota del autor en HTML en línea seguro (con `<br>` y enlaces)."""
    lines = source.replace("\r\n", "\n").replace("\r", "\n").strip().split("\n")
    return "<br>".join(_inline(line.strip(), links=True) for line in lines)


def plain_text(source: str) -> str:
    """Texto plano del cuerpo, sin marcas de Markdown ni separadores de escena."""
    return "\n\n".join(
        "\n".join(_strip_inline(line) for line in lines)
        for kind, lines in _blocks(source)
        if kind != "escena"
    )


def word_count(source: str) -> int:
    """Palabras del cuerpo: fragmentos separados por espacios con alguna letra o cifra."""
    return sum(
        1 for token in plain_text(source).split() if any(ch.isalnum() for ch in token)
    )
