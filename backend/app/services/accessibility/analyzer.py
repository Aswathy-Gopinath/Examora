import re
from dataclasses import dataclass

from app.schemas.accessibility import (
    AccessibilityIssueItem,
    CategoryScoreItem,
    IssueCategory,
    IssueSeverity,
    NotEvaluatedCheck,
    StudentReadinessItem,
)
from app.services.accessibility.color_check import ImageColorAnalysis
from app.services.accessibility.rules import (
    CATEGORY_LABELS,
    DEFAULT_RULES,
    ScoringRulesConfig,
    map_to_db_severity,
)

# Color-only wording heuristics (WCAG 1.4.1 Use of Color).
_COLOR_ONLY_RE = re.compile(
    r"\b(?:the\s+)?(?:red|green|blue|yellow|orange|purple|pink|highlighted|coloured|colored)\s+"
    r"(?:line|curve|bar|region|box|area|cell|text|button|arrow|circle|part|section|shaded|column|row)\b",
    re.IGNORECASE,
)

# Un-wrapped raw LaTeX tokens inside plain text stems/options.
_RAW_LATEX_RE = re.compile(
    r"(\\(?:frac|sqrt|sum|int|lim|alpha|beta|gamma|theta|pi|lambda|sigma|infty|leq|geq|neq|times|div|pm)\b|\$[^$]+\$)"
)

_FILENAME_STUB_RE = re.compile(
    r"^(?:img|image|figure|fig|pic|photo|screenshot|chart|diagram)[_\-\s]*\d*(?:\.[a-z0-9]+)?$",
    re.IGNORECASE,
)

_EQ_PLACEHOLDER_RE = re.compile(r"\[\[EQ_\d+\]\]")

_COLORBLIND_TYPES = {
    "colorblind_protanopia",
    "colorblind_deuteranopia",
    "colorblind_tritanopia",
    "achromatopsia",
    "low_vision_and_colorblind",
}


@dataclass
class AnalysisOutput:
    overall_score: float
    readability_score: float
    image_score: float
    math_score: float
    color_safety_score: float
    compatibility_score: float
    critical_issue_count: int
    publish_eligible: bool
    categories: list[CategoryScoreItem]
    issues: list[AccessibilityIssueItem]
    student_readiness: list[StudentReadinessItem]
    not_evaluated_checks: list[NotEvaluatedCheck]


def _make_issue(
    *,
    title: str,
    description: str,
    category: IssueCategory,
    severity: IssueSeverity,
    affected_groups: list[str],
    recommendation: str,
    target_type: str = "exam",
    target_id: str | None = None,
    question_id: str | None = None,
    question_number: int | None = None,
    page_number: int | None = None,
    requires_manual_verification: bool = False,
    wcag_reference: str | None = None,
    rules: ScoringRulesConfig = DEFAULT_RULES,
) -> AccessibilityIssueItem:
    return AccessibilityIssueItem(
        title=title,
        description=description,
        category=category,
        severity=severity,
        db_severity=map_to_db_severity(severity),  # type: ignore[arg-type]
        affected_groups=affected_groups,
        question_id=question_id,
        question_number=question_number,
        page_number=page_number,
        target_type=target_type,  # type: ignore[arg-type]
        target_id=target_id,
        recommendation=recommendation,
        requires_manual_verification=requires_manual_verification,
        wcag_reference=wcag_reference,
        points_impact=rules.severity_deductions[severity],
    )


def evaluate_exam_accessibility(
    *,
    exam: dict,
    questions: list[dict],
    options_by_q: dict[str, list[dict]],
    keys_by_q: dict[str, dict],
    images_by_q: dict[str, list[dict]],
    equations_by_q: dict[str, list[dict]],
    files: list[dict],
    assigned_students: list[dict],
    image_color_analyses: dict[str, ImageColorAnalysis] | None = None,
    rules: ScoringRulesConfig = DEFAULT_RULES,
) -> AnalysisOutput:
    """Run deterministic, WCAG 2.2-aligned rule-based accessibility checks on an exam."""
    issues: list[AccessibilityIssueItem] = []
    not_evaluated: list[NotEvaluatedCheck] = []
    color_results = image_color_analyses or {}
    threshold = float(exam.get("publish_threshold") or 97.0)

    has_colorblind_students = any(
        (s.get("blindness_type") or "") in _COLORBLIND_TYPES for s in assigned_students
    )

    # ------------------------------------------------------------------
    # 1. Document Structure (WCAG 1.3.1, 2.4.6)
    # ------------------------------------------------------------------
    if not (exam.get("instructions") or "").strip():
        issues.append(
            _make_issue(
                title="Missing examination instructions",
                description="No spoken/readable instructions were provided for this examination.",
                category="document_structure",
                severity="medium",
                affected_groups=["totally_blind", "low_vision"],
                recommendation="Add clear instructions covering duration, navigation, and submission rules.",
                target_type="exam",
                target_id=exam.get("id"),
                wcag_reference="WCAG 2.2 — 2.4.6 Headings and Labels",
                rules=rules,
            )
        )

    if not questions:
        issues.append(
            _make_issue(
                title="No structured questions found",
                description="This examination has no saved structured questions. Students cannot take raw uploaded PDFs directly.",
                category="document_structure",
                severity="critical",
                affected_groups=["totally_blind", "low_vision", "colorblind"],
                recommendation="Add questions manually or extract and approve questions from the uploaded paper.",
                target_type="exam",
                target_id=exam.get("id"),
                wcag_reference="WCAG 2.2 — 1.3.1 Info and Relationships",
                rules=rules,
            )
        )
    else:
        expected_orders = list(range(len(questions)))
        actual_orders = [q.get("order_index") for q in questions]
        if actual_orders != expected_orders:
            issues.append(
                _make_issue(
                    title="Non-sequential question ordering",
                    description="Question order indices contain gaps or duplicates, which may confuse voice navigation.",
                    category="document_structure",
                    severity="medium",
                    affected_groups=["totally_blind", "low_vision"],
                    recommendation="Reorder questions in the editor to ensure sequential numbering.",
                    target_type="exam",
                    target_id=exam.get("id"),
                    wcag_reference="WCAG 2.2 — 1.3.2 Meaningful Sequence",
                    rules=rules,
                )
            )
        if len(questions) > rules.long_exam_heading_threshold and not (exam.get("description") or "").strip():
            issues.append(
                _make_issue(
                    title="Long exam lacks section overview/description",
                    description=f"Exam contains {len(questions)} questions with no overview description to orient screen-reader users.",
                    category="document_structure",
                    severity="low",
                    affected_groups=["totally_blind"],
                    recommendation="Add a brief section/structure overview in the exam description.",
                    target_type="exam",
                    target_id=exam.get("id"),
                    wcag_reference="WCAG 2.2 — 2.4.6 Headings and Labels",
                    requires_manual_verification=True,
                    rules=rules,
                )
            )

    # ------------------------------------------------------------------
    # 2. Text Readability & Reading Order (WCAG 1.3.2, 3.1.x)
    # ------------------------------------------------------------------
    if not files:
        not_evaluated.append(
            NotEvaluatedCheck(
                check_name="Source PDF contrast and layout reading order",
                category="colour_accessibility",
                reason="No source PDF/DOC file is attached (manually authored exam).",
                manual_action="Examora UI applies verified contrast themes dynamically; preview student view before publishing.",
            )
        )
    else:
        for f in files:
            if f.get("processing_status") == "failed":
                issues.append(
                    _make_issue(
                        title=f"Source file processing failed: {f.get('original_filename')}",
                        description=f.get("error_message") or "Uploaded document failed extraction.",
                        category="text_readability",
                        severity="high",
                        affected_groups=["totally_blind", "low_vision"],
                        recommendation="Re-upload an unlocked/clean PDF or DOCX, or author questions manually.",
                        target_type="file",
                        target_id=f.get("id"),
                        wcag_reference="WCAG 2.2 — 1.3.2 Meaningful Sequence",
                        rules=rules,
                    )
                )
            elif f.get("ocr_used"):
                conf = f.get("avg_ocr_confidence")
                if conf is None or float(conf) < rules.low_ocr_confidence_threshold:
                    issues.append(
                        _make_issue(
                            title="Low OCR confidence on scanned paper",
                            description=f"{f.get('original_filename')} used OCR with confidence {conf}%.",
                            category="text_readability",
                            severity="critical",
                            affected_groups=["totally_blind", "low_vision"],
                            recommendation="Manually proofread every OCR-extracted question and correct errors.",
                            target_type="file",
                            target_id=f.get("id"),
                            requires_manual_verification=True,
                            wcag_reference="WCAG 2.2 — 1.3.2 Meaningful Sequence",
                            rules=rules,
                        )
                    )
                elif float(conf) < rules.warn_ocr_confidence_threshold:
                    issues.append(
                        _make_issue(
                            title="Moderate OCR confidence — proofread recommended",
                            description=f"{f.get('original_filename')} used OCR with confidence {conf}%.",
                            category="text_readability",
                            severity="medium",
                            affected_groups=["totally_blind", "low_vision"],
                            recommendation="Spot-check extracted wording, symbols, and numbers.",
                            target_type="file",
                            target_id=f.get("id"),
                            requires_manual_verification=True,
                            wcag_reference="WCAG 2.2 — 1.3.2 Meaningful Sequence",
                            rules=rules,
                        )
                    )

    seen_stems: set[str] = set()
    for idx, q in enumerate(questions):
        q_num = idx + 1
        qid = q["id"]
        stem = (q.get("stem_text") or "").strip()
        if len(stem) < 5:
            issues.append(
                _make_issue(
                    title=f"Question {q_num} text is empty or too short",
                    description="Very short or missing question stems cannot be understood clearly when read aloud.",
                    category="text_readability",
                    severity="critical",
                    affected_groups=["totally_blind", "low_vision"],
                    recommendation="Enter the complete question text.",
                    target_type="question",
                    target_id=qid,
                    question_id=qid,
                    question_number=q_num,
                    wcag_reference="WCAG 2.2 — 3.1.1 / 2.4.6",
                    rules=rules,
                )
            )
        norm = " ".join(stem.lower().split())
        if norm and norm in seen_stems:
            issues.append(
                _make_issue(
                    title=f"Duplicate question wording detected (Q{q_num})",
                    description="This question matches an earlier question verbatim.",
                    category="text_readability",
                    severity="medium",
                    affected_groups=["totally_blind", "low_vision"],
                    recommendation="Verify whether this question was imported twice and remove duplicates.",
                    target_type="question",
                    target_id=qid,
                    question_id=qid,
                    question_number=q_num,
                    wcag_reference="WCAG 2.2 — 2.4.6 Headings and Labels",
                    rules=rules,
                )
            )
        seen_stems.add(norm)

        # Check OCR-sourced question confidence individually.
        q_conf = q.get("ocr_confidence")
        if q.get("stem_source") == "ocr" and q_conf is not None and float(q_conf) < rules.low_ocr_confidence_threshold:
            issues.append(
                _make_issue(
                    title=f"Q{q_num} extracted via low-confidence OCR ({q_conf}%)",
                    description="Recognized text may contain misread characters or numbers.",
                    category="text_readability",
                    severity="high",
                    affected_groups=["totally_blind", "low_vision"],
                    recommendation="Proofread and save the corrected stem text.",
                    target_type="question",
                    target_id=qid,
                    question_id=qid,
                    question_number=q_num,
                    requires_manual_verification=True,
                    wcag_reference="WCAG 2.2 — 1.3.2 Meaningful Sequence",
                    rules=rules,
                )
            )

        # ------------------------------------------------------------------
        # 3. Images & Diagrams (WCAG 1.1.1 Non-text Content)
        # ------------------------------------------------------------------
        for img in images_by_q.get(qid, []):
            img_id = img["id"]
            alt = (img.get("alt_text_short") or "").strip()
            desc = (img.get("description_detailed") or "").strip()
            vstatus = img.get("verification_status") or "missing"

            if not desc:
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Image missing accessible description",
                        description="Blind students cannot understand this diagram without a detailed spoken description.",
                        category="images_and_diagrams",
                        severity="critical",
                        affected_groups=["totally_blind", "low_vision"],
                        recommendation="Add a clear, factual description covering labels, values, and relationships, then verify it.",
                        target_type="image",
                        target_id=img_id,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )
            elif len(desc) < rules.min_detailed_description_chars or _FILENAME_STUB_RE.match(desc):
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Image description too brief or generic",
                        description=f"Current description ('{desc[:40]}') does not convey diagram content.",
                        category="images_and_diagrams",
                        severity="high",
                        affected_groups=["totally_blind"],
                        recommendation="Expand the description so a student can answer the question solely from the audio description.",
                        target_type="image",
                        target_id=img_id,
                        question_id=qid,
                        question_number=q_num,
                        requires_manual_verification=True,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )

            if not alt or len(alt) < rules.min_alt_text_chars:
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Missing short alt text on image",
                        description="Short alt text is needed as a quick label for screen readers.",
                        category="images_and_diagrams",
                        severity="medium",
                        affected_groups=["totally_blind"],
                        recommendation="Add a concise alt label (e.g., 'Bar chart of quarterly sales').",
                        target_type="image",
                        target_id=img_id,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )

            if vstatus != "verified":
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Image description not faculty-verified ({vstatus})",
                        description="AI-drafted or unreviewed image descriptions cannot be published to students automatically.",
                        category="images_and_diagrams",
                        severity="critical",
                        affected_groups=["totally_blind"],
                        recommendation="Review the image description for factual accuracy and mark it as verified.",
                        target_type="image",
                        target_id=img_id,
                        question_id=qid,
                        question_number=q_num,
                        requires_manual_verification=True,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )

            # 6a. Colour safety check on image.
            cstatus = img.get("color_safety_status") or "unchecked"
            c_analysis = color_results.get(img_id)
            if cstatus == "confirmed_issue":
                sev: IssueSeverity = "critical" if has_colorblind_students else "high"
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Confirmed color-reliant diagram",
                        description="This diagram relies on color distinctions to convey meaning.",
                        category="colour_accessibility",
                        severity=sev,
                        affected_groups=["colorblind_protanopia", "colorblind_deuteranopia", "colorblind_tritanopia", "achromatopsia"],
                        recommendation="Replace with a patterned/labeled diagram or add explicit non-color text descriptions.",
                        target_type="image",
                        target_id=img_id,
                        question_id=qid,
                        question_number=q_num,
                        requires_manual_verification=True,
                        wcag_reference="WCAG 2.2 — 1.4.1 Use of Color",
                        rules=rules,
                    )
                )
            elif c_analysis and c_analysis.possible_color_reliance and cstatus not in ("safe", "remediated"):
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Possible color-blindness diagram issue",
                        description=c_analysis.note,
                        category="colour_accessibility",
                        severity="medium",
                        affected_groups=c_analysis.affected_subtypes,
                        recommendation="Confirm manually that labels, shapes, or dashed patterns distinguish elements without color alone.",
                        target_type="image",
                        target_id=img_id,
                        question_id=qid,
                        question_number=q_num,
                        requires_manual_verification=True,
                        wcag_reference="WCAG 2.2 — 1.4.1 Use of Color",
                        rules=rules,
                    )
                )

        # ------------------------------------------------------------------
        # 4. Tables (WCAG 1.3.1 Info and Relationships)
        # ------------------------------------------------------------------
        if "|" in stem and stem.count("|") >= 3:
            issues.append(
                _make_issue(
                    title=f"Q{q_num}: Possible unlabelled inline text table",
                    description="Pipe-delimited tabular text may lack explicit column headers for screen-reader users.",
                    category="tables",
                    severity="medium",
                    affected_groups=["totally_blind", "low_vision"],
                    recommendation="Convert to clearly labelled key-value rows or verify header wording manually.",
                    target_type="question",
                    target_id=qid,
                    question_id=qid,
                    question_number=q_num,
                    requires_manual_verification=True,
                    wcag_reference="WCAG 2.2 — 1.3.1 Info and Relationships",
                    rules=rules,
                )
            )

        # ------------------------------------------------------------------
        # 5. Mathematical Expressions (WCAG 1.1.1, 1.3.1)
        # ------------------------------------------------------------------
        eqs = equations_by_q.get(qid, [])
        eq_tokens = {eq.get("position_token") for eq in eqs}
        for ph in _EQ_PLACEHOLDER_RE.findall(stem):
            if ph not in eq_tokens:
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Unmatched equation placeholder {ph}",
                        description=f"Question text references {ph}, but no matching equation is attached.",
                        category="mathematical_expressions",
                        severity="high",
                        affected_groups=["totally_blind", "low_vision"],
                        recommendation=f"Attach a LaTeX equation with token {ph} or remove the placeholder.",
                        target_type="question",
                        target_id=qid,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 1.3.1 Info and Relationships",
                        rules=rules,
                    )
                )

        if _RAW_LATEX_RE.search(stem) and not eqs:
            issues.append(
                _make_issue(
                    title=f"Q{q_num}: Raw LaTeX inside question text",
                    description="Screen readers read raw LaTeX syntax literally (e.g., 'backslash frac') instead of natural math speech.",
                    category="mathematical_expressions",
                    severity="high",
                    affected_groups=["totally_blind"],
                    recommendation="Move the expression into a structured LaTeX equation entry with verified spoken text.",
                    target_type="question",
                    target_id=qid,
                    question_id=qid,
                    question_number=q_num,
                    wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                    rules=rules,
                )
            )

        for eq in eqs:
            eq_id = eq["id"]
            if eq.get("compile_error"):
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Equation compile error ({eq.get('position_token')})",
                        description=eq["compile_error"],
                        category="mathematical_expressions",
                        severity="critical",
                        affected_groups=["totally_blind", "low_vision"],
                        recommendation="Fix the LaTeX syntax so MathJax/MathML compiles cleanly.",
                        target_type="equation",
                        target_id=eq_id,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )
            if not (eq.get("speech_text") or "").strip():
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Equation missing spoken description ({eq.get('position_token')})",
                        description="Natural-language math narration is required so blind students hear the expression accurately.",
                        category="mathematical_expressions",
                        severity="critical",
                        affected_groups=["totally_blind"],
                        recommendation="Add verified spoken-English narration for this equation.",
                        target_type="equation",
                        target_id=eq_id,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )
            elif eq.get("verification_status") != "verified":
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: Equation narration unverified ({eq.get('position_token')})",
                        description="Equation spoken text has not been reviewed and verified by faculty.",
                        category="mathematical_expressions",
                        severity="critical",
                        affected_groups=["totally_blind"],
                        recommendation="Confirm the spoken math text reads accurately and mark it verified.",
                        target_type="equation",
                        target_id=eq_id,
                        question_id=qid,
                        question_number=q_num,
                        requires_manual_verification=True,
                        wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                        rules=rules,
                    )
                )

        # 6b. Colour-only wording in question text or options.
        color_match = _COLOR_ONLY_RE.search(stem)
        if color_match:
            issues.append(
                _make_issue(
                    title=f"Q{q_num}: Possible colour-only reference ('{color_match.group(0)}')",
                    description="Question text may instruct students using colour alone.",
                    category="colour_accessibility",
                    severity="medium",
                    affected_groups=["totally_blind", "colorblind_protanopia", "colorblind_deuteranopia", "colorblind_tritanopia", "achromatopsia"],
                    recommendation="Pair colour names with labels, numbers, shapes, or line styles (e.g., 'Curve A (solid line)').",
                    target_type="question",
                    target_id=qid,
                    question_id=qid,
                    question_number=q_num,
                    requires_manual_verification=True,
                    wcag_reference="WCAG 2.2 — 1.4.1 Use of Color",
                    rules=rules,
                )
            )

        # ------------------------------------------------------------------
        # 7. Navigation & Interaction (MCQ Structure, Labels, Answer Keys)
        # ------------------------------------------------------------------
        if q.get("question_type") == "mcq":
            opts = options_by_q.get(qid, [])
            if len(opts) < 2:
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: MCQ has fewer than 2 options",
                        description="Multiple-choice questions require at least two labelled options for voice selection.",
                        category="navigation_and_interaction",
                        severity="critical",
                        affected_groups=["totally_blind", "low_vision"],
                        recommendation="Add at least two clearly labelled MCQ options (A, B, ...).",
                        target_type="question",
                        target_id=qid,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 3.3.2 Labels or Instructions",
                        rules=rules,
                    )
                )
            key = keys_by_q.get(qid, {})
            if not key.get("correct_option_id"):
                issues.append(
                    _make_issue(
                        title=f"Q{q_num}: MCQ missing correct answer key",
                        description="Auto-grading and spoken review cannot run without a marked correct option.",
                        category="navigation_and_interaction",
                        severity="critical",
                        affected_groups=["totally_blind", "low_vision", "colorblind"],
                        recommendation="Open the question editor and select the correct MCQ option.",
                        target_type="question",
                        target_id=qid,
                        question_id=qid,
                        question_number=q_num,
                        wcag_reference="WCAG 2.2 — 3.3.1 Error Identification",
                        rules=rules,
                    )
                )
            for opt in opts:
                if _RAW_LATEX_RE.search(opt.get("option_text") or "") and not (opt.get("speech_text") or "").strip():
                    issues.append(
                        _make_issue(
                            title=f"Q{q_num} Option {opt.get('label')}: Raw LaTeX without spoken text",
                            description="Voice assistant will read raw LaTeX tokens aloud in this option.",
                            category="mathematical_expressions",
                            severity="medium",
                            affected_groups=["totally_blind"],
                            recommendation="Provide natural spoken math text for this MCQ option.",
                            target_type="option",
                            target_id=opt.get("id"),
                            question_id=qid,
                            question_number=q_num,
                            wcag_reference="WCAG 2.2 — 1.1.1 Non-text Content",
                            rules=rules,
                        )
                    )

    # Always note checks that cannot be fully automated.
    not_evaluated.extend(
        [
            NotEvaluatedCheck(
                check_name="Manual screen-reader walkthrough (NVDA / JAWS / TalkBack)",
                category="navigation_and_interaction",
                reason="Automated rules cannot fully verify spoken phrasing quality or assistive-technology focus experience.",
                manual_action="Preview the exam using a screen reader before publishing.",
            ),
            NotEvaluatedCheck(
                check_name="Semantic accuracy of human-written alt text and math narration",
                category="images_and_diagrams",
                reason="Rules verify presence, length, and faculty sign-off, not subject-matter correctness.",
                manual_action="Faculty must confirm every description is factually correct.",
            ),
            NotEvaluatedCheck(
                check_name="Keyboard-only navigation in embedded custom diagrams",
                category="navigation_and_interaction",
                reason="Static image uploads do not expose interactive DOM controls.",
                manual_action="Verify students can answer solely using voice/keyboard text descriptions.",
            ),
        ]
    )

    # ------------------------------------------------------------------
    # Calculate Category-Wise & Overall Weighted Scores
    # ------------------------------------------------------------------
    cat_issues: dict[IssueCategory, list[AccessibilityIssueItem]] = {
        cat: [] for cat in rules.category_weights
    }
    for iss in issues:
        cat_issues[iss.category].append(iss)

    category_items: list[CategoryScoreItem] = []
    weighted_sum = 0.0
    total_weight = sum(rules.category_weights.values()) or 100.0

    for cat, weight in rules.category_weights.items():
        list_i = cat_issues[cat]
        deduction = sum(rules.severity_deductions[i.severity] for i in list_i)
        cat_score = round(max(0.0, 100.0 - deduction), 2)
        crit_count = sum(1 for i in list_i if i.severity == "critical")
        category_items.append(
            CategoryScoreItem(
                category=cat,
                label=CATEGORY_LABELS[cat],
                weight=weight,
                score=cat_score,
                issue_count=len(list_i),
                critical_count=crit_count,
            )
        )
        weighted_sum += cat_score * weight

    overall_score = round(weighted_sum / total_weight, 2)
    critical_issue_count = sum(1 for i in issues if i.severity == "critical")
    publish_eligible = overall_score >= threshold and critical_issue_count == 0

    score_by_cat = {c.category: c.score for c in category_items}
    readability_score = round(
        (score_by_cat["document_structure"] + score_by_cat["text_readability"] + score_by_cat["tables"]) / 3.0,
        2,
    )
    image_score = score_by_cat["images_and_diagrams"]
    math_score = score_by_cat["mathematical_expressions"]
    color_safety_score = score_by_cat["colour_accessibility"]
    compatibility_score = score_by_cat["navigation_and_interaction"]

    # ------------------------------------------------------------------
    # Per-Student Readiness Breakdown
    # ------------------------------------------------------------------
    student_readiness: list[StudentReadinessItem] = []
    for stu in assigned_students:
        btype = stu.get("blindness_type") or "none"
        notes: list[str] = []
        blocking = 0
        ded = 0.0
        for iss in issues:
            applies = (
                btype == "totally_blind" and "totally_blind" in iss.affected_groups
                or btype == "low_vision" and "low_vision" in iss.affected_groups
                or btype in _COLORBLIND_TYPES and any(g in iss.affected_groups for g in (btype, "colorblind"))
                or btype == "none" and iss.severity == "critical"
            )
            if applies:
                ded += rules.severity_deductions[iss.severity]
                if iss.severity == "critical":
                    blocking += 1
        s_score = round(max(0.0, 100.0 - ded), 2)
        if blocking:
            notes.append(f"{blocking} critical blocker(s) impact this student profile.")
        elif s_score < 100:
            notes.append("Minor/medium warnings present; review recommended.")
        else:
            notes.append("No rule-based blockers detected for this profile.")
        student_readiness.append(
            StudentReadinessItem(
                student_id=stu["student_id"],
                full_name=stu.get("full_name", "Student"),
                roll_number=stu.get("roll_number"),
                blindness_type=btype,
                readiness_score=s_score,
                blocking_issues_count=blocking,
                notes=notes,
            )
        )

    return AnalysisOutput(
        overall_score=overall_score,
        readability_score=readability_score,
        image_score=image_score,
        math_score=math_score,
        color_safety_score=color_safety_score,
        compatibility_score=compatibility_score,
        critical_issue_count=critical_issue_count,
        publish_eligible=publish_eligible,
        categories=category_items,
        issues=issues,
        student_readiness=student_readiness,
        not_evaluated_checks=not_evaluated,
    )
