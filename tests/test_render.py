import io
import unittest

from rich.console import Console

import render


def render_text(renderable, width=120):
    out = io.StringIO()
    console = Console(file=out, width=width, color_system=None)
    console.print(renderable)
    return out.getvalue()


class HelperTest(unittest.TestCase):
    def test_collapse_shows_overflow(self):
        self.assertEqual(render._collapse(["a", "b", "c", "d"]), "a, b, c (+1)")

    def test_collapse_short_list(self):
        self.assertEqual(render._collapse(["a", "b"]), "a, b")

    def test_collapse_empty(self):
        self.assertEqual(render._collapse([]), "-")

    def test_trunc_shortens(self):
        self.assertEqual(render._trunc("abcdefghijklmnopqrstuvwxyz", 10), "abcdefghij…")

    def test_trunc_short_value_unchanged(self):
        self.assertEqual(render._trunc("abc"), "abc")

    def test_fmt_list(self):
        self.assertEqual(render._fmt_list(["a", "b"]), "a, b")
        self.assertIsNone(render._fmt_list([]))

    def test_sev_style_critical_is_red(self):
        t = render._sev_style("Critical")
        self.assertIn("red", str(t.style))

    def test_sev_style_unknown_default(self):
        t = render._sev_style(None)
        self.assertIn("dim", str(t.style))

    def test_status_style_new_is_red(self):
        t = render._status_style("new")
        self.assertIn("red", str(t.style))

    def test_status_style_closed_is_green(self):
        t = render._status_style("closed")
        self.assertIn("green", str(t.style))


if __name__ == "__main__":
    unittest.main()
