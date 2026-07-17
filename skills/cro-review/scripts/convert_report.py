#!/usr/bin/env python3
"""
Convert a CRO review markdown report to docx or pdf.

Usage:
    python3 convert_report.py REPORT.md --format docx
    python3 convert_report.py REPORT.md --format pdf [--output OUT_PATH]

Dependencies are self-contained: on first run the script creates a venv next
to itself (scripts/venv) with python-docx and playwright, then re-executes
inside it. PDF rendering uses headless Chromium (shared ms-playwright cache).
"""

from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import sys

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_PY = os.path.join(SCRIPTS_DIR, "venv", "bin", "python")

ACCENT_HEX = "1F4E3D"  # deep green
ZEBRA_HEX = "F2F5F3"


def ensure_venv() -> None:
    """Re-exec inside the skill-local venv, bootstrapping it on first run."""
    # Compare unresolved paths: venv pythons are symlinks to the base
    # interpreter, so realpath() would falsely report "already in venv"
    if os.path.abspath(sys.executable) == VENV_PY or sys.prefix == os.path.dirname(os.path.dirname(VENV_PY)):
        return
    if not os.path.exists(VENV_PY):
        print("First run: creating venv and installing python-docx + playwright...")
        venv_dir = os.path.dirname(os.path.dirname(VENV_PY))
        subprocess.check_call([sys.executable, "-m", "venv", venv_dir])
        subprocess.check_call([VENV_PY, "-m", "pip", "-q", "install", "python-docx", "playwright"])
        # No-op if the matching Chromium build is already in the shared cache
        subprocess.check_call([VENV_PY, "-m", "playwright", "install", "chromium"])
    os.execv(VENV_PY, [VENV_PY, os.path.abspath(__file__)] + sys.argv[1:])


# ---------------------------------------------------------------- parsing

INLINE = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")
TABLE_SEP = re.compile(r"\|[\s\-:|]+\|")


def parse_blocks(text: str) -> list[tuple]:
    """Markdown -> [(kind, payload)]; kinds: title, meta, h1..h3, bullet,
    bullet2, number, table (list of row-cell-lists), para."""
    blocks: list[tuple] = []
    lines = text.splitlines()
    i = 0
    title_seen = False
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped == "---":
            i += 1
            continue
        if stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                if not TABLE_SEP.fullmatch(row):
                    rows.append([c.strip() for c in row.strip("|").split("|")])
                i += 1
            blocks.append(("table", rows))
            continue
        if stripped.startswith("# ") and not title_seen:
            blocks.append(("title", stripped[2:]))
            title_seen = True
            i += 1
            while i < len(lines) and lines[i].strip().startswith("**"):
                blocks.append(("meta", lines[i].strip()))
                i += 1
            continue
        for prefix, kind in (("# ", "h1"), ("## ", "h1"), ("### ", "h2"), ("#### ", "h3")):
            if stripped.startswith(prefix):
                blocks.append((kind, stripped[len(prefix):]))
                break
        else:
            m = re.match(r"^(\s*)- (.*)$", lines[i])
            if m:
                blocks.append(("bullet2" if m.group(1) else "bullet", m.group(2)))
            elif re.match(r"^\d+\.\s+", stripped):
                blocks.append(("number", re.sub(r"^\d+\.\s+", "", stripped)))
            else:
                blocks.append(("para", stripped))
        i += 1
    return blocks


# ---------------------------------------------------------------- docx

def emit_docx(blocks: list[tuple], out_path: str) -> None:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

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

    def add_runs(par, text):
        for part in INLINE.split(text):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**"):
                par.add_run(part[2:-2]).bold = True
            elif part.startswith("*") and part.endswith("*") and len(part) > 2:
                par.add_run(part[1:-1]).italic = True
            elif part.startswith("`") and part.endswith("`"):
                r = par.add_run(part[1:-1])
                r.font.name = "Consolas"
                r.font.size = Pt(9.5)
            else:
                par.add_run(part)

    def shade(cell, fill):
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), fill)
        cell._tc.get_or_add_tcPr().append(shd)

    for kind, payload in blocks:
        if kind == "title":
            doc.add_paragraph(payload, style="Title")
        elif kind == "meta":
            p = doc.add_paragraph()
            add_runs(p, payload)
            for r in p.runs:
                r.font.size = Pt(10)
                r.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
            p.paragraph_format.space_after = Pt(2)
        elif kind in ("h1", "h2", "h3"):
            doc.add_paragraph(payload, style=f"Heading {kind[1]}")
        elif kind in ("bullet", "bullet2"):
            p = doc.add_paragraph(style="List Bullet" if kind == "bullet" else "List Bullet 2")
            add_runs(p, payload)
            p.paragraph_format.space_after = Pt(3)
        elif kind == "number":
            p = doc.add_paragraph(style="List Number")
            add_runs(p, payload)
            p.paragraph_format.space_after = Pt(3)
        elif kind == "table":
            ncols = max(len(r) for r in payload)
            table = doc.add_table(rows=len(payload), cols=ncols)
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.LEFT
            for ri, row in enumerate(payload):
                for ci in range(ncols):
                    cell = table.cell(ri, ci)
                    par = cell.paragraphs[0]
                    par.paragraph_format.space_after = Pt(2)
                    add_runs(par, row[ci] if ci < len(row) else "")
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
        else:
            p = doc.add_paragraph()
            add_runs(p, payload)
    doc.save(out_path)


# ---------------------------------------------------------------- pdf

def inline_html(text: str) -> str:
    out = []
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            out.append(f"<strong>{html.escape(part[2:-2])}</strong>")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(f"<em>{html.escape(part[1:-1])}</em>")
        elif part.startswith("`") and part.endswith("`"):
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
        else:
            out.append(html.escape(part))
    return "".join(out)


CSS = f"""
body {{ font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif;
       font-size: 10.5pt; line-height: 1.45; color: #222; }}
h1.title {{ font-size: 24pt; color: #{ACCENT_HEX}; margin: 0 0 4pt; }}
p.meta {{ color: #595959; font-size: 9.5pt; margin: 0 0 2pt; }}
h2 {{ font-size: 15pt; color: #{ACCENT_HEX}; margin: 18pt 0 5pt;
     border-bottom: 1.5pt solid #{ACCENT_HEX}; padding-bottom: 2pt;
     page-break-after: avoid; }}
h3 {{ font-size: 12pt; color: #{ACCENT_HEX}; margin: 12pt 0 4pt; page-break-after: avoid; }}
h4 {{ font-size: 10.5pt; color: #{ACCENT_HEX}; margin: 9pt 0 3pt; page-break-after: avoid; }}
p, li {{ margin: 0 0 5pt; }}
ul, ol {{ margin: 0 0 6pt; padding-left: 18pt; }}
table {{ border-collapse: collapse; width: 100%; margin: 4pt 0 10pt;
        font-size: 9pt; page-break-inside: avoid; }}
th {{ background: #{ACCENT_HEX}; color: #fff; text-align: left; }}
th, td {{ border: 0.75pt solid #b9c4be; padding: 3.5pt 5pt; vertical-align: top; }}
tr:nth-child(odd) td {{ background: #{ZEBRA_HEX}; }}
code {{ font-family: Menlo, Consolas, monospace; font-size: 9pt;
       background: #eef1ef; padding: 0 2pt; border-radius: 2pt; }}
"""


def emit_pdf(blocks: list[tuple], out_path: str) -> None:
    from playwright.sync_api import sync_playwright

    body: list[str] = []
    list_open = None  # None | "ul" | "ol"

    def close_list():
        nonlocal list_open
        if list_open:
            body.append(f"</{list_open}>")
            list_open = None

    for kind, payload in blocks:
        if kind in ("bullet", "bullet2", "number"):
            want = "ol" if kind == "number" else "ul"
            if list_open != want:
                close_list()
                body.append(f"<{want}>")
                list_open = want
            body.append(f"<li>{inline_html(payload)}</li>")
            continue
        close_list()
        if kind == "title":
            body.append(f"<h1 class='title'>{inline_html(payload)}</h1>")
        elif kind == "meta":
            body.append(f"<p class='meta'>{inline_html(payload)}</p>")
        elif kind == "h1":
            body.append(f"<h2>{inline_html(payload)}</h2>")
        elif kind == "h2":
            body.append(f"<h3>{inline_html(payload)}</h3>")
        elif kind == "h3":
            body.append(f"<h4>{inline_html(payload)}</h4>")
        elif kind == "table":
            rows_html = []
            for ri, row in enumerate(payload):
                tag = "th" if ri == 0 else "td"
                cells = "".join(f"<{tag}>{inline_html(c)}</{tag}>" for c in row)
                rows_html.append(f"<tr>{cells}</tr>")
            body.append("<table>" + "".join(rows_html) + "</table>")
        else:
            body.append(f"<p>{inline_html(payload)}</p>")
    close_list()

    page_html = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(body)}</body></html>"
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
        blocks = parse_blocks(f.read())

    if args.format == "docx":
        emit_docx(blocks, out)
    else:
        emit_pdf(blocks, out)
    print(out)
    return 0


if __name__ == "__main__":
    ensure_venv()
    sys.exit(main())
