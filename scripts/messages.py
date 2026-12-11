"""Catálogo único de mensajes de validación, en tuteo.

Cada código de problema tiene un título corto, qué pasa, cómo arreglarlo y la
sección de la guía que lo explica. Lo comparten `build_site.py` (CLI y CI) y
`preview.py` (previsualización local), para que el **Autor** lea lo mismo en
los dos sitios.
"""

from __future__ import annotations

from dataclasses import dataclass

from site_info import REPO_URL

REPO_BLOB = REPO_URL + "/blob/main/"
GUIA_RETOS = REPO_BLOB + "retos/README.md"
GUIA_BANCO = REPO_BLOB + "banco/README.md"

CARPETA = GUIA_RETOS + "#carpeta-y-nombre-del-archivo"
FORMATO = GUIA_RETOS + "#formato-del-microrrelato"
FRONTMATTER = GUIA_RETOS + "#frontmatter-opcional"
REGLAS = GUIA_RETOS + "#reglas"
VALIDACION = GUIA_RETOS + "#qué-revisa-la-validación"
BANCO_ESTRUCTURA = GUIA_BANCO + "#estructura-de-bancoretosjson"
BANCO_CATEGORIAS = GUIA_BANCO + "#las-5-categorías-canónicas-de-restricción"


@dataclass
class Issue:
    """Problema de validación localizado en un archivo del repositorio."""

    path: str
    code: str
    message: str
    line: int | None = None


@dataclass(frozen=True)
class Entrada:
    titulo: str
    que_pasa: str
    como_arreglarlo: str
    seccion: str


CATALOGO: dict[str, Entrada] = {
    # Errores que bloquean en los Microrrelatos
    "utf8-invalido": Entrada(
        "Archivo sin UTF-8 válido",
        "Tu archivo no está guardado en UTF-8, así que algunas letras (tildes, eñes…) no se pueden leer.",
        "Vuelve a guardarlo con la codificación UTF-8 desde tu editor, o copia el texto en un archivo nuevo desde el navegador de GitHub.",
        FORMATO,
    ),
    "frontmatter-sin-cierre": Entrada(
        "Frontmatter sin cerrar",
        "El bloque de datos del principio empieza con `---`, pero no tiene el `---` de cierre.",
        "Añade una línea con `---` justo después de tus claves (`titulo`, `aviso`, `nota`) y antes del texto, o borra la primera si no usas el bloque.",
        FRONTMATTER,
    ),
    "frontmatter-linea-invalida": Entrada(
        "Línea del frontmatter no válida",
        "La línea {linea} del bloque de datos del principio no tiene la forma `clave: valor`.",
        "Escríbela como `titulo: Mi título`; si es una nota de varias líneas, usa `nota: |` y deja dos espacios delante de cada línea.",
        FRONTMATTER,
    ),
    "cuerpo-vacio": Entrada(
        "Microrrelato sin texto",
        "Tu microrrelato no tiene texto en el cuerpo, debajo del bloque de datos y del título.",
        "Escribe el texto del microrrelato debajo del frontmatter.",
        FORMATO,
    ),
    "slug-vacio": Entrada(
        "Nombre de archivo sin enlace",
        "El nombre `{archivo}` no tiene ninguna letra ni número, así que no se le puede dar un enlace.",
        "Renómbralo con alguna palabra, por ejemplo `el-faro.md`.",
        CARPETA,
    ),
    "slug-duplicado": Entrada(
        "Enlace repetido",
        "`{archivo}` genera el mismo enlace (`{slug}`) que {otros}, de tu misma carpeta y semana.",
        "Cambia el nombre de uno de ellos para que se distingan.",
        CARPETA,
    ),
    "carpeta-tu-usuario": Entrada(
        "Carpeta `tu-usuario`",
        "Tu archivo está en una carpeta que se llama literalmente `tu-usuario`.",
        "Cámbiala por tu usuario de GitHub: en la PR abre **Files changed**, pulsa `⋯` → **Edit file** y sustituye `tu-usuario` en la ruta de arriba.",
        CARPETA,
    ),
    "autor-subcarpeta": Entrada(
        "Subcarpeta dentro de tu carpeta",
        "`{archivo}` está dentro de una subcarpeta de tu carpeta de Autor.",
        "Mueve tus archivos `.md` directamente a `retos/<año>/w<semana>/<tu-usuario>/`.",
        CARPETA,
    ),
    "autor-sin-md": Entrada(
        "Carpeta sin microrrelatos",
        "La carpeta `{autor}` no contiene ningún archivo Markdown (`.md`), así que no hay nada que publicar.",
        "Guarda tu microrrelato como texto en un archivo terminado en `.md` (por ejemplo, `el-faro.md`).",
        CARPETA,
    ),
    "relato-sin-carpeta": Entrada(
        "Microrrelato fuera de tu carpeta",
        "`{archivo}` está suelto en la carpeta de la semana, fuera de una carpeta de Autor.",
        "Muévelo a `retos/{semana}/<tu-usuario>/{archivo}`.",
        CARPETA,
    ),
    "semana-mal-ubicada": Entrada(
        "Fuera de una semana",
        "`{ruta}` no está dentro de una semana con la forma `retos/<año>/w<semana>/` (por ejemplo, `retos/2026/w50/`).",
        "Colócalo en la carpeta de la semana del Reto en el que participas.",
        CARPETA,
    ),
    "semana-sin-reto": Entrada(
        "Semana sin Reto",
        "La semana `{semana}` no tiene un Reto publicado (falta `reto.md` o no es válido).",
        "Comprueba en la web el Reto en el que participas y usa la carpeta de su semana.",
        CARPETA,
    ),
    # Errores que bloquean en la ficha del Reto (cosa de quien mantiene el proyecto)
    "reto-incompleto": Entrada(
        "Ficha del Reto incompleta",
        "A la ficha del Reto le faltan claves: {faltan}.",
        "Añádelas al frontmatter de `reto.md`.",
        VALIDACION,
    ),
    "reto-fechas": Entrada(
        "Fechas del Reto no válidas",
        "La semana o las fechas `inicio`/`fin` de `reto.md` no son válidas.",
        "Usa fechas con la forma `AAAA-MM-DD` y una semana ISO que exista.",
        VALIDACION,
    ),
    # Avisos que no bloquean
    "palabras-de-mas": Entrada(
        "Más de 250 palabras",
        "Tu microrrelato tiene {palabras} palabras; el objetivo son 250.",
        "No pasa nada, se publicará igual. Si te apetece, puedes ajustarlo.",
        REGLAS,
    ),
    "clave-desconocida": Entrada(
        "Clave desconocida",
        "El frontmatter usa la clave `{clave}`, que la web no conoce y no mostrará.",
        "Las claves que se usan son `titulo`, `aviso` y `nota`: revisa si es una errata o bórrala.",
        FRONTMATTER,
    ),
    "archivo-extra": Entrada(
        "Archivo que no es Markdown",
        "`{archivo}` no es un archivo Markdown (`.md`) y no se publicará.",
        "Si no lo necesitas, puedes quitarlo; tus microrrelatos `.md` se publican igual.",
        CARPETA,
    ),
    # Errores que bloquean en el Banco de retos
    "banco-ilegible": Entrada(
        "Banco de retos ilegible",
        "`banco/retos.json` no es un JSON válido en UTF-8: {detalle}.",
        "Revisa comas, comillas y llaves cerca de esa posición.",
        BANCO_ESTRUCTURA,
    ),
    "banco-estructura": Entrada(
        "Banco de retos mal formado",
        "{detalle}",
        "Sigue la estructura documentada: una lista `temas` y un objeto `restricciones` con una lista de textos por cada una de las 5 categorías.",
        BANCO_ESTRUCTURA,
    ),
    "banco-categoria-desconocida": Entrada(
        "Categoría desconocida",
        "«{categoria}» no es una de las 5 categorías canónicas de Restricción.",
        "Usa exactamente una de estas: Tono o género, Elemento obligatorio, Inicio o cierre, Voz / punto de vista, Regla formal ligera.",
        BANCO_CATEGORIAS,
    ),
    "banco-categoria-ausente": Entrada(
        "Falta una categoría",
        "Falta la categoría «{categoria}» en `restricciones`.",
        "Añádela con su lista de Restricciones (puede empezar vacía: `[]`).",
        BANCO_CATEGORIAS,
    ),
    "banco-texto-vacio": Entrada(
        "Texto vacío en el Banco de retos",
        "Hay un texto vacío en {donde}.",
        "Bórralo o escribe la propuesta.",
        BANCO_ESTRUCTURA,
    ),
    "banco-duplicado": Entrada(
        "Texto repetido en el Banco de retos",
        "«{texto}» en {donde} repite «{original}».",
        "Deja solo uno: se comparan sin distinguir mayúsculas, tildes ni espacios de más.",
        BANCO_ESTRUCTURA,
    ),
}


def texto(code: str, **params: object) -> str:
    """Qué pasa y cómo arreglarlo, con los datos del caso concreto."""
    entrada = CATALOGO[code]
    return f"{entrada.que_pasa} {entrada.como_arreglarlo}".format(**params)


def titulo(code: str) -> str:
    return CATALOGO[code].titulo


def enlace(code: str) -> str:
    """Sección de la guía de participación (o del Banco de retos) que lo explica."""
    return CATALOGO[code].seccion


# Formatos de salida de un `Issue`.

def _escape_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_property(text: str) -> str:
    return _escape_data(text).replace(":", "%3A").replace(",", "%2C")


def anotacion(issue, nivel: str) -> str:
    """Comando de workflow de GitHub Actions (`::error` / `::warning`) en una línea."""
    props = [f"file={_escape_property(issue.path)}"]
    if issue.line:
        props.append(f"line={issue.line}")
    props.append(f"title={_escape_property(titulo(issue.code))}")
    data = f"{issue.message} Más información: {enlace(issue.code)}"
    return f"::{nivel} {','.join(props)}::{_escape_data(data)}"


def linea(issue, nivel: str) -> str:
    """Versión legible en la terminal, la misma en la CLI y en preview.py."""
    etiqueta = "error" if nivel == "error" else "aviso"
    donde = issue.path + (f", línea {issue.line}" if issue.line else "")
    return f"{etiqueta} en {donde}:\n  {issue.message}\n  Más información: {enlace(issue.code)}"


def _es_de_la_pr(issue, archivos: list[str]) -> bool:
    return issue.path in archivos


def _es_microrrelato(path: str) -> bool:
    return (
        path.startswith("retos/")
        and path.lower().endswith(".md")
        and path != "retos/README.md"
        and not path.endswith("/reto.md")
    )


def _punto(issue) -> str:
    donde = f"`{issue.path}`" + (f" (línea {issue.line})" if issue.line else "")
    return (
        f"- **{titulo(issue.code)}** · {donde}  \n"
        f"  {issue.message} [Más información]({enlace(issue.code)})"
    )


def resumen(errores: list, avisos: list, archivos: list[str]) -> str:
    """Job Summary en Markdown centrado en los archivos de la Pull Request.

    Detalla solo los problemas de `archivos` y menciona cuántos errores hay fuera, porque también bloquean.
    """
    propios_e = [i for i in errores if _es_de_la_pr(i, archivos)]
    propios_a = [i for i in avisos if _es_de_la_pr(i, archivos)]
    ajenos = len(errores) - len(propios_e)

    con_relatos = any(_es_microrrelato(f) for f in archivos)
    partes = ["## ¡Gracias por tu microrrelato!" if con_relatos else "## Validación de la Pull Request", ""]
    if propios_e:
        partes.append("Antes de publicarlo hay que arreglar algo. Cada punto te dice qué pasa y cómo solucionarlo.")
    elif ajenos:
        errores_ajenos = "1 error" if ajenos == 1 else f"{ajenos} errores"
        partes.append(
            f"Tu parte está en orden, pero la Pull Request queda bloqueada por {errores_ajenos} "
            "en archivos que no son de esta Pull Request. No es culpa tuya ni tienes que tocar nada: "
            "quien mantiene el proyecto lo arreglará y entonces se podrá aceptar."
        )
    elif propios_a:
        partes.append("Todo listo: se publicará en cuanto se acepte la Pull Request. Te dejamos alguna nota por si te sirve.")
    else:
        partes.append("Todo está en orden. Quien mantiene el proyecto lo revisará pronto.")
    if propios_e:
        partes += ["", "### Tienes que arreglar esto", "", *map(_punto, propios_e)]
    if propios_a:
        partes += ["", "### Solo para que lo sepas", "", *map(_punto, propios_a)]
    if propios_e and ajenos:
        problemas = "1 problema" if ajenos == 1 else f"{ajenos} problemas"
        partes += [
            "",
            f"> Además hay {problemas} en archivos que no son de esta Pull Request. "
            "Esos no son cosa tuya: quien mantiene el proyecto se encargará.",
        ]
    return "\n".join(partes) + "\n"


def recuento(errores: int, avisos: int) -> str:
    """Resumen de una línea para la terminal."""
    if not errores and not avisos:
        return "Sin errores ni avisos: todo listo."
    partes = []
    if errores:
        partes.append("1 error" if errores == 1 else f"{errores} errores")
    if avisos:
        partes.append("1 aviso" if avisos == 1 else f"{avisos} avisos")
    texto = " y ".join(partes)
    if errores:
        return f"{texto}. Arregla los errores antes de abrir la Pull Request."
    return f"{texto}. Los avisos no bloquean: tu microrrelato se publicará igual."
