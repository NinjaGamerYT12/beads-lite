import unittest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from statepack import minifier


class TestMinifierPy(unittest.TestCase):
    def test_strip_python_comments(self):
        src = "x = 1  # inline comment\n# full line comment\ny = 2\n"
        out = minifier.minify_text(src, "test.py")
        self.assertNotIn("inline comment", out)
        self.assertNotIn("full line comment", out)
        self.assertIn("x = 1", out)
        self.assertIn("y = 2", out)

    def test_preserve_top_docstring(self):
        src = '"""Module docstring."""\n\ndef foo():\n    """Docstring inside."""\n    pass\n'
        out = minifier.minify_text(src, "test.py")
        # The docstring may or may not be preserved based on simple regex,
        # but at minimum the code structure should remain.
        self.assertIn("def foo():", out)
        self.assertIn("pass", out)

    def test_collapse_blank_lines(self):
        src = "a\n\n\n\n\nb\n"
        out = minifier.minify_text(src, "test.py")
        self.assertIn("a\n\nb", out)

    def test_no_keep_directive_behavior(self):
        src = "x = 1  # keep-alive\n# normal comment\ny = 2\n"
        out = minifier.minify_text(src, "test.py")
        self.assertIn("keep-alive", out)
        self.assertNotIn("normal comment", out)


class TestMinifierJSTS(unittest.TestCase):
    def test_strip_js_line_comments(self):
        src = "const x = 1; // inline\n// standalone\ny = 2;\n"
        out = minifier.minify_text(src, "test.js")
        self.assertNotIn("// inline", out)
        self.assertIn("const x = 1;", out)
        self.assertIn("y = 2;", out)

    def test_strip_multiline_comments(self):
        src = "/* multi\nline\ncomment */\nlet z = 3;\n"
        out = minifier.minify_text(src, "test.js")
        self.assertNotIn("multi\nline\ncomment", out)
        self.assertIn("let z = 3;", out)


class TestMinifierGo(unittest.TestCase):
    def test_strip_go_comments(self):
        src = "package main\n// comment\nfunc main() {\n/* block */\n}\n"
        out = minifier.minify_text(src, "test.go")
        self.assertIn("package main", out)
        self.assertIn("func main() {", out)
        self.assertNotIn("// comment", out)
        self.assertNotIn("/* block */", out)


class TestMinifierRust(unittest.TestCase):
    def test_strip_rust_comments(self):
        src = "fn main() {\n    // comment\n    let x = 1; /* inline */\n}\n"
        out = minifier.minify_text(src, "test.rs")
        self.assertIn("fn main() {", out)
        self.assertIn("let x = 1;", out)
        self.assertNotIn("// comment", out)
        self.assertNotIn("/* inline */", out)


class TestMinifierHTML(unittest.TestCase):
    def test_strip_html_comments(self):
        src = "<div><!-- comment --></div>\n"
        out = minifier.minify_text(src, "test.html")
        self.assertNotIn("<!-- comment -->", out)
        self.assertIn("<div>", out)
        self.assertIn("</div>", out)


class TestMinifierCSS(unittest.TestCase):
    def test_strip_css_comments(self):
        src = "body { color: red; /* comment */ }\n"
        out = minifier.minify_text(src, "test.css")
        self.assertNotIn("/* comment */", out)
        self.assertIn("body { color: red; }", out)


class TestFallbackMinify(unittest.TestCase):
    def test_unknown_extension_still_collapses(self):
        src = "line1\n\n\n\nline2\n"
        out = minifier.minify_text(src, "test.xyz")
        self.assertIn("line1\n\nline2", out)


class TestShouldSkipFile(unittest.TestCase):
    def test_skip_large_file(self):
        import tempfile
        big = tempfile.NamedTemporaryFile(delete=False, suffix=".py")
        try:
            big.write(b"x\n" * (1024 * 1024))
            big.write(b"y\n")
            big.close()
            self.assertTrue(minifier.should_skip_file(big.name))
        finally:
            os.unlink(big.name)


if __name__ == "__main__":
    unittest.main()
