#!/usr/bin/env python3
"""
Convert a CRO review markdown report to docx or pdf.

Usage:
    python3 convert_report.py REPORT.md --format docx
    python3 convert_report.py REPORT.md --format pdf [--output OUT_PATH]

Dependencies are self-contained: on first run the script creates a venv next
to itself (scripts/venv) with its dependencies, then re-executes inside it.
Markdown is parsed with markdown-it-py (CommonMark + tables + linkify), so
links are clickable, local images are embedded, and nested lists survive.
PDF rendering uses headless Chromium (shared ms-playwright cache).
"""

from __future__ import annotations

import argparse
import base64
import mimetypes
import os
import re
import subprocess
import sys

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_PY = os.path.join(SCRIPTS_DIR, "venv", "bin", "python")
DEPS = ("python-docx", "playwright", "markdown-it-py", "linkify-it-py")
DEPS_MARKER = os.path.join(SCRIPTS_DIR, "venv", ".deps")

ACCENT_HEX = "1F4E3D"  # deep green
ZEBRA_HEX = "F2F5F3"
LINK_HEX = "0563C1"


def ensure_venv() -> None:
    """Re-exec inside the skill-local venv, bootstrapping it on first run.

    The .deps marker records the installed dependency list so an existing
    venv is upgraded in place when DEPS changes.
    """
    # Compare unresolved paths: venv pythons are symlinks to the base
    # interpreter, so realpath() would falsely report "already in venv"
    if os.path.abspath(sys.executable) == VENV_PY or sys.prefix == os.path.dirname(os.path.dirname(VENV_PY)):
        return
    want = "\n".join(DEPS)
    have = ""
    if os.path.exists(DEPS_MARKER):
        with open(DEPS_MARKER, encoding="utf-8") as f:
            have = f.read()
    if not os.path.exists(VENV_PY) or have != want:
        print("Bootstrapping venv (python-docx, playwright, markdown-it-py)...")
        venv_dir = os.path.dirname(os.path.dirname(VENV_PY))
        if not os.path.exists(VENV_PY):
            subprocess.check_call([sys.executable, "-m", "venv", venv_dir])
        subprocess.check_call([VENV_PY, "-m", "pip", "-q", "install", *DEPS])
        # No-op if the matching Chromium build is already in the shared cache
        subprocess.check_call([VENV_PY, "-m", "playwright", "install", "chromium"])
        with open(DEPS_MARKER, "w", encoding="utf-8") as f:
            f.write(want)
    os.execv(VENV_PY, [VENV_PY, os.path.abspath(__file__)] + sys.argv[1:])


# ---------------------------------------------------------------- parsing

def _parser():
    from markdown_it import MarkdownIt

    return MarkdownIt("commonmark", {"linkify": True}).enable("table").enable("linkify")


def _resolve_image(src: str, base_dir: str) -> str | None:
    """Local filesystem path for an image src, or None for remote/missing."""
    if re.match(r"^(https?:|data:)", src):
        return None
    path = src if os.path.isabs(src) else os.path.join(base_dir, src)
    return path if os.path.isfile(path) else None


def _embed_image_src(src: str, base_dir: str) -> str:
    """Inline a local image as a data URI so the rendered page is hermetic."""
    path = _resolve_image(src, base_dir)
    if not path:
        return src
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def markdown_to_html_body(text: str, base_dir: str = "") -> str:
    """Render markdown to the HTML body used for PDF output."""
    md = _parser()
    tokens = md.parse(text)
    for tok in tokens:
        if tok.type == "inline" and tok.children:
            for child in tok.children:
                if child.type == "image":
                    child.attrSet("src", _embed_image_src(child.attrGet("src") or "", base_dir))
    return md.renderer.render(tokens, md.options, {})


# ---------------------------------------------------------------- docx

def emit_docx(md_text: str, base_dir: str, out_path: str) -> None:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from markdown_it.tree import SyntaxTreeNode

    accent = RGBColor.from_string(ACCENT_HEX)
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for name, size, before in (("Heading 1", 16, 18), ("Heading 2", 13, 12), ("Heading 3", 11.5, 8)):
        st = doc.styles[name]
        st.font.name = "Calibri Light"
        st.font.size = Pt(size)
        st.font.color.rgb = accent
        st.font.bold = True
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.keep_with_next = True
    doc.styles["Title"].font.name = "Calibri Light"
    doc.styles["Title"].font.size = Pt(26)
    doc.styles["Title"].font.color.rgb = accent
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = Inches(0.8)
        sec.left_margin = sec.right_margin = Inches(0.9)

    max_img_width = Inches(6.3)

    def cap_width(picture):
        if picture.width > max_img_width:
            scale = max_img_width / picture.width
            picture.height = int(picture.height * scale)
            picture.width = max_img_width

    def add_hyperlink(par, url, text):
        r_id = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), r_id)
        run = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), LINK_HEX)
        rpr.append(color)
        underline = OxmlElement("w:u")
        underline.set(qn("w:val"), "single")
        rpr.append(underline)
        run.append(rpr)
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = text
        run.append(t)
        link.append(run)
        par._p.append(link)

    def plain_text(nodes) -> str:
        parts = []
        for n in nodes:
            if n.type in ("text", "code_inline"):
                parts.append(n.content)
            elif n.type in ("softbreak", "hardbreak"):
                parts.append(" ")
            elif n.children:
                parts.append(plain_text(n.children))
        return "".join(parts)

    def add_inline(par, nodes, bold=False, italic=False):
        for n in nodes:
            if n.type == "text":
                r = par.add_run(n.content)
                r.bold = bold or None
                r.italic = italic or None
            elif n.type == "strong":
                add_inline(par, n.children, True, italic)
            elif n.type == "em":
                add_inline(par, n.children, bold, True)
            elif n.type == "code_inline":
                r = par.add_run(n.content)
                r.font.name = "Consolas"
                r.font.size = Pt(9.5)
            elif n.type == "link":
                add_hyperlink(par, n.attrs.get("href", ""), plain_text(n.children))
            elif n.type == "image":
                path = _resolve_image(n.attrs.get("src", ""), base_dir)
                if path:
                    cap_width(par.add_run().add_picture(path))
                else:
                    par.add_run(f"[image: {plain_text(n.children) or n.attrs.get('src', '')}]")
            elif n.type in ("softbreak", "hardbreak"):
                par.add_run(" ")
            elif n.children:
                add_inline(par, n.children, bold, italic)

    def shade(cell, fill):
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), fill)
        cell._tc.get_or_add_tcPr().append(shd)

    BULLET_STYLES = ("List Bullet", "List Bullet 2", "List Bullet 3")
    NUMBER_STYLES = ("List Number", "List Number 2", "List Number 3")

    def render_list(node, depth):
        styles = NUMBER_STYLES if node.type == "ordered_list" else BULLET_STYLES
        style = styles[min(depth, len(styles) - 1)]
        for item in node.children:
            for child in item.children:
                if child.type in ("bullet_list", "ordered_list"):
                    render_list(child, depth + 1)
                elif child.type == "paragraph":
                    p = doc.add_paragraph(style=style)
                    add_inline(p, child.children[0].children if child.children else [])
                    p.paragraph_format.space_after = Pt(3)

    def render_table(node):
        rows = [tr.children for section in node.children for tr in section.children]
        if not rows:
            return
        ncols = max(len(r) for r in rows)
        table = doc.add_table(rows=len(rows), cols=ncols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        for ri, row in enumerate(rows):
            for ci in range(ncols):
                cell = table.cell(ri, ci)
                par = cell.paragraphs[0]
                par.paragraph_format.space_after = Pt(2)
                if ci < len(row) and row[ci].children:
                    add_inline(par, row[ci].children[0].children)
                for r in par.runs:
                    r.font.size = Pt(9.5)
                if ri == 0:
                    shade(cell, ACCENT_HEX)
                    for r in par.runs:
                        r.font.bold = True
                        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                elif ri % 2 == 0:
                    shade(cell, ZEBRA_HEX)
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    md = _parser()
    tree = SyntaxTreeNode(md.parse(md_text))

    title_seen = False
    in_meta = False  # bold-led paragraphs right after the title (URL/Date lines)
    for node in tree.children:
        if node.type == "heading":
            inline = node.children[0].children if node.children else []
            if node.tag == "h1" and not title_seen:
                p = doc.add_paragraph(style="Title")
                add_inline(p, inline)
                title_seen = True
                in_meta = True
                continue
            in_meta = False
            level = {"h1": 1, "h2": 1, "h3": 2, "h4": 3}.get(node.tag, 3)
            p = doc.add_paragraph(style=f"Heading {level}")
            add_inline(p, inline)
        elif node.type == "paragraph":
            inline = node.children[0].children if node.children else []
            if len(inline) == 1 and inline[0].type == "image":
                path = _resolve_image(inline[0].attrs.get("src", ""), base_dir)
                if path:
                    cap_width(doc.add_picture(path))
                    continue
            p = doc.add_paragraph()
            add_inline(p, inline)
            if in_meta and inline and inline[0].type == "strong":
                for r in p.runs:
                    r.font.size = Pt(10)
                    r.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
                p.paragraph_format.space_after = Pt(2)
            else:
                in_meta = False
        elif node.type in ("bullet_list", "ordered_list"):
            in_meta = False
            render_list(node, 0)
        elif node.type == "table":
            in_meta = False
            render_table(node)
        elif node.type in ("fence", "code_block"):
            in_meta = False
            for line in node.content.rstrip("\n").split("\n"):
                p = doc.add_paragraph()
                r = p.add_run(line)
                r.font.name = "Consolas"
                r.font.size = Pt(9)
                p.paragraph_format.space_after = Pt(0)
        elif node.type == "blockquote":
            in_meta = False
            for child in node.children:
                if child.type == "paragraph":
                    p = doc.add_paragraph()
                    add_inline(p, child.children[0].children if child.children else [])
                    p.paragraph_format.left_indent = Inches(0.3)
                    for r in p.runs:
                        r.italic = True
    doc.save(out_path)


# ---------------------------------------------------------------- pdf

CSS = f"""
body {{ font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif;
       font-size: 10.5pt; line-height: 1.45; color: #222; }}
h1 {{ font-size: 24pt; color: #{ACCENT_HEX}; margin: 0 0 4pt; }}
h1 + p, h1 + p + p, h1 + p + p + p {{ color: #595959; font-size: 9.5pt; margin: 0 0 2pt; }}
h2 {{ font-size: 15pt; color: #{ACCENT_HEX}; margin: 18pt 0 5pt;
     border-bottom: 1.5pt solid #{ACCENT_HEX}; padding-bottom: 2pt;
     page-break-after: avoid; }}
h3 {{ font-size: 12pt; color: #{ACCENT_HEX}; margin: 12pt 0 4pt; page-break-after: avoid; }}
h4 {{ font-size: 10.5pt; color: #{ACCENT_HEX}; margin: 9pt 0 3pt; page-break-after: avoid; }}
p, li {{ margin: 0 0 5pt; }}
ul, ol {{ margin: 0 0 6pt; padding-left: 18pt; }}
li > ul, li > ol {{ margin-bottom: 0; }}
a {{ color: #{LINK_HEX}; }}
img {{ max-width: 100%; }}
table {{ border-collapse: collapse; width: 100%; margin: 4pt 0 10pt;
        font-size: 9pt; page-break-inside: avoid; }}
th {{ background: #{ACCENT_HEX}; color: #fff; text-align: left; }}
th, td {{ border: 0.75pt solid #b9c4be; padding: 3.5pt 5pt; vertical-align: top; }}
tr:nth-child(odd) td {{ background: #{ZEBRA_HEX}; }}
code {{ font-family: Menlo, Consolas, monospace; font-size: 9pt;
       background: #eef1ef; padding: 0 2pt; border-radius: 2pt; }}
pre {{ font-family: Menlo, Consolas, monospace; font-size: 9pt;
      background: #eef1ef; padding: 6pt; border-radius: 3pt;
      white-space: pre-wrap; }}
"""


def emit_pdf(md_text: str, base_dir: str, out_path: str) -> None:
    from playwright.sync_api import sync_playwright

    body = markdown_to_html_body(md_text, base_dir)
    page_html = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(page_html, wait_until="load")
        page.pdf(
            path=out_path,
            format="A4",
            margin={"top": "18mm", "bottom": "18mm", "left": "16mm", "right": "16mm"},
            print_background=True,
        )
        browser.close()


# ---------------------------------------------------------------- main

def main() -> int:
    parser = argparse.ArgumentParser(description="Convert CRO review markdown to docx/pdf")
    parser.add_argument("input", help="Path to the markdown report")
    parser.add_argument("--format", "-f", required=True, choices=["docx", "pdf"])
    parser.add_argument("--output", "-o", help="Output path (default: input path with new extension)")
    args = parser.parse_args()

    src = os.path.abspath(args.input)
    if not os.path.isfile(src):
        print(f"Error: input file not found: {src}")
        return 1
    out = os.path.abspath(args.output) if args.output else re.sub(r"\.md$", "", src) + f".{args.format}"

    with open(src, encoding="utf-8") as f:
        md_text = f.read()
    base_dir = os.path.dirname(src)

    if args.format == "docx":
        emit_docx(md_text, base_dir, out)
    else:
        emit_pdf(md_text, base_dir, out)
    print(out)
    return 0


if __name__ == "__main__":
    ensure_venv()
    sys.exit(main())
