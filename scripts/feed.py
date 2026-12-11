"""Aviso semanal por Atom 1.0 (RFC 4287): una entrada por Reto, nunca por Microrrelato."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from share_pages import SITE_TITLE, SITE_URL, public_url, week_description, week_title

SITE_SUBTITLE = "Microrrelatos semanales entre amigos"
TAG_PREFIX = "tag:alfocal.github.io,2026:just-relax-and-write:"
FEED_ID = TAG_PREFIX + "feed"
FEED_LIMIT = 52
ATOM_NS = "http://www.w3.org/2005/Atom"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
MADRID = ZoneInfo("Europe/Madrid")
PUBLISH_TIME = time(7, 17)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def challenge_published(week: dict, arrival: datetime | None) -> datetime:
    """Llegada en Git de `reto.md` o, si no consta, el `inicio` a las 07:17 en Madrid."""
    if arrival is not None:
        return arrival
    return datetime.combine(date.fromisoformat(week["startDate"]), PUBLISH_TIME, MADRID)


def render_feed(
    weeks: list[dict],
    *,
    now: datetime,
    arrival: Callable[[dict], datetime | None],
) -> str:
    """Feed Atom con los últimos `FEED_LIMIT` Retos de `weeks` (de más nuevo a más antiguo).

    `arrival(week)` devuelve la fecha del commit que añadió su `reto.md`, o `None`.
    """
    latest = weeks[:FEED_LIMIT]
    published = [challenge_published(week, arrival(week)) for week in latest]

    ET.register_namespace("", ATOM_NS)
    feed = ET.Element(f"{{{ATOM_NS}}}feed", {XML_LANG: "es"})

    def add(parent: ET.Element, tag: str, text: str | None = None, **attrib: str) -> ET.Element:
        el = ET.SubElement(parent, f"{{{ATOM_NS}}}{tag}", attrib)
        if text is not None:
            el.text = text
        return el

    add(feed, "id", FEED_ID)
    add(feed, "title", SITE_TITLE)
    add(feed, "subtitle", SITE_SUBTITLE)
    add(feed, "link", href=SITE_URL, rel="alternate", type="text/html")
    add(feed, "link", href=f"{SITE_URL}feed.xml", rel="self", type="application/atom+xml")
    add(feed, "updated", format_utc(max(published, default=now)))
    author = add(feed, "author")
    add(author, "name", SITE_TITLE)
    add(feed, "rights", "CC BY-NC-ND 4.0")

    for week, when in zip(latest, published):
        entry = add(feed, "entry")
        add(entry, "id", TAG_PREFIX + week["id"])
        add(entry, "title", week_title(week))
        add(entry, "link", href=public_url(week["sharePath"]), rel="alternate", type="text/html")
        add(entry, "published", format_utc(when))
        add(entry, "updated", format_utc(when))
        add(entry, "summary", week_description(week))

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"
