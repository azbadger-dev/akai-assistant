"""Unit tests for `src/backend/markdown_parser.py` (Spec 030).

Uses exclusively Python's standard-library `unittest` (`0` external deps).
"""

import os
import sys
import unittest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from markdown_parser import is_valid_inline_math, parse_markdown_to_html


class TestMarkdownParserEmptyAndBase(unittest.TestCase):
    def test_empty_and_none_inputs(self) -> None:
        self.assertEqual(parse_markdown_to_html(""), "")
        self.assertEqual(parse_markdown_to_html("   \r\n\t  "), "")
        self.assertEqual(parse_markdown_to_html(None), "")  # type: ignore[arg-type]

    def test_headings_hr_and_paragraphs(self) -> None:
        md = "# Título\n\nPárrafo con **negrita** y *cursiva*.\n\n---\n\n#### Subtítulo"
        out = parse_markdown_to_html(md)
        self.assertIn("<h1>Título</h1>", out)
        self.assertIn("<p>Párrafo con <b>negrita</b> y <i>cursiva</i>.</p>", out)
        self.assertIn('<hr class="akai-hr">', out)
        self.assertIn("<h4>Subtítulo</h4>", out)


class TestGfmTables(unittest.TestCase):
    def test_table_with_alignments_and_escaped_pipe(self) -> None:
        md = (
            "| Clave | Valor | Métrica |\n"
            "| :--- | :---: | ---: |\n"
            "| A \\| B | `x | y` | 99% |\n"
            "| **Total** | $x_1$ | 100 |"
        )
        out = parse_markdown_to_html(md)
        self.assertIn('<div class="akai-table-wrap"><table class="akai-table">', out)
        self.assertIn('<th class="akai-align-left">Clave</th>', out)
        self.assertIn('<th class="akai-align-center">Valor</th>', out)
        self.assertIn('<th class="akai-align-right">Métrica</th>', out)
        self.assertIn('<td class="akai-align-left">A | B</td>', out)
        self.assertIn('<td class="akai-align-center"><code class="inline-code">x | y</code></td>', out)
        self.assertIn('<td class="akai-align-left"><b>Total</b></td>', out)
        self.assertIn('<td class="akai-align-center">$x_1$</td>', out)

    def test_pipe_text_without_separator_is_not_table(self) -> None:
        md = "Compara A | B | C\nOtra línea normal"
        out = parse_markdown_to_html(md)
        self.assertNotIn("<table", out)
        self.assertIn("<p>Compara A | B | C Otra línea normal</p>", out)

    def test_table_math_does_not_cross_unescaped_columns(self) -> None:
        md = (
            "| Total ($USD) | Flujo ($\\Delta H$) | Valor abs |\n"
            "| :--- | :---: | ---: |\n"
            "| Precio $50 | ($x^2$) | $a \\| b$ |\n"
            "| Mezcla ($\\text{kJ/kg}$) | Corriente ($\\dot{m}\\Delta\\hat{H}$) | $c$ |"
        )
        # Simulate corrupted JSON `\t` tab after `$` in one cell + mixed cells
        md_tabbed = md.replace(r"$\text{kJ/kg}$", "$\text{kJ/kg}$")
        out = parse_markdown_to_html(md_tabbed)
        self.assertIn('<div class="akai-table-wrap"><table class="akai-table">', out)
        self.assertIn('<th class="akai-align-left">Total ($USD)</th>', out)
        self.assertIn('<th class="akai-align-center">Flujo ($\\Delta H$)</th>', out)
        self.assertIn('<td class="akai-align-left">Precio $50</td>', out)
        self.assertIn('<td class="akai-align-center">($x^2$)</td>', out)
        self.assertIn('<td class="akai-align-right">$a | b$</td>', out)
        self.assertIn('<td class="akai-align-center">Corriente ($\\dot{m}\\Delta\\hat{H}$)</td>', out)

    def test_prose_inline_math_with_pipe_still_protected(self) -> None:
        md = "En prosa normal el valor absoluto $|x_1 * y_1|$ funciona."
        out = parse_markdown_to_html(md)
        self.assertNotIn("<table", out)
        self.assertNotIn("<i>", out)
        self.assertIn("$|x_1 * y_1|$", out)


class TestCalloutsAndQuotes(unittest.TestCase):
    def test_all_five_callouts_case_insensitive(self) -> None:
        cases = [
            ("note", "> [!note]\n> Info básica"),
            ("tip", "> [!Tip] Consejo rápido\n> Usa `ctrl+c`"),
            ("important", "> [!IMPORTANT]\n> Dato clave"),
            ("warning", "> [!Warning]\n> Cuidado"),
            ("caution", "> [!cAuTiOn]\n> Peligro"),
        ]
        for expected_type, md in cases:
            with self.subTest(callout=expected_type):
                out = parse_markdown_to_html(md)
                self.assertIn(f'class="akai-callout callout-{expected_type}"', out)
                self.assertIn(f'data-callout="{expected_type}"', out)
                self.assertIn('<svg class="callout-icon"', out)
                self.assertNotIn('bx-', out)
                self.assertIn('<div class="callout-body">', out)
        tip_out = parse_markdown_to_html(cases[1][1])
        self.assertIn('<span class="callout-title">Consejo rápido</span>', tip_out)

    def test_callout_multiline_with_list_and_code_block(self) -> None:
        md = (
            "> [!TIP] Paso guiado\n"
            "> Sigue estos pasos:\n"
            "> - Paso uno\n"
            "> - Paso dos\n"
            "> ```python\n"
            "> if a < b and c > d:\n"
            ">     print('ok')\n"
            "> ```"
        )
        out = parse_markdown_to_html(md)
        self.assertIn('data-callout="tip"', out)
        self.assertIn("<ul><li>Paso uno</li><li>Paso dos</li></ul>", out)
        self.assertIn('<div class="code-block">', out)
        self.assertIn('<span class="code-lang">python</span>', out)
        self.assertIn("if a &lt; b and c &gt; d:", out)
        self.assertNotIn("&amp;lt;", out)

    def test_continuous_blockquote_grouped(self) -> None:
        md = "> Primera línea\n> Segunda línea"
        out = parse_markdown_to_html(md)
        self.assertEqual(out.count("<blockquote"), 1)
        self.assertEqual(out, '<blockquote class="akai-quote">Primera línea<br>Segunda línea</blockquote>')


class TestListsChecklistsAndCards(unittest.TestCase):
    def test_nested_mixed_lists(self) -> None:
        md = (
            "- Nivel 1 A\n"
            "  - Nivel 2 A\n"
            "    1. Ordenado 1\n"
            "    2. Ordenado 2\n"
            "  - Nivel 2 B\n"
            "- Nivel 1 B"
        )
        out = parse_markdown_to_html(md)
        expected = (
            "<ul>"
            "<li>Nivel 1 A"
            "<ul>"
            "<li>Nivel 2 A"
            "<ol><li>Ordenado 1</li><li>Ordenado 2</li></ol>"
            "</li>"
            "<li>Nivel 2 B</li>"
            "</ul>"
            "</li>"
            "<li>Nivel 1 B</li>"
            "</ul>"
        )
        self.assertEqual(out, expected)

    def test_checklists(self) -> None:
        md = "- [ ] Pendiente\n- [x] Completada\n* [X] Mayúscula"
        out = parse_markdown_to_html(md)
        self.assertIn('<ul class="akai-checklist">', out)
        self.assertIn('class="akai-check-item" data-checked="false"', out)
        self.assertIn('aria-checked="false"', out)
        self.assertIn('class="akai-check-item is-checked" data-checked="true"', out)
        self.assertEqual(out.count('class="akai-check-btn"'), 3)

    def test_root_cards_preserved(self) -> None:
        md = "[1] **Archivo A** — ruta\n[2] **Archivo B** — ruta"
        out = parse_markdown_to_html(md)
        self.assertIn('<div class="cards-container">', out)
        self.assertIn('<div class="card"><div class="card-index">[1]</div><div class="card-content"><b>Archivo A</b> — ruta</div></div>', out)
        self.assertIn('<div class="card"><div class="card-index">[2]</div><div class="card-content"><b>Archivo B</b> — ruta</div></div>', out)

    def test_ordered_list_is_not_cards(self) -> None:
        md = "1. Primero\n2. Segundo"
        out = parse_markdown_to_html(md)
        self.assertEqual(out, "<ol><li>Primero</li><li>Segundo</li></ol>")


class TestCodeBlocksAndMath(unittest.TestCase):
    def test_code_blocks_with_and_without_lang(self) -> None:
        md = "```powershell\nGet-ChildItem | Where-Object { $_.Length -gt 0 }\n```\n\n```\nplain <tag> & line\n```"
        out = parse_markdown_to_html(md)
        self.assertIn('<span class="code-lang">powershell</span>', out)
        self.assertIn('class="code-copy-btn"', out)
        self.assertIn('<svg class="code-copy-icon"', out)
        self.assertNotIn('bx-', out)
        self.assertIn('<span class="code-copy-label">Copiar</span>', out)
        self.assertIn('<span class="code-lang">código</span>', out)
        self.assertIn("plain &lt;tag&gt; &amp; line", out)

    def test_math_protected_from_bold_and_italic(self) -> None:
        md = (
            "En línea $x_1 + x_2 = a * b * c$ y \\(y_1 + y_2\\).\n\n"
            "$$\\sum_{i=1}^{n} x_i * w_i$$\n\n"
            "\\[\\frac{a_1}{b_2}\\]"
        )
        out = parse_markdown_to_html(md)
        self.assertNotIn("<i>", out)
        self.assertNotIn("<b>", out)
        self.assertIn("$x_1 + x_2 = a * b * c$", out)
        self.assertIn("\\(y_1 + y_2\\)", out)
        self.assertIn("$$\\sum_{i=1}^{n} x_i * w_i$$", out)
        self.assertIn("\\[\\frac{a_1}{b_2}\\]", out)

    def test_anti_false_positive_currency_and_shell_vars(self) -> None:
        md = "Cuesta $50 o entre $10 y $20 con $env:PATH y $env:TEMP, pero $x_1 + y_1$ sí es math."
        out = parse_markdown_to_html(md)
        self.assertIn("$50", out)
        self.assertIn("entre $10 y $20", out)
        self.assertIn("$env:PATH", out)
        self.assertIn("$x_1 + y_1$", out)
        self.assertNotIn("<i>", out)

        self.assertFalse(is_valid_inline_math("10 y ", before_char=" ", after_char="2"))
        self.assertFalse(is_valid_inline_math("10 USD", before_char=" ", after_char=" "))
        self.assertFalse(is_valid_inline_math(" x ", before_char=" ", after_char=" "))
        self.assertTrue(is_valid_inline_math("2x + 1", before_char=" ", after_char="."))
        self.assertTrue(is_valid_inline_math("a * b", before_char="(", after_char=")"))


class TestXssSanitization(unittest.TestCase):
    def test_raw_html_and_dangerous_links_neutralized(self) -> None:
        md = (
            '<script>alert("xss")</script> '
            '<img src=x onerror=alert(1)> '
            '[malo](javascript:alert(1)) '
            '[tabs](java\tscript:alert(1)) '
            '[data](data:text/html,<script>1</script>) '
            '[vbs](vbscript:msgbox(1)) '
            '[bueno](https://example.com/docs) '
            '[local](file:///C:/Users/Admin/test.txt)'
        )
        out = parse_markdown_to_html(md)
        self.assertNotIn("<script>", out)
        self.assertNotIn("<img", out)
        self.assertNotIn("javascript:", out.lower())
        self.assertNotIn("vbscript:", out.lower())
        self.assertNotIn("data:text/html", out.lower())
        self.assertIn("&lt;script&gt;", out)
        self.assertIn('href="https://example.com/docs"', out)
        self.assertIn('href="file:///C:/Users/Admin/test.txt"', out)


if __name__ == "__main__":
    unittest.main()
