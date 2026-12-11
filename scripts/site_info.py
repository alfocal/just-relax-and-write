"""Datos y textos que comparten la web, el feed, las páginas para compartir y el sorteo.

Una sola fuente para las URL públicas, la hora de Madrid, el formato UTC de las
fechas, el rango de fechas en español y el nombre de cada semana.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

SITE_TITLE = "Just Relax and Write"
SITE_URL = "https://alfocal.github.io/just-relax-and-write/"
REPO_URL = "https://github.com/alfocal/just-relax-and-write"
MADRID = ZoneInfo("Europe/Madrid")
# Los mismos nombres que MONTHS de docs/app.js, que pinta el rango en la portada.
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def format_utc(dt: datetime) -> str:
    """Fecha y hora en UTC con la forma `AAAA-MM-DDTHH:MM:SSZ`."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def date_range(start: date, end: date, *, prose: bool = False) -> str:
    """Rango de fechas en español, con mes y año solo donde cambian.

    Por defecto, como la portada del Cuadernillo: «7–13 de diciembre de 2026».
    Con `prose`, para leerlo en una frase: «Del 7 al 13 de diciembre de 2026».
    """
    same_year = start.year == end.year
    same_month = same_year and start.month == end.month

    def day(d: date, month: bool, year: bool) -> str:
        text = str(d.day)
        if month:
            text += f" de {MONTHS[d.month - 1]}"
        if year:
            text += f" de {d.year}"
        return text

    first = day(start, not same_month, not same_year)
    last = day(end, True, True)
    if prose:
        return f"Del {first} al {last}"
    return f"{first}{'–' if same_month else ' – '}{last}"


def week_label(year: int, week: int) -> str:
    """«Semana 50 (2026)»: la semana ISO de un Reto."""
    return f"Semana {week} ({year})"


def challenge_title(year: int, week: int, theme: str) -> str:
    """«Semana 50 (2026): Brújula», para `og:title`, el feed y la ficha `reto.md`."""
    return f"{week_label(year, week)}: {theme}"
