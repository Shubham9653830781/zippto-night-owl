"""Build report/REPORT.pdf from report/REPORT.md (markdown -> HTML -> PDF with headless Chrome).

Relative links become full GitHub links so they work inside the PDF. The CFO memo gets a page of its own (page 2).
Usage: python src/build_report_pdf.py   (needs Google Chrome or Chromium on PATH)
"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/Shubham9653830781/zippto-night-owl/blob/main/"

CSS = """
@page { size: A4; margin: 15mm 15mm 16mm 15mm;
        @bottom-right { content: counter(page); font: 8pt Inter, sans-serif; color: #888; } }
body { font-family: Inter, 'DejaVu Sans', sans-serif; font-size: 9.6pt; line-height: 1.42; color: #1d1f23; }
h1 { font-size: 17pt; margin: 0 0 4pt; line-height: 1.2; }
h2 { font-size: 13pt; margin: 14pt 0 5pt; padding-bottom: 3pt; border-bottom: 1.5px solid #257de0; break-after: avoid; }
h3 { font-size: 10.6pt; margin: 10pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
p { margin: 4pt 0; }
ul, ol { margin: 3pt 0 4pt; padding-left: 16pt; }
li { margin: 1.5pt 0; }
a { color: #1a64b8; text-decoration: none; }
code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.4pt; background: #f2f4f7; padding: 0 2pt; border-radius: 2pt; }
pre { background: #f2f4f7; padding: 6pt 8pt; border-radius: 4pt; font-size: 8.4pt; }
pre code { background: none; padding: 0; }
blockquote { margin: 6pt 0; padding: 4pt 9pt; border-left: 3px solid #257de0; background: #f1f6fd; color: #333; }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 7pt; font-size: 8.1pt; break-inside: auto; }
th { background: #eef1f5; text-align: left; font-weight: 600; }
th, td { border: 0.6px solid #cfd5dd; padding: 2.6pt 4.5pt; vertical-align: top; }
tr { break-inside: avoid; }
img { display: block; max-width: 100%; max-height: 82mm; margin: 6pt auto; break-inside: avoid; }
hr { border: 0; margin: 0; }
hr.memo-end { break-after: page; }
.front { break-after: page; }
.memo { font-size: 10pt; line-height: 1.4; }
.memo p, .memo li { margin: 2.6pt 0; }
.memo h2 { margin-top: 8pt; }
"""


LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s")


def github_style_lists(text: str) -> str:
    """GitHub accepts a list straight after a line of text and 2-space nesting; python-markdown needs
    a blank line before the list and 4-space nesting. Adjust so the PDF matches the GitHub page."""
    out, prev_is_item = [], False
    for line in text.split("\n"):
        m = LIST_ITEM.match(line)
        if m:
            if out and out[-1].strip() and not prev_is_item:
                out.append("")
            indent = len(m.group(1))
            line = " " * (indent * 2) + line.lstrip() if indent else line
        prev_is_item = bool(m) or (prev_is_item and line.startswith("   ") and line.strip() != "")
        out.append(line)
    return "\n".join(out)


def build():
    md_text = github_style_lists((ROOT / "report" / "REPORT.md").read_text())
    html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "sane_lists"])

    # relative repo links -> GitHub links (keep images local)
    def fix_link(m):
        href = m.group(1)
        if href.startswith(("http", "#", "mailto:")):
            return m.group(0)
        target = (ROOT / "report" / href).resolve().relative_to(ROOT)
        return f'href="{REPO_URL}{target.as_posix()}"'
    html = re.sub(r'href="([^"]+)"', fix_link, html)
    html = re.sub(r'src="([^"]+)"',
                  lambda m: f'src="{(ROOT / "report" / m.group(1)).resolve().as_uri()}"', html)

    # wrap title + contents + memo; page break after the memo
    first, second = html.split("<hr />", 2)[:2], html.split("<hr />", 2)[2]
    html = (f'<div class="front">{first[0]}</div><div class="memo">{first[1]}</div>'
            f'<hr class="memo-end" />{second}')
    page = f"<!doctype html><html><head><meta charset='utf-8'><title>Zippto Night Owl report</title><style>{CSS}</style></head><body>{html}</body></html>"

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "report.html"
        src.write_text(page)
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        out = ROOT / "report" / "REPORT.pdf"
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={out}", src.as_uri()], check=True, capture_output=True)
    print("wrote", out)


if __name__ == "__main__":
    build()
