# Examora Database Schema — Security & Integrity Corrections

This document records **only** the targeted corrections applied to the approved Examora PostgreSQL schema proposal. Unchanged tables, columns, and relationships are preserved as originally specified.

Companion delta migration (not yet executed in Supabase):
[`supabase/migrations/202612290001_schema_security_corrections.sql`](../supabase/migrations/202612290001_schema_security_corrections.sql)

---

## Summary of Corrections

| # | Area | Issue Found | Correction Applied |
| :-: | :--- | :--- | :--- |
| 1 | `exam_files.uploaded_by` | Declared `NOT NULL` together with `ON DELETE SET NULL`, causing a PostgreSQL delete conflict. | Dropped `NOT NULL` on `exam_files.uploaded_by` while keeping `ON DELETE SET NULL`, so uploaded exam file records persist if a user profile is removed. |
| 2 | `student_answers` grading security | RLS row policies alone did not stop students from modifying grading columns (`marks_awarded`, `is_correct`, `faculty_feedback`, `graded_by`, `graded_at`). | Added `BEFORE INSERT OR UPDATE` trigger `enforce_student_answer_security()` blocking students from setting or altering grading columns or reassigning `attempt_id`/`question_id`, and restricted student writes to active, non-expired `in_progress` attempts. Grading writes run via FastAPI using `SUPABASE_SECRET_KEY` (service role) after faculty JWT + ownership checks. |
| 3 | `student_answers` cross-exam integrity | `question_id` could theoretically reference a question from a different exam than `attempt_id`. | Validated in `enforce_student_answer_security()` that `questions.exam_id = exam_attempts.exam_id` and that any non-null `selected_option_id` belongs to `NEW.question_id`. Preserves all existing columns on `student_answers`. |
| 4 | `question_answer_keys.correct_option_id` | Simple FK could reference an option belonging to a different question. | Added `UNIQUE (id, question_id)` on `question_options` and replaced the simple FK with a composite FK `(correct_option_id, question_id) REFERENCES question_options(id, question_id) MATCH SIMPLE ON DELETE SET NULL (correct_option_id)` (PostgreSQL 15+). |
| 5 | `results` consistency with `exam_attempts` | `results.exam_id` and `results.student_id` could drift from the referenced `exam_attempts` row. | Added `UNIQUE (id, exam_id, student_id)` on `exam_attempts` and replaced the simple FK with a composite FK `(attempt_id, exam_id, student_id) REFERENCES exam_attempts(id, exam_id, student_id) ON DELETE CASCADE`. |
| 6 | 97–98% accessibility publish gate | Threshold and critical blockers must not rely on frontend checks or stale cached columns. | Added `BEFORE INSERT OR UPDATE` trigger `enforce_exam_publish_gate()` on `exams` that blocks `status = 'published'` unless the latest `accessibility_reports` snapshot meets `publish_threshold` (`97.00–98.00`), has `critical_issue_count = 0` and `publish_eligible = true`, has zero unresolved critical issues, and passes live checks for verified images, verified/valid math equations, MCQ answer keys, and color-blindness diagram blockers. Backend publish endpoint (`POST /api/v1/faculty/exams/{exam_id}/publish`) must also re-run a fresh audit before setting `status = 'published'`. |
| 7 | Full RLS security audit | Needed hardening against `profiles.role` self-escalation, premature question leakage, direct answer-key reads, cross-faculty/cross-student access, `anon` access, and `SECURITY DEFINER` search-path risks. | Hardened helper functions (`SET search_path = ''`, explicit `EXECUTE` grants), added immutable-column triggers on `profiles` and `exam_attempts`, revoked `anon` privileges on sensitive tables, locked `question_answer_keys` to zero student access, split exam metadata visibility from question-content window gating (`can_student_access_exam_content`), restricted student `results` to `result_status = 'published'`, and enforced strict `faculty_id = auth.uid()` / `is_faculty_of_student()` ownership checks. |

---

## Backend Enforcement Contract (Required Alongside SQL)

Because Supabase `service_role` bypasses RLS, FastAPI endpoints must enforce the following rules when writing with `SUPABASE_SECRET_KEY`:

1. **Publishing (`POST /api/v1/faculty/exams/{exam_id}/publish`):** Verify faculty JWT + exam ownership, re-run the accessibility audit, verify `overall_score >= publish_threshold` (`97.00–98.00`) and zero unresolved critical issues, then transition `exams.status = 'published'` (also double-checked by `enforce_exam_publish_gate()`).
2. **Grading & Answer Keys:** Never return `question_answer_keys` rows to students prior to submission (or when `results_release_mode = 'manual_publish'` before publication). Perform MCQ auto-grading and faculty descriptive marks entry strictly on the backend after role and ownership verification.
3. **Attempt Lifecycle:** Create `exam_attempts` with server-computed `expires_at` (`scheduled_start` / `now()` + `duration_minutes * extended_time_multiplier`) and handle submission idempotently on the backend.
4. **Privilege Fields:** Allow updates to `profiles.role`, `profiles.is_active`, and `profiles.must_change_password` only through authorized backend routes.

---

## Execution Status

- **Not executed in Supabase yet.**
- Apply this delta migration **after** creating the base schema tables (and before enabling production data).
