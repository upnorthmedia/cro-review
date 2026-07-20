"""End-to-end tests for convert_report.py (md -> docx/pdf).

Runs the real converter as a subprocess (its self-bootstrapping venv
included) and inspects the actual output files — the .docx via its XML,
the .pdf via magic bytes, the intermediate HTML via the converter's own
venv interpreter. No mocks.
"""

import base64
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "skills", "cro-review", "scripts", "convert_report.py")
VENV_PY = os.path.join(REPO, "skills", "cro-review", "scripts", "venv", "bin", "python")

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

# 1x1 red pixel PNG
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/"
    "q842iQAAAABJRU5ErkJggg=="
)

FIXTURE_MD = """\
# CRO Review: example.com
**URL:** https://example.com
**Date:** 2026-07-17

## Executive Summary

This paragraph is wrapped across
two source lines.

See the [evidence page](https://example.com/evidence) for details.

![Homepage hero](hero.png)

## Findings

- Top level finding
  - Nested supporting detail
- Second finding with `inline code` and **bold text**

1. First step
2. Second step

| Rank | Win | Evidence |
|------|-----|----------|
| 1 | **Fix CTA** | [shot](https://example.com/s.png) |
| 2 | Copy `alt` text | plain cell |

### Sub-section

Final paragraph.
"""


def _run(args, **kw):
    return subprocess.run(
        [sys.executable, SCRIPT] + args,
        capture_output=True, text=True, timeout=600, **kw,
    )


class ConvertReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cro-convert-test-")
        cls.md = os.path.join(cls.tmp, "report.md")
        with open(cls.md, "w", encoding="utf-8") as f:
            f.write(FIXTURE_MD)
        with open(os.path.join(cls.tmp, "hero.png"), "wb") as f:
            f.write(PNG_1PX)

        cls.docx_proc = _run([cls.md, "--format", "docx"])
        cls.docx = os.path.join(cls.tmp, "report.docx")
        cls.pdf_proc = _run([cls.md, "--format", "pdf"])
        cls.pdf = os.path.join(cls.tmp, "report.pdf")

        # The converter's own venv interpreter renders the intermediate
        # HTML the PDF path uses — inspectable without a PDF text extractor.
        cls.html = ""
        if os.path.exists(VENV_PY):
            code = (
                "import sys; sys.path.insert(0, %r); "
                "import convert_report as c; "
                "print(c.markdown_to_html_body(open(%r, encoding='utf-8').read(), base_dir=%r))"
                % (os.path.dirname(SCRIPT), cls.md, cls.tmp)
            )
            proc = subprocess.run(
                [VENV_PY, "-c", code], capture_output=True, text=True, timeout=120
            )
            cls.html_proc = proc
            cls.html = proc.stdout

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------------------------------------------------------------- docx

    def _document_xml(self):
        self.assertEqual(
            self.docx_proc.returncode, 0,
            f"docx conversion failed:\n{self.docx_proc.stdout}\n{self.docx_proc.stderr}",
        )
        with zipfile.ZipFile(self.docx) as z:
            return z.read("word/document.xml").decode("utf-8"), z.namelist()

    def _paragraph_texts(self):
        xml, _ = self._document_xml()
        root = ET.fromstring(xml)
        return [
            "".join(t.text or "" for t in p.iter(f"{W}t"))
            for p in root.iter(f"{W}p")
        ]

    def test_docx_merges_soft_wrapped_lines_into_one_paragraph(self):
        self.assertIn(
            "This paragraph is wrapped across two source lines.",
            self._paragraph_texts(),
        )

    def test_docx_renders_links_not_raw_markdown(self):
        paras = self._paragraph_texts()
        self.assertTrue(any("evidence page" in p for p in paras))
        self.assertFalse(
            any("](" in p for p in paras),
            f"raw markdown link syntax leaked into docx: {[p for p in paras if '](' in p]}",
        )
        with zipfile.ZipFile(self.docx) as z:
            rels = z.read("word/_rels/document.xml.rels").decode("utf-8")
        self.assertIn('Target="https://example.com/evidence"', rels)
        self.assertIn('TargetMode="External"', rels)

    def test_docx_embeds_local_images(self):
        _, names = self._document_xml()
        self.assertTrue(
            any(n.startswith("word/media/") for n in names),
            f"no embedded image parts in {names}",
        )

    def test_docx_keeps_nested_bullets_nested(self):
        xml, _ = self._document_xml()
        self.assertIn('w:val="ListBullet2"', xml)

    def test_docx_still_renders_tables(self):
        xml, _ = self._document_xml()
        self.assertIn("<w:tbl>", xml)
        self.assertTrue(any("Rank" in p for p in self._paragraph_texts()))

    # ----------------------------------------------------------------- pdf

    def test_pdf_is_produced(self):
        self.assertEqual(
            self.pdf_proc.returncode, 0,
            f"pdf conversion failed:\n{self.pdf_proc.stdout}\n{self.pdf_proc.stderr}",
        )
        with open(self.pdf, "rb") as f:
            self.assertEqual(f.read(5), b"%PDF-")

    # ---------------------------------------------------- intermediate html

    def test_html_renders_clickable_links(self):
        self.assertIn('<a href="https://example.com/evidence"', self.html)

    def test_html_nests_lists(self):
        li_pos = self.html.find("Top level finding")
        nested_ul = self.html.find("<ul>", li_pos)
        close_li = self.html.find("</li>", li_pos)
        self.assertTrue(
            li_pos != -1 and nested_ul != -1 and nested_ul < close_li,
            "nested bullet was flattened in HTML output",
        )

    def test_html_embeds_images(self):
        self.assertIn("<img", self.html)
        self.assertIn("data:image/png;base64", self.html)

    def test_html_merges_soft_wrapped_lines(self):
        self.assertIn("two source lines.", self.html)
        # the second source line must not become its own paragraph
        self.assertNotIn("<p>two source lines.</p>", self.html)


if __name__ == "__main__":
    unittest.main()
