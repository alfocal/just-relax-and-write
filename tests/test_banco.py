"""Pruebas del Banco de retos real en banco/retos.json."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build_site  # noqa: E402

MIN_TEMAS = 240
MIN_RESTRICCIONES_POR_CATEGORIA = 15


class BancoRealTest(unittest.TestCase):
    def setUp(self) -> None:
        self.banco, self.problemas = build_site.load_bank(ROOT)

    def test_el_banco_existe_y_es_valido(self) -> None:
        self.assertEqual(self.problemas, [])
        self.assertIsNotNone(self.banco)

    def test_tiene_unos_250_temas(self) -> None:
        self.assertIsNotNone(self.banco)
        self.assertGreaterEqual(len(self.banco["temas"]), MIN_TEMAS)

    def test_reparte_las_restricciones_entre_las_5_categorias(self) -> None:
        self.assertIsNotNone(self.banco)
        for categoria in build_site.CATEGORIES:
            with self.subTest(categoria=categoria):
                self.assertGreaterEqual(
                    len(self.banco["restricciones"][categoria]), MIN_RESTRICCIONES_POR_CATEGORIA
                )


if __name__ == "__main__":
    unittest.main()
