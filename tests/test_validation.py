"""Pruebas de la validación estricta de envíos en scripts/build_site.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

RETO = """---
semana: 2026/w50
inicio: 2026-12-07
fin: 2026-12-13
tema: Brújula
categoria: Elemento obligatorio
restriccion: Debe aparecer una llave oxidada
---
"""

W50 = "retos/2026/w50"


def write(path: Path, text: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


class SubmissionValidationTest(unittest.TestCase):
    NOW = datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        self.week = self.repo / W50
        write(self.week / "reto.md", RETO)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def build(self):
        import build_site

        result = build_site.build_site(self.repo, strict=True, now=self.NOW)
        data = json.loads((self.repo / "docs" / "data.json").read_text(encoding="utf-8"))
        slugs = [f"{s['author']}/{s['slug']}" for w in data["weeks"] for s in w["stories"]]
        return result, slugs

    def errors(self, result) -> list[tuple[str, str]]:
        return [(e.path, e.code) for e in result.errors]

    def warnings(self, result) -> list[tuple[str, str]]:
        return [(w.path, w.code) for w in result.warnings]

    # Errores que bloquean

    def test_folder_literally_named_tu_usuario_blocks(self) -> None:
        write(self.week / "tu-usuario" / "mi-microrrelato.md", "Texto.\n")

        result, slugs = self.build()

        self.assertEqual(self.errors(result), [(f"{W50}/tu-usuario/mi-microrrelato.md", "carpeta-tu-usuario")])
        self.assertEqual(slugs, [])
        self.assertIn("tu usuario de GitHub", result.errors[0].message)

    def test_unreadable_or_empty_stories_block(self) -> None:
        write(self.week / "ana" / "latin1.md", "Canción de cuna\n".encode("latin-1"))
        write(self.week / "ana" / "sin-cierre.md", "---\ntitulo: Faro\n\nTexto.\n")
        write(self.week / "ana" / "linea-rara.md", "---\ntitulo: Faro\nesto no es clave\n---\nTexto.\n")
        write(self.week / "ana" / "vacio.md", "---\ntitulo: Nada\n---\n\n# Nada\n\n")
        write(self.week / "ana" / "¿¡!?.md", "Texto.\n")
        write(self.week / "ana" / "bien.md", "Texto.\n")

        result, slugs = self.build()

        self.assertEqual(
            sorted((e.path, e.code, e.line) for e in result.errors),
            [
                (f"{W50}/ana/latin1.md", "utf8-invalido", None),
                (f"{W50}/ana/linea-rara.md", "frontmatter-linea-invalida", 3),
                (f"{W50}/ana/sin-cierre.md", "frontmatter-sin-cierre", 1),
                (f"{W50}/ana/vacio.md", "cuerpo-vacio", None),
                (f"{W50}/ana/¿¡!?.md", "slug-vacio", None),
            ],
        )
        self.assertEqual(slugs, ["ana/bien"])

    def test_challenge_with_invalid_dates_blocks(self) -> None:
        write(self.repo / "retos" / "2026" / "w51" / "reto.md", RETO.replace("2026-12-13", "13/12/2026"))

        result, _ = self.build()

        self.assertEqual(self.errors(result), [("retos/2026/w51/reto.md", "reto-fechas")])

    def test_empty_folders_are_ignored_because_git_does_not_track_them(self) -> None:
        for folder in ("2026/w52", "2026/w50/ana", "2026/w50/luis/borradores", "2026/semana-1", "w9"):
            (self.repo / "retos" / folder).mkdir(parents=True)
        write(self.week / "luis" / "bien.md", "Texto.\n")

        result, slugs = self.build()

        self.assertEqual((result.errors, result.warnings), ([], []))
        self.assertEqual(slugs, ["luis/bien"])

    def test_files_with_the_same_slug_in_one_author_folder_block(self) -> None:
        write(self.week / "ana" / "El faro.md", "Uno.\n")
        write(self.week / "ana" / "el-faro.md", "Dos.\n")
        write(self.week / "ana" / "otro.md", "Tres.\n")
        write(self.week / "luis" / "el-faro.md", "Cuatro.\n")

        result, slugs = self.build()

        self.assertEqual(
            self.errors(result),
            [(f"{W50}/ana/El faro.md", "slug-duplicado"), (f"{W50}/ana/el-faro.md", "slug-duplicado")],
        )
        self.assertIn("`el-faro.md`", result.errors[0].message)
        self.assertEqual(sorted(slugs), ["ana/otro", "luis/el-faro"])

    def test_subfolders_inside_an_author_folder_block(self) -> None:
        write(self.week / "ana" / "bien.md", "Texto.\n")
        write(self.week / "ana" / "borradores" / "uno.md", "Texto.\n")
        write(self.week / "ana" / "borradores" / "notas" / "dos.txt", "Texto.\n")

        result, slugs = self.build()

        self.assertEqual(
            self.errors(result),
            [
                (f"{W50}/ana/borradores/notas/dos.txt", "autor-subcarpeta"),
                (f"{W50}/ana/borradores/uno.md", "autor-subcarpeta"),
            ],
        )
        self.assertEqual(slugs, ["ana/bien"])

    def test_author_folder_without_markdown_blocks(self) -> None:
        write(self.week / "ana" / "el-faro.docx", b"PK\x03\x04")
        write(self.week / "ana" / ".DS_Store", b"\x00")

        result, slugs = self.build()

        self.assertEqual(self.errors(result), [(f"{W50}/ana/el-faro.docx", "autor-sin-md")])
        self.assertEqual(result.warnings, [])
        self.assertEqual(slugs, [])

    def test_files_outside_a_week_folder_block(self) -> None:
        write(self.repo / "retos" / "README.md", "Guía\n")
        write(self.repo / "retos" / "LICENSE", "CC BY-NC-ND 4.0\n")
        write(self.repo / "retos" / "mi-relato.md", "Texto.\n")
        write(self.repo / "retos" / "w50" / "ana" / "a.md", "Texto.\n")
        write(self.repo / "retos" / "2026" / "semana-50" / "ana" / "b.md", "Texto.\n")
        write(self.repo / "retos" / "2026" / "c.md", "Texto.\n")
        write(self.repo / "retos" / "2026" / ".DS_Store", b"\x00")

        result, slugs = self.build()

        self.assertEqual(
            self.errors(result),
            [
                ("retos/2026/c.md", "semana-mal-ubicada"),
                ("retos/2026/semana-50/ana/b.md", "semana-mal-ubicada"),
                ("retos/mi-relato.md", "semana-mal-ubicada"),
                ("retos/w50/ana/a.md", "semana-mal-ubicada"),
            ],
        )
        self.assertEqual(slugs, [])

    def test_story_loose_in_the_week_folder_blocks(self) -> None:
        write(self.week / "el-faro.md", "Texto.\n")

        result, _ = self.build()

        self.assertEqual(self.errors(result), [(f"{W50}/el-faro.md", "relato-sin-carpeta")])
        self.assertIn("retos/2026/w50/<tu-usuario>/el-faro.md", result.errors[0].message)

    def test_stories_in_a_week_without_challenge_block(self) -> None:
        write(self.repo / "retos" / "2026" / "w51" / "ana" / "x.md", "Texto.\n")
        write(self.repo / "retos" / "2026" / "w52" / "reto.md", "---\ntema: Nieve\n---\n")
        write(self.repo / "retos" / "2026" / "w52" / "luis" / "y.md", "Texto.\n")

        result, _ = self.build()

        self.assertEqual(
            self.errors(result),
            [
                ("retos/2026/w52/reto.md", "reto-incompleto"),
                ("retos/2026/w52/luis/y.md", "semana-sin-reto"),
                ("retos/2026/w51/ana/x.md", "semana-sin-reto"),
            ],
        )

    def test_system_copy_folders_are_ignored_silently(self) -> None:
        write(self.week / "ana" / "el-faro.md", "Texto.\n")
        write(self.week / "ana copia" / "el-faro.md", "Texto.\n")
        write(self.week / "ana copy 2" / "el-faro.md", "Texto.\n")
        write(self.week / "ana" / "viejos copy" / "x.md", "Texto.\n")

        result, slugs = self.build()

        self.assertEqual((result.errors, result.warnings), ([], []))
        self.assertEqual(slugs, ["ana/el-faro"])

    # Avisos que no bloquean

    def test_extra_non_markdown_files_next_to_stories_only_warn(self) -> None:
        write(self.week / "ana" / "el-faro.md", "Texto.\n")
        write(self.week / "ana" / "foto.jpg", b"\xff\xd8")
        write(self.week / "ana" / "Thumbs.db", b"\x00")

        result, slugs = self.build()

        self.assertEqual(result.errors, [])
        self.assertEqual(self.warnings(result), [(f"{W50}/ana/foto.jpg", "archivo-extra")])
        self.assertEqual(slugs, ["ana/el-faro"])

    def test_body_over_250_words_only_warns(self) -> None:
        write(
            self.week / "ana" / "largo.md",
            "---\ntitulo: Largo\nnota: Estas palabras de la nota no cuentan para nada.\n---\n"
            + "palabra " * 251,
        )
        write(self.week / "ana" / "justo.md", "palabra " * 250)

        result, slugs = self.build()

        self.assertEqual(result.errors, [])
        self.assertEqual(self.warnings(result), [(f"{W50}/ana/largo.md", "palabras-de-mas")])
        self.assertIn("251 palabras", result.warnings[0].message)
        self.assertEqual(sorted(slugs), ["ana/justo", "ana/largo"])

    def test_unknown_frontmatter_keys_only_warn_with_their_line(self) -> None:
        write(
            self.week / "ana" / "el-faro.md",
            "---\nTítulo: El faro\ntags: mar\naviso:\nNota: |\n  Hola.\nautor: Ana\n---\nTexto.\n",
        )

        result, slugs = self.build()

        self.assertEqual(result.errors, [])
        self.assertEqual(
            [(w.path, w.code, w.line) for w in result.warnings],
            [(f"{W50}/ana/el-faro.md", "clave-desconocida", 3), (f"{W50}/ana/el-faro.md", "clave-desconocida", 7)],
        )
        self.assertIn("`tags`", result.warnings[0].message)
        self.assertEqual(slugs, ["ana/el-faro"])

    def test_markdown_extension_is_case_insensitive(self) -> None:
        write(self.week / "ana" / "El Faro.MD", "Texto.\n")

        result, slugs = self.build()

        self.assertEqual((result.errors, result.warnings), ([], []))
        self.assertEqual(slugs, ["ana/el-faro"])


VALID_BANK = {
    "temas": ["Brújula", "Ventana"],
    "restricciones": {
        "Tono o género": ["En tono de humor seco"],
        "Elemento obligatorio": ["Debe aparecer una llave oxidada"],
        "Inicio o cierre": ["Termina con una pregunta"],
        "Voz / punto de vista": ["En segunda persona"],
        "Regla formal ligera": [],
    },
}


class BankValidationTest(unittest.TestCase):
    BANK = "banco/retos.json"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def validate(self, content: str | bytes | dict | list) -> list[tuple[str, str, int | None]]:
        import build_site

        if not isinstance(content, (str, bytes)):
            content = json.dumps(content, ensure_ascii=False, indent=2)
        write(self.repo / self.BANK, content)
        result = build_site.build_site(self.repo, strict=True)
        return [(e.path, e.code, e.line) for e in result.errors]

    def test_missing_bank_is_not_an_error(self) -> None:
        import build_site

        self.assertEqual(build_site.build_site(self.repo, strict=True).errors, [])

    def test_well_formed_bank_passes(self) -> None:
        self.assertEqual(self.validate(VALID_BANK), [])

    def test_invalid_json_or_utf8_blocks(self) -> None:
        self.assertEqual(
            self.validate('{\n  "temas": ["Brújula",]\n}'),
            [(self.BANK, "banco-ilegible", 2)],
        )
        self.assertEqual(
            self.validate('{"temas": ["Brújula"]}'.encode("latin-1")),
            [(self.BANK, "banco-ilegible", None)],
        )

    def test_wrong_shape_blocks(self) -> None:
        cases = [
            ["Brújula"],
            {**VALID_BANK, "temas": "Brújula"},
            {**VALID_BANK, "temas": ["Brújula", 7]},
            {**VALID_BANK, "restricciones": ["En segunda persona"]},
            {**VALID_BANK, "restricciones": {**VALID_BANK["restricciones"], "Inicio o cierre": "Termina"}},
            {"temas": ["Brújula"]},
            {**VALID_BANK, "Temas": []},
        ]
        for bank in cases:
            with self.subTest(bank=bank):
                self.assertEqual([c for _, c, _ in self.validate(bank)], ["banco-estructura"])

    def test_categories_must_be_exactly_the_five_canonical_ones(self) -> None:
        restricciones = dict(VALID_BANK["restricciones"])
        del restricciones["Regla formal ligera"]
        restricciones["Tono o genero"] = ["Como una carta"]

        self.assertEqual(
            [c for _, c, _ in self.validate({**VALID_BANK, "restricciones": restricciones})],
            ["banco-categoria-desconocida", "banco-categoria-ausente"],
        )

    def test_empty_texts_block_with_their_line(self) -> None:
        bank = {**VALID_BANK, "temas": ["Brújula", "  "]}
        bank["restricciones"] = {**VALID_BANK["restricciones"], "Regla formal ligera": [""]}

        errors = self.validate(bank)

        self.assertEqual(
            errors,
            [(self.BANK, "banco-texto-vacio", 4), (self.BANK, "banco-texto-vacio", 20)],
        )

    def test_normalized_duplicates_block(self) -> None:
        bank = {**VALID_BANK, "temas": ["Brújula", "Ventana", "  brujula "]}
        bank["restricciones"] = {
            **VALID_BANK["restricciones"],
            "Regla formal ligera": ["En  SEGUNDA persona"],
        }

        errors = self.validate(bank)

        self.assertEqual([c for _, c, _ in errors], ["banco-duplicado", "banco-duplicado"])
        self.assertEqual(errors[0][2], 5)


if __name__ == "__main__":
    unittest.main()
