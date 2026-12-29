# Examora Supabase Storage Configuration

All Examora files are stored in **private** Supabase Storage buckets (`public = false`). Unauthenticated (`anon`) access is denied, and FastAPI should continue issuing short-lived **signed URLs** for downloads as defense-in-depth.

Migration file (not yet executed in Supabase):
[`supabase/migrations/202612290002_storage_configuration.sql`](../supabase/migrations/202612290002_storage_configuration.sql)

*(Run order: `202612290000_initial_schema.sql` → `202612290001_schema_security_corrections.sql` → `202612290002_storage_configuration.sql`.)*

---

## 1. Private Buckets

| Bucket ID | Visibility | Max File Size | Allowed MIME Types | Purpose |
| :--- | :---: | :---: | :--- | :--- |
| `exam-source-papers` | Private | 50 MB | `application/pdf`, `application/msword`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | Faculty-uploaded pre-prepared question papers (PDF, DOC, DOCX) |
| `exam-question-images` | Private | 10 MB | `image/png`, `image/jpeg`, `image/webp` | Images, charts, and diagrams uploaded or extracted for questions *(SVG excluded to avoid stored-XSS risk)* |
| `student-answer-sheets` | Private | 25 MB | `application/pdf` | Students' submitted descriptive answer-sheet PDFs |

---

## 2. File Path Conventions

Every path encodes ownership identifiers as top-level folder segments so Storage RLS policies can validate access safely as `TEXT` (avoiding invalid UUID cast errors):

| Bucket | Required Path Pattern | Example |
| :--- | :--- | :--- |
| `exam-source-papers` | `{exam_id}/{filename}` | `a1b2.../midterm-2026.pdf` |
| `exam-question-images` | `{exam_id}/{question_id}/{filename}` | `a1b2.../c3d4.../diagram-1.png` |
| `student-answer-sheets` | `{exam_id}/{student_id}/{filename}` | `a1b2.../e5f6.../answer-sheet.pdf` |

> Paths must match the exact folder depth enforced by RLS (2 folders for `exam-question-images` and `student-answer-sheets`, 1 folder for `exam-source-papers`).

---

## 3. Access Control Matrix

| Bucket | Unauthenticated (`anon`) | Student | Owning Faculty | Admin | Backend (`service_role`) |
| :--- | :---: | :--- | :--- | :---: | :---: |
| **`exam-source-papers`** | Denied | Denied | `SELECT`, `INSERT`, `UPDATE`, `DELETE` for own exams (`storage_source_papers_faculty_all` from `0000`) | Full access (`storage_admin_all`) | Full access |
| **`exam-question-images`** | Denied | `SELECT` only when path matches a question in an assigned published exam inside the scheduled window, or with an existing attempt / published result (`storage_question_images_student_select`) | `SELECT`, `INSERT`, `UPDATE`, `DELETE` for own exams (`storage_question_images_faculty_all` from `0000`) | Full access (`storage_admin_all`) | Full access |
| **`student-answer-sheets`** | Denied | `SELECT` own files for attempted exams; `INSERT`/`UPDATE` own files **only** while `exam_attempts.status = 'in_progress'` and `now() < expires_at`; **no `DELETE`** | `SELECT`, `INSERT`, `UPDATE`, `DELETE` for own exams (`storage_answer_sheets_faculty_all`) | Full access (`storage_admin_all`) | Full access |

---

## 4. Compatibility With Existing Migrations

- **Kept unchanged from `202612290000_initial_schema.sql`:**
  - `storage_source_papers_faculty_all`
  - `storage_question_images_faculty_all`
- **Replaced cleanly in `202612290002_storage_configuration.sql`:**
  - `storage_question_images_student_select` (now uses `public.can_student_access_exam_content()` and validates `question_id` belongs to `exam_id`)
  - `storage_answer_sheets_faculty_select` → upgraded to `storage_answer_sheets_faculty_all` (using `public.is_faculty_owner_of_exam()`)
  - `storage_answer_sheets_student_select` (now allows students to view their own attempted answer sheets directly)
- **Added in `202612290002_storage_configuration.sql`:**
  - `storage_answer_sheets_student_insert`
  - `storage_answer_sheets_student_update`
  - `storage_admin_all`

---

## 5. Manual Steps Required in Supabase

1. Open **Supabase Dashboard → SQL Editor**.
2. Paste and execute [`supabase/migrations/202612290002_storage_configuration.sql`](../supabase/migrations/202612290002_storage_configuration.sql).
3. Go to **Storage → Buckets** and confirm all three buckets (`exam-source-papers`, `exam-question-images`, `student-answer-sheets`) exist and are marked **Private** (not Public).
4. Go to **Storage → Policies** (or inspect `pg_policies` where `schemaname = 'storage' AND tablename = 'objects'`) and verify the 8 policies listed above are active.
5. Keep `SUPABASE_SECRET_KEY` strictly in local `backend/.env` when generating signed URLs or performing privileged uploads from FastAPI.
