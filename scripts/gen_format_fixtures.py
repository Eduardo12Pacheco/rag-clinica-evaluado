"""Generate the deterministic multi-format parser fixtures (T4, S5).

The three PDFs, the HTML page and the DOCX file are built from the committed
Markdown knowledge-base documents. ``--check`` regenerates them in a temporary
directory and compares the *extracted text* (byte equality is not required
across reportlab/python-docx versions).
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DATA = ROOT / "src" / "clinic_rag" / "sample_data"
FORMATS = SAMPLE_DATA / "formats"

FIXED_TIME = datetime(2026, 11, 22, 0, 0, 0, tzinfo=UTC)


@dataclass(frozen=True)
class Section:
    heading: str
    paragraphs: list[str]


@dataclass(frozen=True)
class Markdown:
    title: str
    intro: str
    sections: list[Section]


def _strip_front_matter(text: str) -> str:
    return re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S).strip()


def parse_markdown(path: Path) -> Markdown:
    """Parse the small Markdown subset used by the bundled KB documents."""
    body = _strip_front_matter(path.read_text(encoding="utf-8"))
    title = ""
    intro_lines: list[str] = []
    sections: list[Section] = []
    current: Section | None = None
    for raw_block in re.split(r"\n{2,}", body):
        block = raw_block.strip()
        if not block:
            continue
        if block.startswith("# "):
            title = block[2:].strip()
        elif block.startswith("## "):
            if current is not None:
                sections.append(current)
            current = Section(heading=block[3:].strip(), paragraphs=[])
        elif block.startswith("### "):
            if current is not None:
                sections.append(current)
            current = Section(heading=block[4:].strip(), paragraphs=[])
        elif current is None:
            intro_lines.append(block)
        else:
            current.paragraphs.append(block)
    if current is not None:
        sections.append(current)
    return Markdown(title=title, intro="\n\n".join(intro_lines), sections=sections)


def _plain(paragraph: str) -> str:
    text = re.sub(r"[*_`]", "", paragraph)
    text = re.sub(r"^#+\s*", "", text)
    return text.replace("|", " ").strip()


def _plain_paragraphs(md: Markdown) -> list[tuple[str, bool]]:
    """Return (text, is_heading) pairs for flat renderers such as PDF."""
    items: list[tuple[str, bool]] = [(md.title, True)]
    if md.intro:
        items.append((_plain(md.intro), False))
    for section in md.sections:
        items.append((section.heading, True))
        items.extend((_plain(p), False) for p in section.paragraphs)
    return items


def render_pdf(source: Path, target: Path) -> None:
    md = parse_markdown(source)
    margin = 56
    page_width, page_height = A4
    usable = page_width - 2 * margin
    line_height = 15
    pdf = canvas.Canvas(str(target), pagesize=A4, invariant=1, pageCompression=1)
    pdf.setTitle(md.title)
    pdf.setAuthor("Clínica Dental Ceibo")
    pdf.setSubject("Clínica ficticia con datos sintéticos — demostración de portafolio.")
    pdf.setCreator("clinic-rag gen_format_fixtures.py")
    pdf.setKeywords("clinic-rag, fixture, synthetic")
    y = page_height - margin

    def emit(text: str, heading: bool) -> None:
        nonlocal y
        font = "Helvetica-Bold" if heading else "Helvetica"
        size = 13 if heading else 10
        words = text.split()
        line = ""
        wrapped: list[str] = []
        for word in words:
            candidate = f"{line} {word}".strip()
            if stringWidth(candidate, font, size) <= usable or not line:
                line = candidate
            else:
                wrapped.append(line)
                line = word
        if line:
            wrapped.append(line)
        for wrapped_line in wrapped:
            if y < margin:
                pdf.showPage()
                y = page_height - margin
            pdf.setFont(font, size)
            pdf.drawString(margin, y, wrapped_line)
            y -= line_height
        y -= 4

    for text, heading in _plain_paragraphs(md):
        emit(text, heading)
    pdf.save()


def _html_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def render_html(source: Path, target: Path) -> None:
    md = parse_markdown(source)
    parts = [
        "<!doctype html>",
        '<html lang="es">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_html_escape(md.title)}</title>",
        '<meta name="classification" content="public">',
        '<meta name="doc-id" content="informacion-sedes">',
        "<style>body { font-family: sans-serif; } .hidden { display: none; }</style>",
        "</head>",
        "<body>",
        "<nav><ul>",
    ]
    for section in md.sections:
        anchor = re.sub(r"[^a-z0-9]+", "-", section.heading.lower()).strip("-")
        parts.append(f'<li><a href="#{anchor}">{_html_escape(section.heading)}</a></li>')
    parts.extend(
        [
            "</ul></nav>",
            f"<h1>{_html_escape(md.title)}</h1>",
        ]
    )
    if md.intro:
        parts.append(f"<p>{_html_escape(_plain(md.intro))}</p>")
    for section in md.sections:
        anchor = re.sub(r"[^a-z0-9]+", "-", section.heading.lower()).strip("-")
        parts.append(f'<h2 id="{anchor}">{_html_escape(section.heading)}</h2>')
        for paragraph in section.paragraphs:
            parts.append(f"<p>{_html_escape(_plain(paragraph))}</p>")
    parts.extend(
        [
            "<table>",
            "<tr><th>Documento</th><th>Clasificación</th></tr>",
            f"<tr><td>{_html_escape(md.title)}</td><td>Público</td></tr>",
            "</table>",
            "<script>alert(1)</script>",
            '<div class="hidden"><style>.hidden{display:none}</style></div>',
            "</body>",
            "</html>",
        ]
    )
    target.write_text("\n".join(parts) + "\n", encoding="utf-8")


def render_docx(source: Path, target: Path) -> None:
    md = parse_markdown(source)
    document = Document()
    document.core_properties.title = md.title
    document.core_properties.author = "Clínica Dental Ceibo"
    document.core_properties.subject = "Clínica ficticia con datos sintéticos"
    document.core_properties.created = FIXED_TIME
    document.core_properties.modified = FIXED_TIME
    document.core_properties.last_modified_by = "clinic-rag"
    document.add_heading(md.title, level=1)
    if md.intro:
        document.add_paragraph(_plain(md.intro))
    for section in md.sections:
        document.add_heading(section.heading, level=2)
        for paragraph in section.paragraphs:
            document.add_paragraph(_plain(paragraph))
    document.add_paragraph("Secciones incluidas en este documento:")
    for section in md.sections:
        document.add_paragraph(section.heading, style="List Bullet")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Documento"
    table.cell(0, 1).text = "Clasificación"
    table.cell(1, 0).text = md.title
    table.cell(1, 1).text = "Público"
    document.save(str(target))


def extract_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_html(path: Path) -> str:
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def extract_docx(path: Path) -> str:
    document = Document(str(path))
    chunks = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            chunks.extend(cell.text for cell in row.cells)
    return "\n".join(chunks)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class Fixture:
    source: Path
    target: str
    render: Callable[[Path, Path], None]
    extract: Callable[[Path], str]


FIXTURES = (
    Fixture(
        SAMPLE_DATA / "kb" / "servicios-y-precios.md",
        "lista-de-precios.pdf",
        render_pdf,
        extract_pdf,
    ),
    Fixture(
        SAMPLE_DATA / "kb" / "seguros-y-pagos.md",
        "guia-de-seguros.pdf",
        render_pdf,
        extract_pdf,
    ),
    Fixture(
        SAMPLE_DATA / "kb" / "cuidados-post-extraccion.md",
        "cuidados-post-extraccion.pdf",
        render_pdf,
        extract_pdf,
    ),
    Fixture(
        SAMPLE_DATA / "kb" / "horarios-y-sedes.md",
        "informacion-sedes.html",
        render_html,
        extract_html,
    ),
    Fixture(
        SAMPLE_DATA / "kb" / "ortodoncia-faq.md",
        "valoracion-ortodoncia.docx",
        render_docx,
        extract_docx,
    ),
)


def generate(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for fixture in FIXTURES:
        target = out_dir / fixture.target
        fixture.render(fixture.source, target)
        written.append(target)
    return written


def check() -> int:
    failures = 0
    with tempfile.TemporaryDirectory(prefix="clinic-rag-formats-") as tmp:
        generated = generate(Path(tmp))
        for fixture, candidate in zip(FIXTURES, generated, strict=True):
            committed = FORMATS / fixture.target
            if not committed.exists():
                print(f"MISSING {committed}")
                failures += 1
                continue
            expected = normalize(fixture.extract(committed))
            actual = normalize(fixture.extract(candidate))
            if expected != actual:
                print(f"DRIFT {fixture.target}")
                failures += 1
            else:
                print(f"OK {fixture.target}")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify committed fixtures")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    for path in generate(FORMATS):
        print(path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
