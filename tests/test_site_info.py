"""Pruebas de los textos compartidos de scripts/site_info.py."""

from __future__ import annotations

import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import site_info  # noqa: E402

W50 = (date(2026, 12, 7), date(2026, 12, 13))
W49 = (date(2026, 11, 30), date(2026, 12, 6))
W53 = (date(2026, 12, 28), date(2027, 1, 3))


class DateRangeTest(unittest.TestCase):
    def test_como_en_la_portada_del_cuadernillo(self) -> None:
        self.assertEqual(site_info.date_range(*W50), "7–13 de diciembre de 2026")
        self.assertEqual(site_info.date_range(*W49), "30 de noviembre – 6 de diciembre de 2026")
        self.assertEqual(site_info.date_range(*W53), "28 de diciembre de 2026 – 3 de enero de 2027")

    def test_en_una_frase(self) -> None:
        self.assertEqual(site_info.date_range(*W50, prose=True), "Del 7 al 13 de diciembre de 2026")
        self.assertEqual(
            site_info.date_range(*W49, prose=True), "Del 30 de noviembre al 6 de diciembre de 2026"
        )
        self.assertEqual(
            site_info.date_range(*W53, prose=True), "Del 28 de diciembre de 2026 al 3 de enero de 2027"
        )


class FormatUtcTest(unittest.TestCase):
    def test_pasa_a_utc_sin_fracciones(self) -> None:
        madrid = datetime(2026, 12, 7, 7, 17, 30, 500, tzinfo=timezone(timedelta(hours=1)))
        self.assertEqual(site_info.format_utc(madrid), "2026-12-07T06:17:30Z")


class WeekTitleTest(unittest.TestCase):
    def test_titulo_del_reto(self) -> None:
        self.assertEqual(site_info.challenge_title(2026, 50, "Brújula"), "Semana 50 (2026): Brújula")


if __name__ == "__main__":
    unittest.main()
