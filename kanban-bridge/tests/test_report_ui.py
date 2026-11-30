"""Unit tests for report_ui (interactive report & Q&A helpers)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import report_ui


class ReportUiTests(unittest.TestCase):
    def test_extract_questions_parses_options_recommended_multi_and_freetext(self):
        src = (
            "## TL;DR\nProposed plan.\n\n"
            "QUESTIONS:\n"
            "1. Remove dead handlers?\n"
            "   - Remove both files [recommended]\n"
            "   - Keep and wire them\n"
            "2. Extra checks to run? [multi]\n"
            "   - clippy\n"
            "   - fmt\n"
            "3. Any deployment notes?\n"
            "\nTrailing text."
        )
        cleaned, qs = report_ui.extract_questions(src)
        self.assertNotIn("QUESTIONS:", cleaned)
        self.assertIn("## TL;DR", cleaned)
        self.assertIn("Trailing text.", cleaned)
        self.assertEqual(len(qs), 3)

        self.assertEqual(qs[0]["id"], "q1")
        self.assertFalse(qs[0]["multi"])
        self.assertEqual(
            qs[0]["options"],
            [
                {"label": "Remove both files", "recommended": True},
                {"label": "Keep and wire them", "recommended": False},
            ],
        )
        self.assertTrue(qs[1]["multi"])
        self.assertEqual(len(qs[1]["options"]), 2)
        self.assertEqual(qs[2]["options"], [])

    def test_sign_and_verify_report_link(self):
        url = report_ui.report_link("http://127.0.0.1:8787", "sec", "123", "456")
        self.assertIn("/report?", url)
        sig = url.split("s=")[-1]
        self.assertTrue(report_ui.verify_report_sig("sec", "123", "456", sig))
        self.assertFalse(report_ui.verify_report_sig("sec", "123", "999", sig))
        self.assertFalse(report_ui.verify_report_sig("wrong", "123", "456", sig))

    def test_save_and_load_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            rdir = Path(tmp) / "reports"
            report_ui.save_report(
                rdir,
                {
                    "task_id": "t1",
                    "comment_id": "c1",
                    "title": "Test card",
                    "raw_markdown": "## TL;DR\nDone.",
                    "questions": [],
                },
            )
            loaded = report_ui.load_report(rdir, "t1", "c1")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["title"], "Test card")
            latest = report_ui.load_report(rdir, "t1")
            self.assertIsNotNone(latest)
            self.assertEqual(latest["comment_id"], "c1")

    def test_format_planka_summary_short_vs_questions_vs_long(self):
        short = report_ui.format_planka_summary("All good.", [], "http://r/1", "DONE")
        self.assertIn("All good.", short)
        self.assertIn("[📊 Open Report](http://r/1)", short)

        qs = [{"id": "q1", "prompt": "Proceed with A?", "options": [], "multi": False}]
        with_q = report_ui.format_planka_summary("## TL;DR\nPlan.", qs, "http://r/2", "NEEDS_INPUT")
        self.assertIn("Open Report & Answer Questions (1)", with_q)
        self.assertNotIn("Proceed with A?", with_q)
        self.assertNotIn("TL;DR", with_q)

        long_md = "\n".join(f"Line {i}" for i in range(40))
        long_sum = report_ui.format_planka_summary(long_md, [], "http://r/3", "DONE")
        self.assertIn("Open Full Report & Review Actions", long_sum)
        self.assertNotIn("Line 0", long_sum)
        self.assertLess(len(long_sum), len(long_md))

    def test_markdown_to_html_tables_mermaid_and_xss_escape(self):
        md = (
            "# Title <script>alert(1)</script>\n\n"
            "| File | Status |\n"
            "| --- | --- |\n"
            "| `a.py` | **OK** |\n\n"
            "```mermaid\nflowchart LR\n  A --> B\n```\n"
        )
        out = report_ui.markdown_to_html(md)
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn("<table>", out)
        self.assertIn("<code>a.py</code>", out)
        self.assertIn("<strong>OK</strong>", out)
        self.assertIn('<pre class="mermaid">', out)

    def test_markdown_to_html_inlines_fenced_svg(self):
        md = (
            "Look:\n\n"
            '```svg\n<svg viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>\n```\n'
        )
        out = report_ui.markdown_to_html(md)
        self.assertIn('<div class="diagram-wrap">', out)
        self.assertIn("<svg", out)
        self.assertNotIn("<pre><code", out)

    def test_markdown_to_html_diagram_design_extracts_svg(self):
        doc = (
            "<!doctype html><html><head><style>body{}</style></head><body>"
            "<h1>Diagram</h1><script>alert('x')</script>"
            '<svg width="20" height="20"><rect width="20" height="20"/></svg>'
            "<p>footer</p></body></html>"
        )
        out = report_ui.markdown_to_html(f"```diagram-design\n{doc}\n```\n")
        self.assertIn('<div class="diagram-wrap">', out)
        self.assertIn("<svg", out)
        self.assertNotIn("<h1>", out)
        self.assertNotIn("<script", out)
        self.assertNotIn("footer", out)

    def test_sanitize_inline_svg_strips_script_and_handlers(self):
        raw = (
            '<svg onload="evil()"><script>alert(1)</script>'
            '<rect width="5" height="5" style="fill:red"/></svg>'
        )
        out = report_ui._sanitize_inline_svg(raw)
        self.assertIn("<svg", out)
        self.assertNotIn("<script", out)
        self.assertNotIn("onload", out)
        self.assertIn('style="fill:red"', out)

    def test_sanitize_inline_svg_strips_external_href(self):
        raw = (
            '<svg><image xlink:href="http://evil.example/x.png"/>'
            '<image src="javascript:alert(1)"/><use href="#local"/></svg>'
        )
        out = report_ui._sanitize_inline_svg(raw)
        self.assertIn("<svg", out)
        self.assertNotIn("http://evil.example", out)
        self.assertNotIn("xlink:href", out)
        self.assertNotIn("javascript:", out)
        self.assertIn('href="#local"', out)

    def test_sanitize_inline_svg_returns_empty_without_svg(self):
        self.assertEqual(report_ui._sanitize_inline_svg("no svg here <div>hi</div>"), "")

    def test_svg_sanitizer_neutralizes_reviewer_bypasses(self):
        # D1: `/` is a valid attribute separator, so `onload=` must still be stripped.
        d1 = "<svg/onload=alert(1)><rect/></svg>"
        # D2: entity-encoded / whitespace-smuggled javascript: schemes in href.
        d2_entity = '<svg><a href="java&#115;cript:alert(1)"/></svg>'
        d2_hex = '<svg><a href="jav&#x09;ascript:alert(1)"/></svg>'
        d2_tab = '<svg><a href="java\tscript:alert(1)"/></svg>'
        # D3: unterminated <script> opening tag.
        d3 = "<svg><script>alert(1)</svg>"
        bad_tokens = ("<script", "onload=", "onerror=", "javascript:", "@import", "url(http")
        for raw in (d1, d2_entity, d2_hex, d2_tab, d3):
            out = report_ui.markdown_to_html(f"```svg\n{raw}\n```\n")
            for token in bad_tokens:
                self.assertNotIn(token, out, f"{token!r} leaked from {raw!r}")

        # The event handler in D1 is removed but the geometry is kept.
        self.assertIn("<rect/>", report_ui._sanitize_inline_svg(d1))
        self.assertNotIn("onload", report_ui._sanitize_inline_svg(d1))
        # The dangerous href attributes are dropped entirely.
        for raw in (d2_entity, d2_hex, d2_tab):
            self.assertNotIn("href", report_ui._sanitize_inline_svg(raw))
        # Unterminated script tag is gone.
        self.assertNotIn("<script", report_ui._sanitize_inline_svg(d3))

    def test_extract_first_svg_returns_only_first_complete_element(self):
        # Trailing markup after the first </svg> must be discarded.
        spoof = '<svg></svg><form action="https://evil.example"><input name=pw><button>Login</button></form></svg>'
        self.assertEqual(report_ui._extract_first_svg(spoof), "<svg></svg>")
        style = "<svg></svg><style>body{display:none}</style></svg>"
        self.assertEqual(report_ui._extract_first_svg(style), "<svg></svg>")
        # Nested <svg> elements are kept via depth counting.
        nested = '<svg viewBox="0 0 4 4"><svg><rect/></svg><circle/></svg>'
        self.assertEqual(report_ui._extract_first_svg(nested), nested)
        # Unbalanced input fails closed.
        self.assertEqual(report_ui._extract_first_svg("<svg><rect/>"), "")
        self.assertEqual(report_ui._extract_first_svg("no svg here"), "")

        out_form = report_ui.markdown_to_html(f"```svg\n{spoof}\n```\n")
        self.assertNotIn("<form", out_form)
        self.assertNotIn("action=", out_form)
        self.assertNotIn("<input", out_form)
        out_style = report_ui.markdown_to_html(f"```svg\n{style}\n```\n")
        self.assertNotIn("<style", out_style)
        self.assertNotIn("body{", out_style)

        out_nested = report_ui.markdown_to_html(f"```svg\n{nested}\n```\n")
        self.assertIn('<div class="diagram-wrap">', out_nested)
        self.assertEqual(out_nested.count("<svg"), 2)

        out_bad = report_ui.markdown_to_html("```svg\n<svg><rect/>\n```\n")
        self.assertIn("<pre><code", out_bad)
        self.assertNotIn("diagram-wrap", out_bad)

    def test_extract_first_svg_matches_all_end_tag_forms(self):
        # </svg/>, </svg />, </svg foo="x"> and </svg\t> are all valid end tags;
        # trailing HTML after them must not be inlined.
        variants = (
            '<svg><rect></svg/><form action="https://evil.example"><input name=pw></form></svg>',
            '<svg><rect></svg /><style>body{display:none}</style></svg>',
            '<svg><rect></svg foo="x"><style>body{display:none}</style></svg>',
            '<svg><rect></svg\t><style>body{display:none}</style></svg>',
        )
        for raw in variants:
            out = report_ui.markdown_to_html(f"```svg\n{raw}\n```\n")
            self.assertNotIn("<form", out, raw)
            self.assertNotIn("action=", out, raw)
            self.assertNotIn("<input", out, raw)
            self.assertNotIn("<style", out, raw)
            self.assertNotIn("body{", out, raw)

    def test_extract_first_svg_regressions_still_hold(self):
        single = '<svg viewBox="0 0 4 4"><rect/></svg>'
        self.assertIn('<div class="diagram-wrap">', report_ui.markdown_to_html(f"```svg\n{single}\n```\n"))
        nested = '<svg viewBox="0 0 4 4"><svg><rect/></svg><circle/></svg>'
        out_nested = report_ui.markdown_to_html(f"```svg\n{nested}\n```\n")
        self.assertIn('<div class="diagram-wrap">', out_nested)
        self.assertEqual(out_nested.count("<svg"), 2)
        out_bad = report_ui.markdown_to_html("```svg\n<svg><rect/>\n```\n")
        self.assertIn("<pre><code", out_bad)
        self.assertNotIn("diagram-wrap", out_bad)

    def test_svg_sanitizer_closes_url_attribute_bypass(self):
        # `/`, `"` and tag-start are valid attribute separators; entity-encoded
        # schemes must not survive, and only `#fragment` URLs may be kept.
        vectors = (
            '<svg><a/href="&#106;avascript:alert(1)"><text>click</text></a></svg>',
            '<svg><a/href="&#x6a;avascript:alert(1)"><text>click</text></a></svg>',
            '<svg><image/xlink:href="&#106;avascript:alert(1)"/></svg>',
            '<svg><use/href="&#106;avascript:alert(1)"/></svg>',
            '<svg x="y"href="&#106;avascript:alert(1)"/></svg>',
            '<svg><a/href="data:text/html,<script>alert(1)</script>">x</a></svg>',
        )
        bad_tokens = (
            "<script",
            "onload=",
            "onclick=",
            "javascript:",
            "data:text/html",
            "@import",
            "url(http",
        )
        for raw in vectors:
            out = report_ui.markdown_to_html(f"```svg\n{raw}\n```\n")
            for token in bad_tokens:
                self.assertNotIn(token, out, f"{token!r} leaked from {raw!r}")

        # The click vector must not keep a decodable dangerous href.
        sanitized_click = report_ui._sanitize_inline_svg(vectors[0]).lower()
        self.assertNotIn("href", sanitized_click)
        self.assertNotIn("javascript", sanitized_click)
        # An internal fragment reference is preserved and considered safe.
        normal = '<svg><use href="#clip"/></svg>'
        self.assertTrue(report_ui._svg_is_safe(report_ui._sanitize_inline_svg(normal)))
        self.assertIn('href="#clip"', report_ui._sanitize_inline_svg(normal))

    def test_svg_is_safe_flags_dangerous_patterns(self):
        for bad in (
            '<svg><script>alert(1)</script></svg>',
            '<svg/onload=alert(1)></svg>',
            '<svg onerror="x()"></svg>',
            '<svg><a href="javascript:alert(1)"/></svg>',
            '<svg><a href="&#106;avascript:alert(1)"/></svg>',
            '<svg><a href="data:text/html,<script>x</script>"/></svg>',
            '<svg><foreignObject><div/></foreignObject></svg>',
            "<svg><style>@import 'x.css';</style></svg>",
            "<svg><style>rect{fill:url(http://evil.example/x)}</style></svg>",
        ):
            self.assertFalse(report_ui._svg_is_safe(bad), bad)

        good = (
            '<svg viewBox="0 0 10 10" role="img" aria-label="ok">'
            '<defs><clipPath id="clip"><rect width="9" height="9"/></clipPath></defs>'
            '<rect width="9" height="9" clip-path="url(#clip)" style="fill:red"/>'
            '<use href="#clip"/></svg>'
        )
        self.assertTrue(report_ui._svg_is_safe(good))

    def test_sanitize_inline_svg_handles_large_nested_input_quickly(self):
        import time

        depth = 6000
        raw = "<svg>" + "<g>" * depth + "<rect/>" + "</g>" * depth + "</svg>"
        self.assertGreater(len(raw), 30000)
        start = time.monotonic()
        out = report_ui._sanitize_inline_svg(raw)
        elapsed = time.monotonic() - start
        self.assertTrue(out.startswith("<svg>"))
        self.assertLess(elapsed, 2.0, f"sanitizing took {elapsed:.3f}s (possible ReDoS)")

    def test_markdown_to_html_svg_fence_without_svg_falls_back(self):
        out = report_ui.markdown_to_html("```svg\nnot really svg <div>hi</div>\n```\n")
        self.assertIn("<pre><code", out)
        self.assertNotIn("diagram-wrap", out)

    def test_markdown_to_html_mermaid_and_plain_code_unchanged(self):
        md = "```mermaid\nflowchart LR\n A-->B\n```\n\n```python\nprint('hi')\n```\n"
        out = report_ui.markdown_to_html(md)
        self.assertIn('<pre class="mermaid">', out)
        self.assertIn('<pre><code class="lang-python">', out)
        self.assertNotIn("diagram-wrap", out)

    def test_format_qa_reply_and_render_report_page(self):
        qs = [
            {
                "id": "q1",
                "prompt": "Pick one",
                "options": [
                    {"label": "Alpha", "recommended": True},
                    {"label": "Beta", "recommended": False},
                ],
                "multi": False,
            },
            {"id": "q2", "prompt": "Notes?", "options": [], "multi": False},
        ]
        reply = report_ui.format_qa_reply(qs, {"action": ["submit"], "q1": ["Beta"], "q2_note": ["Ship it"]})
        self.assertEqual(reply, "1. Beta\n2. Ship it")

        defaults = report_ui.format_qa_reply(qs, {"action": ["proceed_defaults"]})
        self.assertIn("1. Alpha", defaults)

        html_page = report_ui.render_report_page(
            {
                "task_id": "t1",
                "title": "Card 1",
                "status": "NEEDS_INPUT",
                "raw_markdown": "## TL;DR\nHello",
                "questions": qs,
                "attachments": [{"name": "arch.png", "url": "http://localhost:3000/att/arch.png"}],
            },
            card_url="http://localhost:3000/cards/t1",
            still_open=True,
        )
        self.assertIn("Submit Answers", html_page)
        self.assertIn("arch.png", html_page)
        self.assertIn("Recommended", html_page)

    def test_format_planka_summary_never_leaves_fence_open(self):
        reply = "\n".join(
            [
                "I inspected the screenshot and traced the signal-detection path.",
                "",
                "## TL;DR",
                "",
                "Nothing asks a strategy whether it wants to trade; a backend task "
                "evaluates every Active strategy on each closed candle and only "
                "emits a signal on a confirmed state transition.",
                "",
                "## How a signal is (or isn't) produced",
                "",
                "```mermaid",
                "flowchart LR",
                "  A --> B",
                "  B --> C",
                "  C --> D",
                "  D --> E",
                "```",
                "",
                "More detail after the diagram.",
                "One more trailing line.",
                "Extra detail line 1.",
                "Extra detail line 2.",
                "Extra detail line 3.",
                "Extra detail line 4.",
                "Extra detail line 5.",
                "Extra detail line 6.",
                "Extra detail line 7.",
                "Extra detail line 8.",
                "Extra detail line 9.",
                "Extra detail line 10.",
            ]
        )
        out = report_ui.format_planka_summary(reply, [], "http://r/9", "DONE")
        self.assertEqual(out.count("```") % 2, 0)
        self.assertGreater(out.index("Open Full Report"), out.rfind("```"))

    def test_ensure_balanced_fences_closes_open_block(self):
        opened = report_ui.ensure_balanced_fences("a\n```mermaid\nx")
        self.assertEqual(opened.count("```"), 2)
        self.assertTrue(opened.rstrip().endswith("```"))

        balanced = "a\n```\nb\n```\n"
        self.assertEqual(report_ui.ensure_balanced_fences(balanced), balanced)

    def test_ensure_balanced_fences_uses_opening_marker(self):
        tilde = report_ui.ensure_balanced_fences("a\n~~~mermaid\nx")
        self.assertTrue(tilde.rstrip().endswith("~~~"))
        self.assertFalse(tilde.rstrip().endswith("```"))

        backtick = report_ui.ensure_balanced_fences("a\n```mermaid\nx")
        self.assertTrue(backtick.rstrip().endswith("```"))

    def test_format_planka_summary_closes_tilde_fence(self):
        reply = "\n".join(
            [
                "I inspected the screenshot and traced the signal-detection path.",
                "",
                "## TL;DR",
                "",
                "Nothing asks a strategy whether it wants to trade; a backend task "
                "evaluates every Active strategy on each closed candle and only "
                "emits a signal on a confirmed state transition.",
                "",
                "## How a signal is (or isn't) produced",
                "",
                "~~~mermaid",
                "flowchart LR",
                "  A --> B",
                "  B --> C",
                "  C --> D",
                "  D --> E",
                "~~~",
                "",
                "More detail after the diagram.",
                "Extra detail line 1.",
                "Extra detail line 2.",
                "Extra detail line 3.",
                "Extra detail line 4.",
                "Extra detail line 5.",
                "Extra detail line 6.",
                "Extra detail line 7.",
                "Extra detail line 8.",
                "Extra detail line 9.",
                "Extra detail line 10.",
            ]
        )
        out = report_ui.format_planka_summary(reply, [], "http://r/10", "DONE")
        self.assertEqual(out.count("~~~") % 2, 0)
        self.assertGreater(out.index("Open Full Report"), out.rfind("~~~"))


if __name__ == "__main__":
    unittest.main()
