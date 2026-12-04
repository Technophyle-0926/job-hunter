# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Reads a resume file into lines with layout hints (font size, bold, indent, bullet). No AI.

Supports PDF (text-based), Word .docx, .txt and .md.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

BULLETS = "•●▪■◦‣∙·–—-*➢►▶✓✔❖◆◇○□➤⁃"
BULLET_RE = re.compile(rf"^\s*([{re.escape(BULLETS)}]|o(?=\s)|\d{{1,2}}[.)](?=\s))\s+")


class ExtractError(Exception):
    pass


@dataclass
class Line:
    text: str
    size: float = 10.0
    bold: bool = False
    x0: float = 0.0
    x1: float = 0.0
    full: bool = False         # reaches the right margin, so the next line may be its continuation
    text_x0: float = 0.0     # where the text starts after a bullet glyph (for wrapped-line joining)
    bullet: bool = False
    page: int = 0
    heading_hint: bool = False   # markdown '#', Word heading style
    wraps: bool = True           # False when each line is already a full paragraph (Word)
    extra: dict = field(default_factory=dict)


def _strip_bullet(text: str) -> tuple[str, bool]:
    m = BULLET_RE.match(text)
    if m and len(text) > m.end():
        return text[m.end():].strip(), True
    return text.strip(), False


# ------------------------------------------------------------------ PDF
def _lines_from_words(words: list[dict], page_no: int, dots: list[tuple[float, float, float]] | None = None) -> list[Line]:
    """dots: small drawn shapes (x1, top, bottom) such as list bullets drawn by browsers."""
    words = sorted(words, key=lambda w: (round(w["top"] / 3), w["x0"]))
    rows: list[list[dict]] = []
    for w in words:
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= 3:
            rows[-1].append(w)
        else:
            rows.append([w])
    out = []
    for row in rows:
        row.sort(key=lambda w: w["x0"])
        # Letter-spaced headings ("C O N T A C T") come out as one word per letter: rejoin them,
        # keeping a space where the gap is clearly wider (between words).
        single_gaps = [b_["x0"] - a_["x1"] for a_, b_ in zip(row, row[1:]) if len(a_["text"]) == 1 and len(b_["text"]) == 1]
        letter_gap = min(single_gaps) if len(single_gaps) >= 2 else None
        parts, prev = [], None
        for w in row:
            if prev is not None:
                gap = w["x0"] - prev["x1"]
                if letter_gap is not None and len(prev["text"]) == 1 and len(w["text"]) == 1 and gap <= letter_gap * 1.6 + 0.5:
                    pass
                elif gap > max(6, 0.7 * w["size"]) and not (letter_gap is not None and len(w["text"]) == 1 and gap < 3 * w["size"]):
                    parts.append("\t")
                else:
                    parts.append(" ")
            parts.append(w["text"])
            prev = w
        raw = "".join(parts).strip()
        if not raw:
            continue
        sizes = [w["size"] for w in row]
        bold_chars = sum(len(w["text"]) for w in row if re.search(r"bold|black|heavy|semibold|demi", w.get("fontname", ""), re.I))
        total = sum(len(w["text"]) for w in row) or 1
        text, is_bullet = _strip_bullet(raw)
        text_x0 = row[1]["x0"] if is_bullet and len(row) > 1 else row[0]["x0"]
        out.append(Line(text=text, size=round(statistics.median(sizes), 1), bold=bold_chars / total > 0.6,
                        x0=row[0]["x0"], x1=row[-1]["x1"], text_x0=text_x0, bullet=is_bullet, page=page_no,
                        extra={"top": min(w["top"] for w in row)}))
    if out:
        right = max(l.x1 for l in out)
        for l in out:
            l.extra["right"] = right
        # Browsers draw list bullets as shapes, not text: a small dot just left of a line marks a bullet.
        if dots and not any(l.bullet for l in out):
            for l in out:
                h = l.size
                lt = l.extra.get("top", 0)
                if any(x1 <= l.x0 + 1 and l.x0 - x1 < 3 * h and lt - h * 0.3 <= (t + b_) / 2 <= lt + h * 1.2
                       for x1, t, b_ in dots):
                    l.bullet = True
                    l.text_x0 = l.x0
                    l.extra["shape_bullet"] = True
        # No bullet characters or shapes: lines indented a little from the main text column are bullets.
        if not any(l.bullet for l in out):
            body = [round(l.x0) for l in out if len(l.text) > 25]
            if body:
                base = min(body)
                for l in out:
                    if base + 4 <= l.x0 <= base + 25:
                        l.bullet = True
                        l.text_x0 = l.x0
                        l.extra["indent_bullet"] = True
    return out


def _column_split(words: list[dict], width: float, height: float) -> float | None:
    """Finds a vertical gutter that splits a two-column layout (sidebar resumes).
    The top of the page is ignored because a name or title often runs across both columns."""
    body = [w for w in words if w["top"] > height * 0.12]
    if len(body) < 40:
        return None
    cands = []
    for x in range(int(width * 0.2), int(width * 0.8), 3):
        # a real gutter is an empty band at least ~10pt wide, not a gap between two words
        crossing = sum(1 for w in body if w["x0"] < x + 5 and w["x1"] > x - 5)
        left = sum(1 for w in body if w["x1"] <= x)
        right = sum(1 for w in body if w["x0"] >= x)
        # both sides must hold real text, not just a right-aligned dates column
        if crossing <= 2 and min(left, right) > max(15, 0.15 * len(body)):
            cands.append(x)
    if not cands:
        return None
    x = statistics.median(cands)
    tops_left = {round(w["top"]) for w in body if w["x1"] <= x}
    tops_right = {round(w["top"]) for w in body if w["x0"] >= x}
    both = sum(1 for t in tops_left if any(abs(t - u) <= 8 for u in tops_right))
    return x if both >= 0.3 * min(len(tops_left), len(tops_right)) else None


def from_pdf(path: Path) -> list[Line]:
    import pdfplumber

    lines: list[Line] = []
    with pdfplumber.open(str(path)) as doc:
        for i, page in enumerate(doc.pages):
            words = page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False, x_tolerance=1.5,
                                       y_tolerance=2)
            dots = [(o["x1"], o["top"], o["bottom"]) for o in (page.curves + page.rects)
                    if 1 <= o["x1"] - o["x0"] <= 7 and 1 <= o["bottom"] - o["top"] <= 7]
            split = _column_split(words, page.width, page.height)
            if split:
                # Header = everything above the point where both columns have text side by side
                body = [w for w in words if w["top"] > page.height * 0.12]
                lt = sorted(w["top"] for w in body if w["x1"] <= split)
                rt = sorted(w["top"] for w in body if w["x0"] >= split)
                start = max(lt[0], rt[0]) if lt and rt else 0
                head = [w for w in words if w["top"] < start - 1 or (split - 0.5 > w["x0"] and w["x1"] > split + 0.5)]
                rest = [w for w in words if w not in head]
                lines += _lines_from_words(head, i)
                left = [w for w in rest if w["x1"] <= split]
                right = [w for w in rest if w["x0"] >= split]
                # the wider column is the main one; put the sidebar after it
                main, side = (right, left) if sum(w["x1"] - w["x0"] for w in right) > sum(w["x1"] - w["x0"] for w in left) else (left, right)
                lines += _lines_from_words(main, i, dots) + _lines_from_words(side, i, dots)
            else:
                lines += _lines_from_words(words, i, dots)
    if sum(len(l.text) for l in lines) < 80:
        raise ExtractError("This PDF has almost no text: it's probably a scanned image. "
                           "Export it again as a text PDF (Word: File → Save as PDF), or save it as .docx or .txt "
                           "and convert that.")
    return lines


# ------------------------------------------------------------------ Word
def from_docx(path: Path) -> list[Line]:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(str(path))
    base = 11.0
    lines: list[Line] = []

    def para(p: Paragraph):
        raw = p.text.replace(" ", " ")
        for part in raw.split("\n"):
            if not part.strip():
                continue
            style = (p.style.name if p.style is not None else "") or ""
            numbered = p._p.pPr is not None and p._p.pPr.numPr is not None
            runs = [r for r in p.runs if r.text.strip()]
            bold = bool(runs) and all(r.bold or (r.style is not None and r.style.font.bold) for r in runs)
            sizes = [r.font.size.pt for r in runs if r.font.size]
            size = max(sizes) if sizes else (p.style.font.size.pt if p.style is not None and p.style.font.size else base)
            text, is_b = _strip_bullet(part)
            lines.append(Line(text=text, size=size, bold=bold or style.lower().startswith(("heading", "title")),
                              bullet=is_b or numbered or "list" in style.lower(),
                              heading_hint=style.lower().startswith("heading"), wraps=False))

    for block in d.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para(Paragraph(block, d))
        elif tag == "tbl":
            for row in Table(block, d).rows:
                seen = set()
                for cell in row.cells:
                    if id(cell._tc) in seen:
                        continue
                    seen.add(id(cell._tc))
                    for p in cell.paragraphs:
                        para(p)
    # Header/footer often hold the contact line
    for s in d.sections:
        for p in s.header.paragraphs:
            if p.text.strip():
                lines.insert(0, Line(text=p.text.strip(), wraps=False))
    return lines


# ------------------------------------------------------------------ text / markdown
def from_text(path: Path) -> list[Line]:
    lines = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw.strip():
            continue
        md = re.match(r"^\s*(#{1,6})\s+(.*)", raw)
        if md:
            lines.append(Line(text=md.group(2).strip(), bold=True, size=14 - len(md.group(1)), heading_hint=True))
            continue
        bold = bool(re.match(r"^\s*\*\*(.+)\*\*\s*$", raw))
        raw = re.sub(r"\*\*(.+?)\*\*", r"\1", raw)
        text, is_b = _strip_bullet(raw)
        lines.append(Line(text=text, bold=bold, bullet=is_b, x0=len(raw) - len(raw.lstrip())))
    return lines


def extract(path: Path) -> list[Line]:
    path = Path(path)
    if not path.exists():
        raise ExtractError(f"File not found: {path}")
    ext = path.suffix.lower()
    if ext == ".pdf":
        return from_pdf(path)
    if ext == ".docx":
        return from_docx(path)
    if ext in (".txt", ".md", ".markdown", ".text"):
        return from_text(path)
    if ext == ".doc":
        raise ExtractError("Old Word .doc files can't be read. Open it in Word and save as .docx or PDF.")
    raise ExtractError(f"Unsupported file type '{ext}'. Use PDF, DOCX, TXT or MD.")


def plain_text(lines: list[Line]) -> str:
    return "\n".join(("• " if l.bullet else "") + l.text.replace("\t", "  ") for l in lines)
