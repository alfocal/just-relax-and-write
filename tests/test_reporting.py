"""Pruebas de cómo se cuentan los problemas: anotaciones, Job Summary y CLI."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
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
W50 = "retos/2026/w50"
GUIDE = "https://github.com/alfocal/just-relax-and-write/blob/main/retos/README.md"


def issue(path: str, code: str, line: int | None = None, **params):
    import build_site
    import messages

    return build_site.Issue(path, code, messages.texto(code, **params), line)


class AnnotationTest(unittest.TestCase):
    def test_error_annotation_points_to_file_and_line_with_guide_link(self) -> None:
        import messages

        text = messages.anotacion(issue(f"{W50}/ana/a.md", "frontmatter-linea-invalida", 3, linea=3), "error")

        self.assertTrue(
            text.startswith(
                f"::error file={W50}/ana/a.md,line=3,title=Línea del frontmatter no válida::"
                "La línea 3 del bloque de datos"
            ),
            msg=text,
        )
        self.assertTrue(text.endswith(f"Más información: {GUIDE}#frontmatter-opcional"), msg=text)
        self.assertNotIn("\n", text)

    def test_annotation_escapes_workflow_command_characters(self) -> None:
        import build_site
        import messages

        odd = build_site.Issue("retos/a,b:c.md", "archivo-extra", "50%\nlisto", None)

        text = messages.anotacion(odd, "warning")

        self.assertTrue(
            text.startswith("::warning file=retos/a%2Cb%3Ac.md,title=Archivo que no es Markdown::50%25%0Alisto"),
            msg=text,
        )


class JobSummaryTest(unittest.TestCase):
    def test_pull_request_with_stories_thanks_and_splits_errors_from_warnings(self) -> None:
        import messages

        errors = [
            issue(f"{W50}/tu-usuario/mi-microrrelato.md", "carpeta-tu-usuario"),
            issue("retos/2026/w49/luis/viejo.md", "cuerpo-vacio"),
        ]
        warnings = [
            issue(f"{W50}/tu-usuario/mi-microrrelato.md", "palabras-de-mas", palabras=263),
            issue("retos/2026/w49/luis/viejo.md", "palabras-de-mas", palabras=300),
        ]

        summary = messages.resumen(errors, warnings, [f"{W50}/tu-usuario/mi-microrrelato.md"])

        self.assertTrue(summary.startswith("## ¡Gracias por tu microrrelato!\n"), msg=summary)
        fix = summary.index("### Tienes que arreglar esto")
        fyi = summary.index("### Solo para que lo sepas")
        self.assertLess(fix, fyi)
        self.assertIn("`tu-usuario`", summary[fix:fyi])
        self.assertIn(f"{GUIDE}#carpeta-y-nombre-del-archivo", summary[fix:fyi])
        self.assertIn("263 palabras", summary[fyi:])
        # Lo ajeno a la PR no se detalla, pero se menciona el error que también bloquea.
        self.assertNotIn("viejo.md", summary)
        self.assertNotIn("300 palabras", summary)
        self.assertIn("1 problema en archivos que no son de esta Pull Request", summary)

    def test_clean_story_gets_thanks_without_sections(self) -> None:
        import messages

        summary = messages.resumen([], [], [f"{W50}/ana/el-faro.md"])

        self.assertTrue(summary.startswith("## ¡Gracias por tu microrrelato!\n"))
        self.assertIn("Todo está en orden", summary)
        self.assertNotIn("###", summary)

    def test_errors_only_in_other_files_say_the_pull_request_is_blocked_without_blaming_the_author(self) -> None:
        import messages

        errors = [
            issue("retos/2026/w49/luis/viejo.md", "cuerpo-vacio"),
            issue("banco/retos.json", "banco-texto-vacio", 4, donde="`temas`"),
        ]

        summary = messages.resumen(errors, [], [f"{W50}/ana/el-faro.md"])

        self.assertNotIn("Todo está en orden", summary)
        self.assertNotIn("No tienes que hacer nada: quien", summary)
        self.assertIn("bloqueada por 2 errores en archivos que no son de esta Pull Request", summary)
        self.assertIn("No es culpa tuya", summary)
        self.assertNotIn("viejo.md", summary)

    def test_warnings_only_say_it_will_be_published(self) -> None:
        import messages

        summary = messages.resumen([], [issue(f"{W50}/ana/x.md", "archivo-extra", archivo="x.jpg")], [f"{W50}/ana/x.md"])

        self.assertIn("se publicará", summary.split("###")[0])
        self.assertNotIn("### Tienes que arreglar esto", summary)
        self.assertIn("### Solo para que lo sepas", summary)

    def test_pull_request_without_stories_uses_a_neutral_heading(self) -> None:
        import messages

        summary = messages.resumen([issue("banco/retos.json", "banco-texto-vacio", 4, donde="`temas`")], [], ["banco/retos.json"])

        self.assertTrue(summary.startswith("## Validación de la Pull Request\n"), msg=summary)
        self.assertNotIn("Gracias", summary)
        self.assertIn("banco/retos.json", summary)
        self.assertIn("(línea 4)", summary)


class CommandLineTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / "docs").mkdir()
        week = self.repo / W50
        week.mkdir(parents=True)
        (week / "reto.md").write_text(RETO, encoding="utf-8")
        self.summary = self.repo / "summary.md"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def add(self, rel: str, text: str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_cli(self, *args: str, actions: bool = True) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
        if actions:
            env["GITHUB_ACTIONS"] = "true"
            env["GITHUB_STEP_SUMMARY"] = str(self.summary)
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_site.py"), "--root", str(self.repo), *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_strict_fails_with_error_annotations_and_writes_the_summary(self) -> None:
        self.add(f"{W50}/tu-usuario/mi-microrrelato.md", "Texto.\n")
        self.add(f"{W50}/ana/largo.md", "palabra " * 260)
        changed = self.repo / "cambios.txt"
        changed.write_text(f"{W50}/tu-usuario/mi-microrrelato.md\n\n", encoding="utf-8")

        proc = self.run_cli("--strict", "--changed-files", str(changed))

        self.assertEqual(proc.returncode, 1)
        self.assertIn(f"::error file={W50}/tu-usuario/mi-microrrelato.md,title=Carpeta `tu-usuario`::", proc.stdout)
        self.assertIn(f"::warning file={W50}/ana/largo.md,title=Más de 250 palabras::", proc.stdout)
        summary = self.summary.read_text(encoding="utf-8")
        self.assertTrue(summary.startswith("## ¡Gracias por tu microrrelato!"))
        self.assertNotIn("largo.md", summary)

    def test_warnings_alone_do_not_fail_strict(self) -> None:
        self.add(f"{W50}/ana/largo.md", "palabra " * 260)

        proc = self.run_cli("--strict")

        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertIn("::warning ", proc.stdout)
        # Sin --changed-files (despliegue, Reto semanal) no hay Job Summary de PR.
        self.assertFalse(self.summary.exists())

    def test_outside_actions_prints_readable_messages_without_workflow_commands(self) -> None:
        self.add(f"{W50}/tu-usuario/mi-microrrelato.md", "Texto.\n")

        proc = self.run_cli("--strict", actions=False)

        self.assertEqual(proc.returncode, 1)
        self.assertNotIn("::error", proc.stdout + proc.stderr)
        self.assertIn(f"error en {W50}/tu-usuario/mi-microrrelato.md", proc.stderr)
        self.assertIn(f"Más información: {GUIDE}#carpeta-y-nombre-del-archivo", proc.stderr)
        self.assertFalse(self.summary.exists())

    def test_changed_files_can_come_from_stdin(self) -> None:
        self.add(f"{W50}/ana/el-faro.md", "Texto.\n")

        env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
        env.update(GITHUB_ACTIONS="true", GITHUB_STEP_SUMMARY=str(self.summary))
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_site.py"), "--root", str(self.repo), "--strict", "--changed-files", "-"],
            input=f"{W50}/ana/el-faro.md\n",
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertIn("Todo está en orden", self.summary.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
