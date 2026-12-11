"""Pruebas unitarias de scripts/frontmatter.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from frontmatter import FrontmatterError, parse_frontmatter  # noqa: E402


class ParseFrontmatterTest(unittest.TestCase):
    def test_text_without_frontmatter_is_all_body(self) -> None:
        meta, body = parse_frontmatter("Érase una vez.\n\nFin.\n")
        self.assertEqual(meta, {})
        self.assertEqual(body, "Érase una vez.\n\nFin.\n")

    def test_reads_simple_keys_and_returns_body_after_closing_fence(self) -> None:
        meta, body = parse_frontmatter(
            "---\ntitulo: El último farero\naviso: Duelo\n---\n\nTexto del relato.\n"
        )
        self.assertEqual(meta, {"titulo": "El último farero", "aviso": "Duelo"})
        self.assertEqual(body, "\nTexto del relato.\n")

    def test_keys_tolerate_uppercase_and_accents(self) -> None:
        meta, _ = parse_frontmatter(
            "---\nTítulo: Norte\nRESTRICCIÓN: En segunda persona\nCategoría: Especial\n---\nx\n"
        )
        self.assertEqual(
            meta,
            {
                "titulo": "Norte",
                "restriccion": "En segunda persona",
                "categoria": "Especial",
            },
        )

    def test_empty_values_are_treated_as_absent(self) -> None:
        meta, _ = parse_frontmatter("---\ntitulo:\naviso:   \nnota: ''\n---\nx\n")
        self.assertEqual(meta, {})

    def test_quoted_values_are_unquoted_and_colons_inside_values_are_kept(self) -> None:
        meta, _ = parse_frontmatter(
            '---\ntitulo: "Hora: las doce"\naviso: \'Sangre\'\nnota: Ver: https://example.com\n---\nx\n'
        )
        self.assertEqual(meta["titulo"], "Hora: las doce")
        self.assertEqual(meta["aviso"], "Sangre")
        self.assertEqual(meta["nota"], "Ver: https://example.com")

    def test_multiline_block_scalar_keeps_lines_and_inner_blank_lines(self) -> None:
        meta, body = parse_frontmatter(
            "---\n"
            "titulo: Marea\n"
            "nota: |\n"
            "  Escrito en un tren.\n"
            "\n"
            "  Con *poca* batería.\n"
            "aviso: Mar\n"
            "---\n"
            "Cuerpo.\n"
        )
        self.assertEqual(meta["nota"], "Escrito en un tren.\n\nCon *poca* batería.")
        self.assertEqual(meta["titulo"], "Marea")
        self.assertEqual(meta["aviso"], "Mar")
        self.assertEqual(body, "Cuerpo.\n")

    def test_tolerates_bom_and_windows_line_endings(self) -> None:
        meta, body = parse_frontmatter("﻿---\r\ntitulo: Ceniza\r\n---\r\nUno\r\ndos\r\n")
        self.assertEqual(meta, {"titulo": "Ceniza"})
        self.assertEqual(body, "Uno\ndos\n")

    def test_unclosed_frontmatter_raises(self) -> None:
        with self.assertRaises(FrontmatterError):
            parse_frontmatter("---\ntitulo: Sin cierre\n\nTexto del relato.\n")

    def test_line_without_key_raises(self) -> None:
        with self.assertRaises(FrontmatterError):
            parse_frontmatter("---\ntitulo: Bien\nesto no es una clave\n---\nx\n")

    def test_comment_lines_are_ignored(self) -> None:
        meta, _ = parse_frontmatter("---\n# comentario\ntitulo: Hola\n---\nx\n")
        self.assertEqual(meta, {"titulo": "Hola"})


if __name__ == "__main__":
    unittest.main()
