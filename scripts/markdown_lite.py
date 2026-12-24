"""Markdown mínimo y seguro para el cuerpo y la Nota del autor de un Microrrelato.

Es la única implementación que produce `bodyHtml`, `authorNoteHtml`,
`plainText` y `wordCount`. Todo HTML crudo se escapa y nunca se renderizan
imágenes: de `![alt](url)` solo queda el texto alternativo.

Cuerpo: párrafos separados por línea en blanco, saltos simples como `<br>`,
*cursiva*, **negrita**, ~~tachado~~, citas (`>`), separadores de escena
(`---`, `* * *`) y listas simples (`-`, `*`). Nota del autor: formato en línea,
saltos de línea y enlaces http(s). En ambos, `---` junto a texto es una raya (—),
`\*` deja el signo literal y las entidades HTML (`&mdash;`) se convierten en su carácter.
El énfasis puede abarcar saltos de línea simples, pero no pasar de un párrafo a otro.
"""

from __future__ import annotations

import html
import re
from itertools import groupby

_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~", re.DOTALL)
# Strong text may hold balanced *emphasis* or a loose " * ", so tags always nest.
_STRONG = re.compile(
    r"\*\*(?=\S)((?:[^*]|\*(?=[^\s*])[^*]+\*|(?<=\s)\*(?=\s))+?)(?<=\S)\*\*"
)
_STRONG_UNDERSCORE = re.compile(
    r"(?<!\w)__(?=[^\s_]|_[^\s_])(.+?)(?<=\S)__(?!\w)", re.DOTALL
)
# Emphasis takes already rendered <strong> as a whole, never just one of its tags.
_EM_STAR = re.compile(
    r"\*(?=[^\s*])((?:<strong>(?:(?!</strong>).)*</strong>|(?!</?strong>)[^*]|(?<=\s)\*(?=\s))+?)(?<=\S)\*",
    re.DOTALL,
)
_EM_UNDERSCORE = re.compile(r"(?<!\w)_(?=[^\s_])(.+?)(?<=\S)_(?!\w)", re.DOTALL)
_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_ENTITY = re.compile(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);")
# Escaped signs travel as private-use characters until all markup is resolved.
_LITERAL_BASE = 0xE000
_LITERAL = re.compile("[\ue021-\ue07e]")
_EM_DASH = re.compile(r"(?<!-)---(?!-)")
_SCENE = re.compile(r"^\s*(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$")
_LIST_ITEM = re.compile(r"^\s*[-*+]\s+")
_QUOTE = re.compile(r"^\s*>\s?")

SCENE_HTML = '<p class="escena">* * *</p>'


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def _decode(text: str) -> str:
    """Protege los signos escapados con `\\` y convierte las entidades HTML."""
    text = _ESCAPE.sub(lambda m: chr(_LITERAL_BASE + ord(m.group(1))), text)
    return _ENTITY.sub(lambda m: html.unescape(m.group()), text)


def _literal(match: re.Match[str]) -> str:
    return chr(ord(match.group()) - _LITERAL_BASE)


def _emphasis(text: str) -> str:
    text = _EM_DASH.sub("—", text)
    text = _STRIKE.sub(r"<del>\1</del>", text)
    text = _STRONG.sub(r"<strong>\1</strong>", text)
    text = _STRONG_UNDERSCORE.sub(r"<strong>\1</strong>", text)
    text = _EM_STAR.sub(r"<em>\1</em>", text)
    return _EM_UNDERSCORE.sub(r"<em>\1</em>", text)


def _inline(text: str, *, links: bool = False) -> str:
    """HTML de un texto con saltos de línea; cada tramo sin líneas vacías va aparte."""
    rendered = "".join(
        _inline_run(run, links=links) for run in re.split(r"(\n{2,})", text)
    )
    rendered = _LITERAL.sub(lambda m: _escape(_literal(m)), rendered)
    return rendered.replace("\n", "<br>")


def _inline_run(text: str, *, links: bool) -> str:
    text = _IMAGE.sub(r"\1", _decode(text))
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
    return "".join(_strip_run(run) for run in re.split(r"(\n{2,})", text))


def _strip_run(text: str) -> str:
    text = _EM_DASH.sub("—", _IMAGE.sub(r"\1", _decode(text)))
    for pattern in (_STRIKE, _STRONG, _STRONG_UNDERSCORE, _EM_STAR, _EM_UNDERSCORE):
        text = pattern.sub(r"\1", text)
    return _LITERAL.sub(_literal, text)


def _line_kind(line: str) -> str:
    if _LIST_ITEM.match(line):
        return "lista"
    return "cita" if _QUOTE.match(line) else "parrafo"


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
        if kind == "escena":
            typed.append((kind, lines))
            continue
        for line_kind, group in groupby(lines, key=_line_kind):
            if line_kind == "lista":
                typed.append((line_kind, [_LIST_ITEM.sub("", line) for line in group]))
            elif line_kind == "cita":
                typed.append((line_kind, [_QUOTE.sub("", line) for line in group]))
            else:
                typed.append((line_kind, [line.strip() for line in group]))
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
            parts.append("<blockquote>" + _inline("\n".join(lines)) + "</blockquote>")
        else:
            parts.append("<p>" + _inline("\n".join(lines)) + "</p>")
    return "".join(parts)


def render_note(source: str) -> str:
    """Convierte la Nota del autor en HTML en línea seguro (con `<br>` y enlaces)."""
    lines = source.replace("\r\n", "\n").replace("\r", "\n").strip().split("\n")
    return _inline("\n".join(line.strip() for line in lines), links=True)


def plain_text(source: str) -> str:
    """Texto plano del cuerpo, sin marcas de Markdown ni separadores de escena."""
    return "\n\n".join(
        # List items are independent; elsewhere emphasis may span lines.
        "\n".join(_strip_inline(line) for line in lines)
        if kind == "lista"
        else _strip_inline("\n".join(lines))
        for kind, lines in _blocks(source)
        if kind != "escena"
    )


def word_count(source: str) -> int:
    """Palabras del cuerpo: fragmentos separados por espacios con alguna letra o cifra."""
    return sum(
        1 for token in plain_text(source).split() if any(ch.isalnum() for ch in token)
    )
