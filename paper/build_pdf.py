"""Build paper.pdf from paper.md.

Markdown -> HTML with the Python ``markdown`` package and a small print stylesheet, then HTML -> PDF with a headless
Chromium (``--print-to-pdf``). If Chromium is not found or fails, LibreOffice (``soffice --headless``) is tried.

Usage (from the repository root):

    python paper/build_pdf.py [--md paper/paper.md] [--html paper/paper.html] [--pdf paper/paper.pdf]

The HTML file is a build product: move it out of the repository after the build (it is not kept under version
control). No absolute paths are written in this script; the browser is looked up on PATH (``chromium``,
``chromium-browser``, ``google-chrome``) or taken from the environment variable ``CHROMIUM``.
"""

from __future__ import annotations

import argparse
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

CSS = """
@page { size: A4; margin: 20mm 19mm 20mm 19mm;
        @bottom-center { content: counter(page) " / " counter(pages); font-family: serif; font-size: 9pt; } }
html { font-size: 10.5pt; }
body { font-family: "Liberation Serif", "Noto Serif", "DejaVu Serif", serif; line-height: 1.32; color: #111;
       background: #fff; max-width: none; margin: 0; text-align: justify; hyphens: auto; }
h1 { font-size: 16pt; line-height: 1.25; text-align: left; margin: 0 0 8pt 0; }
h2 { font-size: 13pt; margin: 16pt 0 6pt 0; break-after: avoid; text-align: left; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt 0; break-after: avoid; text-align: left; }
p { margin: 0 0 6pt 0; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 6pt 0; padding-left: 18pt; }
li { margin-bottom: 2pt; }
code { font-family: "Liberation Mono", "DejaVu Sans Mono", monospace; font-size: 8.6pt; word-break: break-all; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt 0; font-size: 9pt; line-height: 1.25;
        text-align: left; break-inside: auto; }
th, td { border-top: 0.5pt solid #999; border-bottom: 0.5pt solid #999; padding: 2.5pt 4pt; vertical-align: top; }
th { background: #eee; }
tr { break-inside: avoid; }
hr { border: 0; border-top: 0.5pt solid #999; margin: 10pt 0; }
.footnote { font-size: 9pt; }
section.refs { font-size: 9pt; line-height: 1.25; }
section.refs li { margin-bottom: 1pt; }
section.refs p { margin-bottom: 3pt; }
img { max-width: 100%; display: block; margin: 4pt auto; }
section.appendix table { font-size: 7pt; line-height: 1.15; }
section.appendix th, section.appendix td { padding: 1.5pt 3pt; }
section.appendix code { font-size: 7pt; }
"""


def find_browser() -> str | None:
    """Return a Chromium-like executable, from $CHROMIUM or PATH, or None."""
    env = os.environ.get("CHROMIUM")
    if env:
        return env
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        path = shutil.which(name)
        if path:
            return path
    return None


def to_html(md_text: str, title: str) -> str:
    """Convert the paper's Markdown into a standalone HTML page with the print stylesheet."""
    body = markdown.markdown(md_text, extensions=["tables", "footnotes", "sane_lists"], output_format="html5")
    # Keep thin-spaced thousands ("7 280") on one line.
    body = re.sub(r"(?<=\d) (?=\d{3}\b)", "\u00a0", body)
    # Smaller type for references and appendices (the appendices section is nested inside the references one).
    for marker, cls in (("<h2>References", "refs"), ("<h2>12. Appendices", "appendix")):
        if marker not in body:
            raise SystemExit(f"section heading not found: {marker}")
        head, tail = body.split(marker, 1)
        body = head + f'<section class="{cls}">' + marker + tail + "</section>"
    return (
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{title}</title><style>{CSS}</style></head><body>\n{body}\n</body></html>\n"
    )


def build(md_path: Path, html_path: Path, pdf_path: Path) -> None:
    """Write the HTML and the PDF; raise on any failure (no silent fallback beyond the declared LibreOffice try)."""
    md_text = md_path.read_text(encoding="utf-8")
    first = md_text.splitlines()[0].lstrip("# ").strip()
    html_path.write_text(to_html(md_text, first), encoding="utf-8")
    browser = find_browser()
    errors = []
    if browser:
        cmd = [browser, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
               f"--print-to-pdf={pdf_path.resolve()}", html_path.resolve().as_uri()]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode == 0 and pdf_path.exists() and pdf_path.stat().st_size > 0:
            print(f"PDF written with {browser}: {pdf_path}")
            return
        errors.append(f"chromium exit {res.returncode}: {res.stderr[-500:]}")
    soffice = shutil.which("soffice")
    if soffice:
        res = subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(pdf_path.parent),
                              str(html_path)], capture_output=True, text=True, timeout=300)
        produced = pdf_path.parent / (html_path.stem + ".pdf")
        if res.returncode == 0 and produced.exists():
            if produced != pdf_path:
                produced.replace(pdf_path)
            print(f"PDF written with soffice: {pdf_path}")
            return
        errors.append(f"soffice exit {res.returncode}: {res.stderr[-500:]}")
    raise SystemExit("PDF build failed: " + (" | ".join(errors) or "no Chromium and no soffice found"))


def main() -> None:
    """Parse arguments and build."""
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--md", type=Path, default=here / "paper.md")
    ap.add_argument("--html", type=Path, default=here / "paper.html")
    ap.add_argument("--pdf", type=Path, default=here / "paper.pdf")
    args = ap.parse_args()
    if not args.md.exists():
        sys.exit(f"missing input: {args.md}")
    build(args.md, args.html, args.pdf)


if __name__ == "__main__":
    main()
