"""Pruebas unitarias de scripts/markdown_lite.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from markdown_lite import plain_text, render_body, render_note, word_count  # noqa: E402


class RenderBodyTest(unittest.TestCase):
    def test_blank_lines_split_paragraphs_and_single_breaks_become_br(self) -> None:
        html = render_body("Primera línea\nsegunda línea\n\nOtro párrafo.\n")
        self.assertEqual(
            html, "<p>Primera línea<br>segunda línea</p><p>Otro párrafo.</p>"
        )

    def test_inline_emphasis_strong_and_strikethrough(self) -> None:
        html = render_body("Era *muy* **tarde** y _nadie_ ~~vino~~.")
        self.assertEqual(
            html,
            "<p>Era <em>muy</em> <strong>tarde</strong> y <em>nadie</em> <del>vino</del>.</p>",
        )

    def test_underscores_inside_words_are_not_emphasis(self) -> None:
        self.assertEqual(render_body("mi_archivo_largo"), "<p>mi_archivo_largo</p>")

    def test_raw_html_is_escaped(self) -> None:
        html = render_body('<script>alert("x")</script> & <b>negrita</b>')
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>", html)
        self.assertEqual(
            html,
            "<p>&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; &lt;b&gt;negrita&lt;/b&gt;</p>",
        )

    def test_images_are_not_rendered(self) -> None:
        html = render_body("Mira: ![un faro](faro.png) y sigue.")
        self.assertNotIn("<img", html)
        self.assertEqual(html, "<p>Mira: un faro y sigue.</p>")

    def test_scene_separators(self) -> None:
        html = render_body("Antes.\n\n---\n\nDurante.\n\n* * *\n\nDespués.")
        self.assertEqual(
            html,
            '<p>Antes.</p><p class="escena">* * *</p><p>Durante.</p>'
            '<p class="escena">* * *</p><p>Después.</p>',
        )

    def test_triple_hyphens_next_to_text_become_em_dashes(self) -> None:
        source = "---Hola ---dijo---.\n\n---\n\n---**Adiós**."
        self.assertEqual(
            render_body(source),
            '<p>—Hola —dijo—.</p><p class="escena">* * *</p>'
            "<p>—<strong>Adiós</strong>.</p>",
        )
        self.assertEqual(plain_text(source), "—Hola —dijo—.\n\n—Adiós.")

    def test_triple_hyphens_in_note_links_keep_the_url(self) -> None:
        self.assertEqual(
            render_note("---Ver [a---b](https://example.com/a---b)"),
            '—Ver <a href="https://example.com/a---b" rel="noopener nofollow" '
            'target="_blank">a—b</a>',
        )

    def test_quotes_and_simple_lists(self) -> None:
        html = render_body("> Dijo que sí\n> y se fue.\n\n- pan\n* *sal*")
        self.assertEqual(
            html,
            "<blockquote>Dijo que sí<br>y se fue.</blockquote>"
            "<ul><li>pan</li><li><em>sal</em></li></ul>",
        )

    def test_emphasis_spans_single_line_breaks_only(self) -> None:
        source = "*uno\ndos* y **tres\ncuatro**"
        self.assertEqual(
            render_body(source),
            "<p><em>uno<br>dos</em> y <strong>tres<br>cuatro</strong></p>",
        )
        self.assertEqual(plain_text(source), "uno\ndos y tres\ncuatro")
        self.assertEqual(render_body("*uno\n\ndos*"), "<p>*uno</p><p>dos*</p>")
        self.assertEqual(render_note("*uno\n\ndos*"), "*uno<br><br>dos*")

    def test_combined_strong_and_emphasis_are_well_nested(self) -> None:
        cases = {
            "***a***": "<strong><em>a</em></strong>",
            "**a *b***": "<strong>a <em>b</em></strong>",
            "*a **b***": "<em>a <strong>b</strong></em>",
            "***a** b*": "<em><strong>a</strong> b</em>",
            "***a* b**": "<strong><em>a</em> b</strong>",
            "**2 * 3**": "<strong>2 * 3</strong>",
            "b********a****": "b****<em><strong>*a*</strong></em>",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(render_body(source), f"<p>{expected}</p>")

    def test_unclosed_emphasis_before_many_strongs_stays_fast(self) -> None:
        # An ambiguous pattern would backtrack exponentially and hang here.
        self.assertEqual(
            render_body("*a" + " **b**" * 200),
            "<p>*a" + " <strong>b</strong>" * 200 + "</p>",
        )

    def test_double_underscores_are_strong(self) -> None:
        self.assertEqual(render_body("__No__ vino."), "<p><strong>No</strong> vino.</p>")
        self.assertEqual(plain_text("__No__ vino."), "No vino.")
        for literal in ("mi__archivo__largo", "Querido ____ y ____"):
            self.assertEqual(render_body(literal), f"<p>{literal}</p>")

    def test_lists_and_quotes_next_to_a_sentence(self) -> None:
        self.assertEqual(
            render_body("Compró:\n- pan\n- sal\nY leyó:\n> Fin."),
            "<p>Compró:</p><ul><li>pan</li><li>sal</li></ul>"
            "<p>Y leyó:</p><blockquote>Fin.</blockquote>",
        )

    def test_backslash_keeps_signs_literal(self) -> None:
        source = r"\*no\* \_ni\_ \---Hola \<b> \&mdash; C:\dir"
        self.assertEqual(
            render_body(source),
            "<p>*no* _ni_ ---Hola &lt;b&gt; &amp;mdash; C:\\dir</p>",
        )
        self.assertEqual(plain_text(source), r"*no* _ni_ ---Hola <b> &mdash; C:\dir")

    def test_html_entities_become_safe_characters(self) -> None:
        source = "&mdash;Hola&nbsp;&#8212; &lt;script&gt; &inventada;"
        self.assertEqual(
            render_body(source),
            "<p>—Hola\u00a0— &lt;script&gt; &amp;inventada;</p>",
        )
        self.assertEqual(plain_text(source), "—Hola\u00a0— <script> &inventada;")

    def test_links_in_body_are_left_as_text(self) -> None:
        html = render_body("[pulsa](https://example.com)")
        self.assertNotIn("<a", html)


class RenderNoteTest(unittest.TestCase):
    def test_inline_format_line_breaks_and_links(self) -> None:
        html = render_note(
            "Escrito en un *tren*.\nVer [mi blog](https://example.com/a?b=1&c=2)."
        )
        self.assertEqual(
            html,
            'Escrito en un <em>tren</em>.<br>Ver <a href="https://example.com/a?b=1&amp;c=2" '
            'rel="noopener nofollow" target="_blank">mi blog</a>.',
        )

    def test_only_http_links_are_rendered(self) -> None:
        html = render_note('[x](javascript:alert(1)) <img src="y">')
        self.assertNotIn("<a", html)
        self.assertNotIn("<img", html)


class PlainTextAndWordCountTest(unittest.TestCase):
    SAMPLE = (
        "—Ya está —dijo mi **madre**—.\n"
        "Era *esto*.\n\n"
        "* * *\n\n"
        "> Una cita\n\n"
        "- un elemento\n"
        "- otro ~~más~~\n"
    )

    def test_plain_text_strips_markdown_markers(self) -> None:
        self.assertEqual(
            plain_text(self.SAMPLE),
            "—Ya está —dijo mi madre—.\nEra esto.\n\nUna cita\n\nun elemento\notro más",
        )

    def test_word_count_ignores_markup_and_bare_punctuation(self) -> None:
        # —Ya | está | —dijo | mi | madre—. | Era | esto. | Una | cita | un | elemento | otro | más
        self.assertEqual(word_count(self.SAMPLE), 13)
        self.assertEqual(word_count("Hola — adiós ... 2026"), 3)
        self.assertEqual(word_count(""), 0)


if __name__ == "__main__":
    unittest.main()
