# Builds the editable Word report from docs/report/technical_report.md
#
# python scripts/build_report.py          # writes docs/technical_report.docx
# python scripts/build_report.py --pdf    # also writes docs/technical_report.pdf (needs LibreOffice)
#
# Edit the .docx in Word (or edit the .md and rebuild). Placeholders are marked TODO and highlighted yellow.

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SRC = DOCS / "report" / "technical_report.md"
DOCX = DOCS / "technical_report.docx"


# adds table borders and highlights the TODO placeholders (pandoc's default tables have no borders)
def polish(path: Path) -> None:
    from docx import Document
    from docx.enum.text import WD_COLOR_INDEX
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    doc = Document(str(path))
    for table in doc.tables:
        props = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:color"), "999999")
            borders.append(el)
        props.append(borders)
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(9)

    def mark(paragraphs):
        for p in paragraphs:
            for r in p.runs:
                if "TODO" in r.text:
                    r.font.highlight_color = WD_COLOR_INDEX.YELLOW

    mark(doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                mark(cell.paragraphs)
    doc.save(str(path))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", action="store_true", help="also convert the .docx to PDF with LibreOffice")
    args = parser.parse_args()

    subprocess.run(["pandoc", str(SRC), "-o", str(DOCX), "--resource-path", str(DOCS)], check=True)
    try:
        polish(DOCX)
    except ImportError:
        print("python-docx not installed: tables have no borders and TODOs are not highlighted (pip install python-docx)")
    print(f"wrote {DOCX}")

    if args.pdf:
        soffice = shutil.which("soffice") or "/usr/local/bin/soffice"
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(DOCS), str(DOCX)],
                       check=True, capture_output=True)
        print(f"wrote {DOCS / 'technical_report.pdf'}")


if __name__ == "__main__":
    main()
