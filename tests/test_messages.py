"""Pruebas del catálogo de mensajes de validación (scripts/messages.py)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

GUIDE = "https://github.com/alfocal/just-relax-and-write/blob/main/retos/README.md"


class CatalogTest(unittest.TestCase):
    def test_message_explains_what_happens_and_how_to_fix_it(self) -> None:
        import messages

        text = messages.texto("palabras-de-mas", palabras=263)

        self.assertIn("263 palabras", text)
        self.assertIn("se publicará igual", text)

    def test_every_entry_links_to_a_section_of_a_guide(self) -> None:
        import messages

        self.assertEqual(
            messages.enlace("carpeta-tu-usuario"),
            GUIDE + "#carpeta-y-nombre-del-archivo",
        )
        for code in messages.CATALOGO:
            with self.subTest(code=code):
                self.assertRegex(
                    messages.enlace(code),
                    r"^https://github\.com/alfocal/just-relax-and-write/blob/main/"
                    r"(retos|banco)/README\.md#[^\s#]+$",
                )

    def test_every_guide_anchor_exists_as_a_heading(self) -> None:
        import messages

        anchors = {
            "retos": _anchors(ROOT / "retos" / "README.md"),
            "banco": _anchors(ROOT / "banco" / "README.md"),
        }
        for code in messages.CATALOGO:
            with self.subTest(code=code):
                url = messages.enlace(code)
                folder = url.split("/blob/main/")[1].split("/")[0]
                self.assertIn(url.split("#")[1], anchors[folder])

    def test_messages_use_tuteo(self) -> None:
        import messages

        for code, entry in messages.CATALOGO.items():
            with self.subTest(code=code):
                self.assertNotRegex(entry.como_arreglarlo, r"\b(usted|su archivo|revise|corrija)\b")

    def test_unknown_code_fails_loudly(self) -> None:
        import messages

        with self.assertRaises(KeyError):
            messages.texto("no-existe")


def _anchors(path: Path) -> set[str]:
    """Anclas al estilo de GitHub: minúsculas, sin puntuación y espacios a guiones."""
    import re

    anchors = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^#{1,6}\s+(.*)$", line)
        if match:
            title = match.group(1).strip().lower()
            title = re.sub(r"[^\w\- ]", "", title)
            anchors.add(title.replace(" ", "-"))
    return anchors


if __name__ == "__main__":
    unittest.main()
