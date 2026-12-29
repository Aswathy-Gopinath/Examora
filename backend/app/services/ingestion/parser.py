import re
from dataclasses import dataclass, field
from uuid import uuid4

from app.schemas.ingestion import (
    ExtractedEquationDraft,
    ExtractedOptionDraft,
    ExtractedQuestionDraft,
    StemSource,
)

# Headings such as "PART A", "SECTION II", "Section 1: Short Answers"
_HEADING_RE = re.compile(
    r"^(?:part|section|unit|group)\s+[A-Z0-9IVX]+(?:\s*[:.\-–].*)?$",
    re.IGNORECASE,
)

# Question start patterns: "Q1.", "Q. 1)", "Question 2:", "1.", "2)"
_QUESTION_START_RE = re.compile(
    r"^(?:question\s+|q\.?\s*)?(\d{1,3})\s*[\.\):\-]\s+(.+)$",
    re.IGNORECASE,
)

# MCQ option patterns: "A)", "(A)", "A.", "a)", "(a)", "a."
_OPTION_RE = re.compile(
    r"^\(?([A-Fa-f])\)?[\.\)]\s+(.+)$"
)

# Marks patterns: "[5 marks]", "(10 Marks)", "[2M]", "(5M)", "Marks: 4"
_MARKS_PATTERNS = (
    re.compile(r"[\[\(]\s*(\d+(?:\.\d+)?)\s*(?:marks?|m)\s*[\]\)]", re.IGNORECASE),
    re.compile(r"\bmarks?\s*[:\-]\s*(\d+(?:\.\d+)?)\b", re.IGNORECASE),
    re.compile(r"[\[\(]\s*(\d+(?:\.\d+)?)\s*[\]\)]\s*$"),
)

# Detect inline LaTeX or Unicode math expressions.
_LATEX_EXPR_RE = re.compile(
    r"\$([^$]+)\$|(\\(?:frac|sqrt|sum|int|lim|sin|cos|tan|log|ln|alpha|beta|gamma|theta|pi|lambda|sigma|infty|leq|geq|neq|times|div|pm)\b[^,\n]*)"
)
_UNICODE_MATH_RE = re.compile(r"([^\n]{0,20}[∑∫√±≤≥≠×÷≈∞αβγθπλσΔΩ][^\n]{0,20})")


@dataclass
class SourceBlock:
    text: str
    page_number: int = 1
    stem_source: StemSource = "pdf_text"
    ocr_confidence: float | None = None
    source_location: str | None = None


@dataclass
class ParsedDocument:
    headings: list[str] = field(default_factory=list)
    questions: list[ExtractedQuestionDraft] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _extract_marks(text: str) -> tuple[str, float | None]:
    for pat in _MARKS_PATTERNS:
        match = pat.search(text)
        if match:
            try:
                val = float(match.group(1))
                if 0 < val <= 200:
                    cleaned = (text[: match.start()] + text[match.end() :]).strip()
                    return cleaned, val
            except ValueError:
                continue
    return text, None


def _detect_equations(text: str, source_type: str) -> list[ExtractedEquationDraft]:
    equations: list[ExtractedEquationDraft] = []
    seen: set[str] = set()

    for match in _LATEX_EXPR_RE.finditer(text):
        expr = (match.group(1) or match.group(2) or "").strip()
        if expr and expr not in seen:
            seen.add(expr)
            equations.append(
                ExtractedEquationDraft(
                    position_token=f"[[EQ_{len(equations) + 1}]]",
                    latex_source=expr,
                    source_type=source_type,  # type: ignore[arg-type]
                )
            )

    if not equations:
        for match in _UNICODE_MATH_RE.finditer(text):
            expr = match.group(1).strip()
            if expr and expr not in seen and len(expr) >= 2:
                seen.add(expr)
                equations.append(
                    ExtractedEquationDraft(
                        position_token=f"[[EQ_{len(equations) + 1}]]",
                        latex_source=expr,
                        source_type=source_type,  # type: ignore[arg-type]
                    )
                )

    return equations


def parse_blocks_into_questions(blocks: list[SourceBlock]) -> ParsedDocument:
    """Parse ordered text blocks into structured headings, questions, options, marks, and math."""
    parsed = ParsedDocument()
    current_heading: str | None = None
    current_q: ExtractedQuestionDraft | None = None
    pending_lines: list[SourceBlock] = []

    def _finalize_current() -> None:
        nonlocal current_q
        if current_q is None:
            return
        stem, detected_marks = _extract_marks(current_q.stem_text.strip())
        current_q.stem_text = stem or current_q.stem_text.strip()
        if detected_marks is not None:
            current_q.marks = detected_marks
        if len(current_q.options) >= 2:
            current_q.question_type = "mcq"
        else:
            current_q.question_type = "descriptive"
        if current_q.ocr_confidence is not None and current_q.ocr_confidence < 75.0:
            current_q.warnings.append(
                f"Low OCR confidence ({current_q.ocr_confidence}%). Verify text carefully."
            )
        eq_source = "ocr_draft" if current_q.stem_source == "ocr" else "ocr_draft"
        for eq in _detect_equations(current_q.stem_text, eq_source):
            current_q.equations.append(eq)
        parsed.questions.append(current_q)
        current_q = None

    for block in blocks:
        for raw_line in block.text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            if _HEADING_RE.match(line):
                _finalize_current()
                current_heading = line
                parsed.headings.append(line)
                continue

            opt_match = _OPTION_RE.match(line)
            if opt_match and current_q is not None:
                label = opt_match.group(1).upper()
                opt_text = opt_match.group(2).strip()
                existing_labels = {o.label for o in current_q.options}
                if label in ("A", "B", "C", "D", "E", "F") and label not in existing_labels:
                    current_q.options.append(
                        ExtractedOptionDraft(label=label, option_text=opt_text)  # type: ignore[arg-type]
                    )
                    continue

            q_match = _QUESTION_START_RE.match(line)
            if q_match:
                q_num = int(q_match.group(1))
                q_body = q_match.group(2).strip()
                # Avoid misclassifying standalone year lines like "2026." as questions.
                if q_num > 0 and q_num <= 500:
                    _finalize_current()
                    current_q = ExtractedQuestionDraft(
                        temp_id=f"q_{uuid4().hex[:10]}",
                        question_number=q_num,
                        stem_text=q_body,
                        stem_source=block.stem_source,
                        page_number=block.page_number,
                        source_location=block.source_location or f"Page {block.page_number}",
                        ocr_confidence=block.ocr_confidence,
                        heading=current_heading,
                    )
                    continue

            if current_q is not None:
                # Append continuation line to last option if options already started, else stem.
                if current_q.options:
                    current_q.options[-1].option_text += f" {line}"
                else:
                    current_q.stem_text += f"\n{line}"
            else:
                pending_lines.append(
                    SourceBlock(
                        text=line,
                        page_number=block.page_number,
                        stem_source=block.stem_source,
                        ocr_confidence=block.ocr_confidence,
                        source_location=block.source_location,
                    )
                )

    _finalize_current()

    # Fallback: if no numbered questions matched, keep extracted content as a single draft for review.
    if not parsed.questions and pending_lines:
        combined = "\n".join(b.text for b in pending_lines).strip()
        if combined:
            first = pending_lines[0]
            confs = [b.ocr_confidence for b in pending_lines if b.ocr_confidence is not None]
            avg_conf = round(sum(confs) / len(confs), 2) if confs else None
            parsed.warnings.append(
                "Could not reliably detect question numbering. Extracted text is grouped as a single draft for manual splitting."
            )
            parsed.questions.append(
                ExtractedQuestionDraft(
                    temp_id=f"q_{uuid4().hex[:10]}",
                    question_number=1,
                    question_type="descriptive",
                    stem_text=combined,
                    stem_source=first.stem_source,
                    page_number=first.page_number,
                    source_location=f"Page {first.page_number}",
                    ocr_confidence=avg_conf,
                    warnings=["Manual question splitting required."],
                )
            )

    return parsed
