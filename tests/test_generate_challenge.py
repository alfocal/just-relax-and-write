"""Pruebas unitarias de scripts/generate_challenge.py (sorteo semanal del Reto)."""

from __future__ import annotations

import io
import json
import os
import random
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import generate_challenge as gc  # noqa: E402
from frontmatter import parse_frontmatter  # noqa: E402

CATEGORIAS = (
    "Tono o género",
    "Elemento obligatorio",
    "Inicio o cierre",
    "Voz / punto de vista",
    "Regla formal ligera",
)


def banco(temas: list[str], restricciones: dict[str, list[str]] | None = None) -> dict:
    """Banco de fixture: las 5 categorías con dos Restricciones cada una salvo que se indique."""
    por_defecto = {cat: [f"{cat} A", f"{cat} B"] for cat in CATEGORIAS}
    por_defecto.update(restricciones or {})
    return {"temas": temas, "restricciones": por_defecto}


def reto(tema: str, categoria: str = "Tono o género", restriccion: str = "Tono o género A") -> dict:
    return {"tema": tema, "categoria": categoria, "restriccion": restriccion}


class SorteoTemaTest(unittest.TestCase):
    def test_no_repite_un_tema_ya_sorteado_mientras_queden_otros(self) -> None:
        bank = banco(["Brújula", "Ventana", "Faro"])
        historial = [reto("Brújula"), reto("Ventana")]
        for semilla in range(30):
            sorteo = gc.draw(bank, historial, random.Random(semilla))
            self.assertEqual(sorteo["tema"], "Faro")

    def test_reinicia_la_vuelta_al_agotar_todos_los_temas(self) -> None:
        bank = banco(["Brújula", "Ventana"])
        # Primera vuelta completa y la segunda ya ha sacado «Ventana».
        historial = [reto("Brújula"), reto("Ventana"), reto("Ventana")]
        temas = {gc.draw(bank, historial, random.Random(s))["tema"] for s in range(30)}
        self.assertEqual(temas, {"Brújula"})

    def test_tras_agotar_el_banco_vuelven_a_salir_todos(self) -> None:
        bank = banco(["Brújula", "Ventana"])
        historial = [reto("Brújula"), reto("Ventana")]
        temas = {gc.draw(bank, historial, random.Random(s))["tema"] for s in range(30)}
        self.assertEqual(temas, {"Brújula", "Ventana"})

    def test_compara_temas_sin_tildes_ni_mayusculas_e_ignora_los_ajenos_al_banco(self) -> None:
        bank = banco(["Brújula", "Ventana"])
        historial = [reto("BRUJULA"), reto("Especial de Navidad")]
        for semilla in range(30):
            self.assertEqual(gc.draw(bank, historial, random.Random(semilla))["tema"], "Ventana")


class SorteoRestriccionTest(unittest.TestCase):
    def test_no_repite_la_categoria_de_la_semana_anterior(self) -> None:
        bank = banco(["Brújula", "Ventana", "Faro"])
        historial = [reto("Brújula", "Inicio o cierre", "Inicio o cierre A")]
        categorias = {gc.draw(bank, historial, random.Random(s))["categoria"] for s in range(200)}
        self.assertEqual(categorias, set(CATEGORIAS) - {"Inicio o cierre"})

    def test_la_restriccion_pertenece_a_la_categoria_sorteada(self) -> None:
        bank = banco(["Brújula"])
        for semilla in range(50):
            sorteo = gc.draw(bank, [], random.Random(semilla))
            self.assertIn(sorteo["restriccion"], bank["restricciones"][sorteo["categoria"]])

    def test_no_repite_restriccion_hasta_agotar_su_categoria(self) -> None:
        unica = {cat: [] for cat in CATEGORIAS if cat != "Regla formal ligera"}
        bank = banco(["Brújula"], {**unica, "Regla formal ligera": ["Uno", "Dos", "Tres"]})
        historial = [
            reto("Brújula", "Regla formal ligera", "Uno"),
            reto("Brújula", "Especial", "Algo especial"),
            reto("Brújula", "Regla formal ligera", "Tres"),
            reto("Brújula", "Especial", "Otra cosa"),
        ]
        for semilla in range(30):
            self.assertEqual(gc.draw(bank, historial, random.Random(semilla))["restriccion"], "Dos")

    def test_reinicia_la_categoria_al_agotar_sus_restricciones(self) -> None:
        unica = {cat: [] for cat in CATEGORIAS if cat != "Regla formal ligera"}
        bank = banco(["Brújula"], {**unica, "Regla formal ligera": ["Uno", "Dos"]})
        historial = [
            reto("Brújula", "Regla formal ligera", "Uno"),
            reto("Brújula", "Especial", "Algo"),
            reto("Brújula", "Regla formal ligera", "Dos"),
            reto("Brújula", "Especial", "Algo más"),
        ]
        restricciones = {gc.draw(bank, historial, random.Random(s))["restriccion"] for s in range(30)}
        self.assertEqual(restricciones, {"Uno", "Dos"})

    def test_si_solo_queda_la_categoria_anterior_la_repite(self) -> None:
        unica = {cat: [] for cat in CATEGORIAS if cat != "Tono o género"}
        bank = banco(["Brújula"], {**unica, "Tono o género": ["Seco", "Épico"]})
        historial = [reto("Brújula", "Tono o género", "Seco")]
        self.assertEqual(
            gc.draw(bank, historial, random.Random(1)),
            {"tema": "Brújula", "categoria": "Tono o género", "restriccion": "Épico"},
        )


class ReservaBajaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.restricciones = {cat: ["Uno", "Dos", "Tres"] for cat in CATEGORIAS}

    def test_sin_avisos_con_12_temas_y_3_restricciones_por_categoria(self) -> None:
        bank = banco([f"Tema {n}" for n in range(12)], self.restricciones)
        self.assertEqual(gc.low_reserve(bank, []), [])

    def test_avisa_si_quedan_menos_de_12_temas_por_sortear(self) -> None:
        bank = banco([f"Tema {n}" for n in range(13)], self.restricciones)
        historial = [reto("Tema 0", "Especial", "x"), reto("Tema 1", "Especial", "y")]
        self.assertEqual(gc.low_reserve(bank, historial), ["Quedan 11 Temas por sortear (mínimo 12)."])

    def test_avisa_por_cada_categoria_con_menos_de_3_restricciones(self) -> None:
        restricciones = {**self.restricciones, "Inicio o cierre": ["Uno", "Dos", "Tres", "Cuatro"]}
        restricciones["Regla formal ligera"] = []
        bank = banco([f"Tema {n}" for n in range(12)], restricciones)
        historial = [
            reto("Fuera", "Inicio o cierre", "Uno"),
            reto("Fuera", "Inicio o cierre", "Dos"),
        ]
        self.assertEqual(
            gc.low_reserve(bank, historial),
            [
                "Quedan 2 Restricciones por sortear en «Inicio o cierre» (mínimo 3).",
                "Quedan 0 Restricciones por sortear en «Regla formal ligera» (mínimo 3).",
            ],
        )


# Lunes 7 de diciembre de 2026 a las 07:17 en Madrid (06:17 UTC): semana ISO 2026/w50.
LUNES = datetime(2026, 12, 7, 6, 17, tzinfo=timezone.utc)


class RepoTemporal(unittest.TestCase):
    """Repositorio de fixture en un directorio temporal con su propio Banco de retos."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "retos").mkdir()
        self.escribir_banco(banco(["Brújula", "Ventana", "Faro"]))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def escribir_banco(self, bank: dict) -> None:
        (self.repo / "banco").mkdir(exist_ok=True)
        (self.repo / "banco" / "retos.json").write_text(
            json.dumps(bank, ensure_ascii=False), encoding="utf-8"
        )

    def escribir_reto(self, semana: str, tema: str, categoria: str, restriccion: str) -> Path:
        path = self.repo / "retos" / semana / "reto.md"
        path.parent.mkdir(parents=True)
        path.write_text(
            f"---\ntema: {tema}\ncategoria: {categoria}\nrestriccion: {restriccion}\n---\n",
            encoding="utf-8",
        )
        return path

    def generar(self, **kwargs: object) -> gc.Generation:
        kwargs.setdefault("now", LUNES)
        kwargs.setdefault("rng", random.Random(7))
        return gc.generate(self.repo, **kwargs)

    def ficha(self, semana: str = "2026/w50") -> dict[str, str]:
        text = (self.repo / "retos" / semana / "reto.md").read_text(encoding="utf-8")
        return parse_frontmatter(text)[0]


class GenerarRetoTest(RepoTemporal):
    def test_crea_la_ficha_de_la_semana_actual_en_madrid_y_la_web_la_acepta(self) -> None:
        resultado = self.generar()

        self.assertTrue(resultado.created)
        self.assertEqual(resultado.week_id, "2026/w50")
        meta = self.ficha()
        self.assertEqual(meta["semana"], "2026/w50")
        self.assertEqual(meta["inicio"], "2026-12-07")
        self.assertEqual(meta["fin"], "2026-12-13")
        self.assertIn(meta["tema"], ["Brújula", "Ventana", "Faro"])
        self.assertIn(meta["restriccion"], banco([])["restricciones"][meta["categoria"]])

        import build_site

        result = build_site.build_site(self.repo, strict=True, now=LUNES)
        self.assertEqual(result.errors, [])
        self.assertEqual(
            result.weeks[0]["challenge"],
            {"theme": meta["tema"], "category": meta["categoria"], "restriction": meta["restriccion"]},
        )

    def test_el_domingo_por_la_noche_en_madrid_sigue_siendo_la_semana_anterior(self) -> None:
        domingo_noche = datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc)  # 23:30 en Madrid
        self.assertEqual(self.generar(now=domingo_noche).week_id, "2026/w49")

    def test_deduce_el_historial_de_los_retos_ya_publicados(self) -> None:
        self.escribir_reto("2026/w48", "Brújula", "Tono o género", "Tono o género A")
        self.escribir_reto("2026/w49", "Ventana", "Inicio o cierre", "Inicio o cierre A")
        for semilla in range(20):
            resultado = self.generar(rng=random.Random(semilla), dry_run=True)
            self.assertEqual(resultado.challenge["tema"], "Faro")
            self.assertNotEqual(resultado.challenge["categoria"], "Inicio o cierre")

    def test_si_la_semana_ya_tiene_reto_no_lo_toca(self) -> None:
        path = self.escribir_reto("2026/w50", "Ventana", "Especial", "Escribe en verso")
        antes = path.read_text(encoding="utf-8")

        resultado = self.generar()

        self.assertFalse(resultado.created)
        self.assertEqual(path.read_text(encoding="utf-8"), antes)
        self.assertEqual(
            resultado.challenge,
            {"tema": "Ventana", "categoria": "Especial", "restriccion": "Escribe en verso"},
        )

    def test_forzar_vuelve_a_sortear_la_semana_sin_contarla_en_el_historial(self) -> None:
        self.escribir_reto("2026/w48", "Brújula", "Tono o género", "Tono o género A")
        self.escribir_reto("2026/w49", "Ventana", "Inicio o cierre", "Inicio o cierre A")
        self.escribir_reto("2026/w50", "Faro", "Especial", "Escribe en verso")
        for semilla in range(10):
            resultado = self.generar(forzar=True, rng=random.Random(semilla))
            self.assertTrue(resultado.created)
            self.assertEqual(self.ficha()["tema"], "Faro")
            self.assertIn(self.ficha()["categoria"], CATEGORIAS)

    def test_dry_run_no_escribe_nada(self) -> None:
        resultado = self.generar(dry_run=True)
        self.assertFalse(resultado.created)
        self.assertIn("tema:", resultado.content)
        self.assertEqual(list((self.repo / "retos").iterdir()), [])


class CuerpoDeLaFichaTest(RepoTemporal):
    def cuerpo(self) -> str:
        self.generar(tema="Brújula", categoria="Inicio o cierre", restriccion="Termina con una pregunta")
        text = (self.repo / "retos" / "2026" / "w50" / "reto.md").read_text(encoding="utf-8")
        return parse_frontmatter(text)[1]

    def test_presenta_el_reto_legible_en_github(self) -> None:
        cuerpo = self.cuerpo()
        self.assertIn("# Semana 50 (2026): Brújula", cuerpo)
        self.assertIn("Del 7 al 13 de diciembre de 2026", cuerpo)
        self.assertIn("**Restricción** (Inicio o cierre): Termina con una pregunta", cuerpo)
        self.assertIn("https://alfocal.github.io/just-relax-and-write/r/2026/w50/", cuerpo)
        self.assertIn("(../../README.md)", cuerpo)

    def test_enlaza_al_editor_de_github_con_la_plantilla_de_la_web(self) -> None:
        enlace = re.search(r"\((https://github\.com/[^)\s]+/new/main/[^)\s]+)\)", self.cuerpo()).group(1)
        partes = urlsplit(enlace)
        self.assertEqual(partes.path, "/alfocal/just-relax-and-write/new/main/retos/2026/w50")
        consulta = parse_qs(partes.query)
        self.assertEqual(consulta["filename"], ["tu-usuario/mi-microrrelato.md"])

        app_js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        plantilla_web = json.loads(re.search(r"PARTICIPATION_TEMPLATE =\s*(\".*\");", app_js).group(1))
        self.assertEqual(consulta["value"], [plantilla_web])

    def test_fechas_que_cruzan_de_mes_y_de_ano(self) -> None:
        self.assertIn("Del 30 de noviembre al 6 de diciembre de 2026", gc.render_challenge(2026, 49, reto("x")))
        self.assertIn(
            "Del 28 de diciembre de 2026 al 3 de enero de 2027", gc.render_challenge(2026, 53, reto("x"))
        )

    def test_avisa_de_reserva_baja_contando_el_reto_recien_sorteado(self) -> None:
        cuatro = {cat: [f"{cat} {n}" for n in range(4)] for cat in CATEGORIAS}
        self.escribir_banco(banco([f"Tema {n}" for n in range(12)], cuatro))
        resultado = self.generar(restriccion="Inicio o cierre 0")
        self.assertEqual(resultado.low_reserve, ["Quedan 11 Temas por sortear (mínimo 12)."])

    def test_sin_banco_no_hay_aviso_de_reserva(self) -> None:
        (self.repo / "banco" / "retos.json").unlink()
        resultado = self.generar(tema="Niebla", categoria="Especial", restriccion="Escribe en verso")
        self.assertEqual(resultado.low_reserve, [])


class ParametrosManualesTest(RepoTemporal):
    def test_semana_manual(self) -> None:
        resultado = self.generar(semana="2026/w53")
        self.assertEqual(resultado.week_id, "2026/w53")
        self.assertEqual(self.ficha("2026/w53")["inicio"], "2026-12-28")
        self.assertEqual(self.ficha("2026/w53")["fin"], "2027-01-03")

    def test_semana_manual_invalida(self) -> None:
        for semana in ("2027/w53", "2026-w50", "2026/w5", "2026/w00"):
            with self.subTest(semana=semana), self.assertRaises(gc.GenerationError):
                self.generar(semana=semana)

    def test_tema_manual_y_el_resto_sorteado(self) -> None:
        self.generar(tema="Niebla")
        meta = self.ficha()
        self.assertEqual(meta["tema"], "Niebla")
        self.assertIn(meta["categoria"], CATEGORIAS)

    def test_restriccion_y_categoria_manuales_aunque_no_esten_en_el_banco(self) -> None:
        self.generar(categoria="Especial", restriccion='Usa la palabra "fin" dos veces')
        meta = self.ficha()
        self.assertEqual(meta["categoria"], "Especial")
        self.assertEqual(meta["restriccion"], 'Usa la palabra "fin" dos veces')

    def test_restriccion_manual_toma_su_categoria_del_banco(self) -> None:
        self.generar(restriccion="voz / PUNTO de vista b")
        meta = self.ficha()
        self.assertEqual(meta["categoria"], "Voz / punto de vista")
        self.assertEqual(meta["restriccion"], "Voz / punto de vista B")

    def test_restriccion_manual_fuera_del_banco_pide_categoria(self) -> None:
        with self.assertRaisesRegex(gc.GenerationError, "categoria"):
            self.generar(restriccion="Escribe en verso")

    def test_categoria_manual_sortea_dentro_de_ella(self) -> None:
        for semilla in range(10):
            resultado = self.generar(categoria="Inicio o cierre", dry_run=True, rng=random.Random(semilla))
            self.assertIn(resultado.challenge["restriccion"], ["Inicio o cierre A", "Inicio o cierre B"])

    def test_categoria_manual_sin_restricciones_en_el_banco(self) -> None:
        with self.assertRaisesRegex(gc.GenerationError, "Especial"):
            self.generar(categoria="Especial")

    def test_sin_banco_hace_falta_dar_tema_categoria_y_restriccion(self) -> None:
        (self.repo / "banco" / "retos.json").unlink()
        with self.assertRaisesRegex(gc.GenerationError, "banco/retos.json"):
            self.generar(tema="Niebla")
        self.generar(tema="Niebla", categoria="Especial", restriccion="Escribe en verso")
        self.assertEqual(self.ficha()["tema"], "Niebla")

    def test_banco_con_errores_no_sortea(self) -> None:
        (self.repo / "banco" / "retos.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(gc.GenerationError, "build_site.py --strict"):
            self.generar()


def leer_salidas(path: Path) -> dict[str, str]:
    """Interpreta el formato de `GITHUB_OUTPUT` (`clave=valor` y `clave<<DELIM … DELIM`)."""
    salidas: dict[str, str] = {}
    lineas = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if "<<" in linea and ("=" not in linea or linea.index("<<") < linea.index("=")):
            clave, delim = linea.split("<<", 1)
            fin = lineas.index(delim, i + 1)
            salidas[clave] = "\n".join(lineas[i + 1 : fin])
            i = fin + 1
        else:
            clave, valor = linea.split("=", 1)
            salidas[clave] = valor
            i += 1
    return salidas


class LineaDeComandosTest(RepoTemporal):
    def setUp(self) -> None:
        super().setUp()
        self.salidas = self.repo / "salidas.txt"
        self.salidas.touch()
        self.entorno = mock.patch.dict(
            os.environ, {"GITHUB_OUTPUT": str(self.salidas), "GITHUB_ACTIONS": "true"}
        )
        self.entorno.start()
        self.addCleanup(self.entorno.stop)

    def main(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = gc.main(["--root", str(self.repo), *args])
        return code, out.getvalue(), err.getvalue()

    def test_crea_el_reto_y_deja_las_salidas_para_el_workflow(self) -> None:
        code, out, _ = self.main(
            "--semana", "2026/w50", "--tema", "Brújula",
            "--categoria", "Inicio o cierre", "--restriccion", "Termina con una pregunta",
        )
        self.assertEqual(code, 0)
        self.assertIn("retos/2026/w50/reto.md", out)
        salidas = leer_salidas(self.salidas)
        self.assertEqual(salidas["creado"], "true")
        self.assertEqual(salidas["semana"], "2026/w50")
        self.assertEqual(salidas["etiqueta"], "2026-w50")
        self.assertEqual(salidas["ruta"], "retos/2026/w50/reto.md")
        self.assertEqual(salidas["titulo_release"], "Semana 50 (2026) — Brújula")
        notas = salidas["notas_release"]
        self.assertIn("Termina con una pregunta", notas)
        self.assertIn("https://alfocal.github.io/just-relax-and-write/r/2026/w50/", notas)
        self.assertIn("https://github.com/alfocal/just-relax-and-write/blob/main/retos/README.md", notas)
        self.assertEqual(salidas["reserva_baja"], "true")  # Banco de fixture: 3 Temas, ya ha salido uno
        self.assertIn("Quedan 2 Temas por sortear (mínimo 12).", salidas["reserva_detalle"])

    def test_los_parametros_vacios_cuentan_como_ausentes(self) -> None:
        code, _, _ = self.main("--semana", "2026/w50", "--tema", "", "--categoria", "", "--restriccion", "")
        self.assertEqual(code, 0)
        self.assertIn(self.ficha()["tema"], ["Brújula", "Ventana", "Faro"])
        self.assertEqual(self.main("--dry-run", "--semana", "")[0], 0)  # semana actual

    def test_semana_existente_sale_bien_sin_crear_nada(self) -> None:
        self.escribir_reto("2026/w50", "Ventana", "Especial", "Escribe en verso")
        code, out, _ = self.main("--semana", "2026/w50")
        self.assertEqual(code, 0)
        self.assertIn("ya tiene", out)
        salidas = leer_salidas(self.salidas)
        self.assertEqual(salidas["creado"], "false")
        self.assertEqual(salidas["titulo_release"], "Semana 50 (2026) — Ventana")

    def test_forzar_reescribe_la_semana(self) -> None:
        self.escribir_reto("2026/w50", "Ventana", "Especial", "Escribe en verso")
        code, _, _ = self.main("--semana", "2026/w50", "--forzar", "--tema", "Niebla")
        self.assertEqual(code, 0)
        self.assertEqual(self.ficha()["tema"], "Niebla")
        self.assertEqual(leer_salidas(self.salidas)["creado"], "true")

    def test_dry_run_muestra_la_ficha_sin_escribir_nada(self) -> None:
        code, out, _ = self.main("--dry-run", "--semana", "2026/w50", "--tema", "Niebla")
        self.assertEqual(code, 0)
        self.assertIn('tema: "Niebla"', out)
        self.assertEqual(list((self.repo / "retos").iterdir()), [])
        self.assertEqual(self.salidas.read_text(encoding="utf-8"), "")

    def test_error_con_anotacion_y_codigo_1(self) -> None:
        code, _, err = self.main("--semana", "2026-50")
        self.assertEqual(code, 1)
        self.assertIn("::error::", err)
        self.assertIn("2026-50", err)


if __name__ == "__main__":
    unittest.main()
