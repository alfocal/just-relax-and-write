"""Pruebas del servidor local de previsualización (scripts/preview.py)."""

from __future__ import annotations

import io
import json
import socket
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

RETO = """---
semana: 2026/w50
tema: Brújula
categoria: Elemento obligatorio
restriccion: Debe aparecer una llave oxidada
---
"""


class PreviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "index.html").write_text("<!doctype html><title>Relax</title>", encoding="utf-8")
        week = self.repo / "retos" / "2026" / "w50"
        week.mkdir(parents=True)
        (week / "reto.md").write_text(RETO, encoding="utf-8")
        self.week = week

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def serve(self, port: int = 0):
        import preview

        server = preview.create_server(self.repo, port=port, out=io.StringIO())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def get(self, server, path: str) -> bytes:
        host, port = server.server_address[:2]
        with urllib.request.urlopen(f"http://{host}:{port}/{path}", timeout=5) as response:
            return response.read()

    def test_build_reports_problems_with_the_shared_messages(self) -> None:
        import preview

        (self.week / "tu-usuario").mkdir()
        (self.week / "tu-usuario" / "mi-microrrelato.md").write_text("Texto.\n", encoding="utf-8")
        (self.week / "ana").mkdir()
        (self.week / "ana" / "largo.md").write_text("palabra " * 260, encoding="utf-8")
        out = io.StringIO()

        preview.build_and_report(self.repo, out)

        text = out.getvalue()
        self.assertIn("error en retos/2026/w50/tu-usuario/mi-microrrelato.md", text)
        self.assertIn("Cámbiala por tu usuario de GitHub", text)
        self.assertIn("aviso en retos/2026/w50/ana/largo.md", text)
        self.assertIn("260 palabras", text)
        self.assertIn("1 error y 1 aviso", text)

    def test_clean_build_says_so(self) -> None:
        import preview

        out = io.StringIO()
        preview.build_and_report(self.repo, out)

        self.assertIn("Sin errores ni avisos", out.getvalue())

    def test_serves_the_site_and_rebuilds_data_on_each_load(self) -> None:
        server = self.serve()

        self.assertIn(b"<title>Relax</title>", self.get(server, ""))
        self.assertEqual(json.loads(self.get(server, "data.json"))["weeks"][0]["stories"], [])

        (self.week / "ana").mkdir()
        (self.week / "ana" / "el-faro.md").write_text("Texto.\n", encoding="utf-8")
        stories = json.loads(self.get(server, "data.json"))["weeks"][0]["stories"]
        self.assertEqual([s["slug"] for s in stories], ["el-faro"])

    def test_looks_for_another_port_when_the_first_is_busy(self) -> None:
        busy = socket.socket()
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        self.addCleanup(busy.close)
        taken = busy.getsockname()[1]

        server = self.serve(port=taken)

        self.assertNotEqual(server.server_address[1], taken)
        self.assertIn(b"Relax", self.get(server, "index.html"))


if __name__ == "__main__":
    unittest.main()
