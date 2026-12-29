# Examora

Examora is an accessible, voice-assisted examination platform designed for blind, low-vision, and colorblind students, paired with faculty tools for question-paper creation, document ingestion, accessibility readiness auditing, exam-window simulation, and evaluation.

> **Current status:** Authentication, User Management, Dashboards, Profile Management, Accessibility Preferences, Faculty Student Management, Faculty Examination Management, Document Processing & OCR, and Rule-Based Accessibility Validation (with configurable 97–98% publish gate & historical reports) are implemented.

## Technology Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS (v4), React Router, `@supabase/supabase-js`
- **Backend:** Python, FastAPI, Uvicorn, Pydantic Settings, `supabase`, `python-multipart`, PyMuPDF (`fitz`), `python-docx`, `pytesseract`, Pillow, `google-genai` (Gemini `gemini-3.8-flash`), `pytest`
- **Database & Cloud:** Supabase PostgreSQL (RLS), Supabase Auth, Supabase Storage (private buckets)
- **Mobile (planned):** Capacitor + Android Studio (single React codebase)
- **Document & Math Processing (planned):** PyMuPDF, Tesseract OCR, LaTeX, MathJax, MathML, Vision-Language Model API
- **Version Control:** Git and GitHub

## Implemented Authentication & User Management Features

- **Supabase Auth integration:** Email/password sign-in, logout, session persistence, token refresh, and automatic session restoration on reload.
- **Role-based authorization (Student, Faculty, Admin):** Authoritative roles are loaded from `public.profiles` and verified server-side on every protected FastAPI endpoint via Supabase JWT verification.
- **Self-registration (`/register`):** Faculty and student registration collecting schema-required profile and accessibility fields with validation and rollback on failure. Admin self-registration is blocked.
- **Faculty-created student accounts (`/faculty`):** Faculty can securely provision student accounts via FastAPI (`SUPABASE_SECRET_KEY` backend-only), link them via `faculty_student_links`, set `must_change_password = true`, issue one-time temporary passwords, reset passwords, and activate/deactivate accounts.
- **Forced first-time password change (`/change-password`):** Users flagged with `must_change_password = true` must set a new password before entering their dashboard.
- **Protected frontend routes:**
  - `/student` — Student dashboard (assigned, upcoming, available & completed exams, published results, accessibility shortcut)
  - `/student/profile` — Student personal profile editor & read-only academic details
  - `/student/accessibility` — Live `student_accessibility_profiles` editor (contrast themes, font scale, line/letter spacing, dyslexia-friendly font, voice assistant, screen-reader mode, speech rate/pitch, auto image & math readout, live preview & voice test)
  - `/faculty` — Faculty dashboard (real DB statistics, upcoming exams, recent submissions, quick actions)
  - `/faculty/exams` — Examination listing & creation (draft, scheduling, course assignment)
  - `/faculty/exams/:examId` — Exam details editor, PDF/DOC/DOCX upload (`exam-source-papers`), manual MCQ/descriptive question editor, image upload (`exam-question-images`), LaTeX equation box, and question reordering
  - `/faculty/exams/:examId/preview` — Accessible examination preview with faculty answer-key toggle
  - `/faculty/exams/:examId/files/:fileId/review` — Document Processing & OCR review queue (page summary, warnings, tables, staged images, editable questions/options/equations, duplicate-safe approve & save)
  - `/faculty/exams/:examId/images` — AI Visual Interpretation & Faculty Review (Gemini `ai_draft` generation, caching, regenerate, edit, colour-safety status, approve/reject; unapproved drafts are never exposed to students)
  - `/faculty/exams/:examId/accessibility` — Rule-based WCAG 2.2-aligned Accessibility Analysis dashboard (overall & 7-category scores, separated critical blockers, per-student readiness, checks not evaluated automatically, historical reports, and server-enforced publish gate)
  - `/faculty/students` — Faculty Student Management (courses/subjects setup, student account creation with setup instructions, search & filters by name/roll/course/semester/section/status, individual student profile & accessibility view, edit student, password reset, activate/deactivate)
  - `/faculty/profile` — Faculty personal & department profile editor
  - `/admin` — Admin user directory (`GET /api/v1/admin/users`)
  - `/unauthorized` — Accessible 403 page for unauthorized role access

## Backend API Endpoints (`/api/v1`)

- `GET /health` and `GET /api/v1/health` — Health check
- `POST /api/v1/auth/register` — Faculty or student registration (blocks `admin`)
- `GET /api/v1/auth/me` — Verify Bearer JWT & return authoritative profile + role extension
- `POST /api/v1/auth/change-password` — Update own password & clear `must_change_password`
- `GET /api/v1/student/dashboard` — Student exams & published results (student only)
- `PATCH /api/v1/student/profile` — Update permitted personal fields (`full_name`, `phone`)
- `PUT /api/v1/student/accessibility` — Save `student_accessibility_profiles`
- `GET /api/v1/faculty/dashboard` — Real DB stats, upcoming exams, & recent submissions
- `PATCH /api/v1/faculty/profile` — Update personal, academic, & department profile
- `GET /api/v1/faculty/courses` & `POST /api/v1/faculty/courses` — List/create courses/classes
- `GET /api/v1/faculty/subjects` & `POST /api/v1/faculty/subjects` — List/create faculty-owned subjects
- `GET /api/v1/faculty/students` — List, search, and filter linked students (`search`, `course_id`, `semester`, `section`, `is_active`)
- `POST /api/v1/faculty/students` — Provision student account & return one-time password + setup instructions
- `GET /api/v1/faculty/students/{student_id}` — View full individual profile & accessibility requirements
- `PATCH /api/v1/faculty/students/{student_id}` — Edit permitted student details, class/subject assignments, & accessibility preferences
- `POST /api/v1/faculty/students/{student_id}/reset-password` — Issue new temporary password
- `POST /api/v1/faculty/students/{student_id}/toggle-active` — Activate/deactivate student account
- `GET/POST /api/v1/faculty/exams` — List owned examinations or create a new draft exam
- `GET/PATCH/DELETE /api/v1/faculty/exams/{exam_id}` — Read, edit/schedule, or delete a draft exam
- `POST /api/v1/faculty/exams/{exam_id}/draft` & `/archive` — Move to draft or archive
- `POST /api/v1/faculty/exams/{exam_id}/files` & `DELETE /api/v1/faculty/exams/{exam_id}/files/{file_id}` — Upload/remove PDF, DOC, DOCX papers in private `exam-source-papers`
- `POST /api/v1/faculty/exams/{exam_id}/questions`, `PATCH/DELETE /api/v1/faculty/exams/questions/{question_id}`, `POST /api/v1/faculty/exams/{exam_id}/questions/reorder` — Manual question editor with isolated answer keys
- `POST /api/v1/faculty/exams/questions/{question_id}/images`, `PATCH/DELETE /api/v1/faculty/exams/images/{image_id}` — Question image uploads in private `exam-question-images` (PNG/JPEG/WEBP)
- `POST /api/v1/faculty/exams/questions/{question_id}/equations`, `DELETE /api/v1/faculty/exams/equations/{equation_id}` — LaTeX equations
- `GET /api/v1/faculty/exams/ingestion/capabilities` — Check server Tesseract OCR & LibreOffice `.doc` availability
- `POST /api/v1/faculty/exams/{exam_id}/files/{file_id}/extract` — Run PyMuPDF / DOCX / Tesseract extraction without overwriting source paper
- `POST /api/v1/faculty/exams/{exam_id}/files/{file_id}/commit` — Save faculty-approved extracted questions, options, equations & images (deduplicated)
- `POST /api/v1/faculty/exams/{exam_id}/accessibility/analyze` — Run rule-based validation & persist immutable report snapshot + issues
- `GET /api/v1/faculty/exams/{exam_id}/accessibility/latest` & `/history` — View latest report and historical runs
- `POST /api/v1/faculty/exams/{exam_id}/publish` — Re-run validation server-side & publish only when threshold + zero critical blockers pass (also enforced by DB trigger)
- `GET /api/v1/faculty/exams/{exam_id}/images` — List exam images for faculty AI review
- `POST /api/v1/faculty/exams/images/{image_id}/interpret` — Generate (or return cached) Gemini `ai_draft` description (`?regenerate=true` to re-run)
- `PATCH /api/v1/faculty/exams/images/{image_id}/review` — Edit, approve (`verified`), or reject (`needs_revision`) descriptions
- `GET /api/v1/student/exams/{exam_id}/images` — Student-safe endpoint returning verified descriptions only
- `GET /api/v1/admin/users` — List all user accounts (admin only)

## Project Structure

```text
Examora/
├── docs/
│   ├── database-schema-corrections.md
│   └── storage-configuration.md
├── supabase/
│   └── migrations/
│       ├── 202612290001_schema_security_corrections.sql
│       └── 202612290002_storage_configuration.sql
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── database/migrations/
│   │   └── 202612290000_initial_schema.sql
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/ (health.py, auth.py, faculty.py, admin.py)
│   │   ├── core/ (config.py, security.py)
│   │   ├── db/ (supabase.py)
│   │   ├── schemas/ (auth.py)
│   │   └── services/ (users.py)
│   └── tests/
│       └── test_auth_api.py
└── frontend/
    ├── .env.example
    ├── package.json
    └── src/
        ├── api/ (config.ts, client.ts, health.ts, auth.ts, index.ts)
        ├── components/ (auth/ProtectedRoute.tsx, layout/AppLayout.tsx)
        ├── lib/ (supabase.ts)
        ├── pages/ (Home, Login, Register, ChangePassword, Student, Faculty, Admin, Unauthorized)
        ├── providers/ (AuthProvider.tsx)
        └── types/ (auth.ts)
```

## Prerequisites & Setup

- **Node.js** (LTS; tested with v24) and **npm**
- **Python** (3.11+; tested with 3.14)
- **Supabase project** with migrations `202612290000`, `202612290001`, and `202612290002` applied

### Frontend Setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env   # Skip if .env already exists
npm run dev
```

Fill in `VITE_API_BASE_URL`, `VITE_SUPABASE_URL` (project base URL without `/rest/v1/`), and `VITE_SUPABASE_PUBLISHABLE_KEY` inside `frontend/.env`.

### Backend Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Skip if .env already exists
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Fill in `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and **`SUPABASE_SECRET_KEY`** inside `backend/.env`.  
**Security warning:** Keep `SUPABASE_SECRET_KEY` strictly in `backend/.env`. Never expose it to frontend code or commit `.env` files to Git.

> Registration, faculty-created student accounts, password changes/resets, and admin user listing require `SUPABASE_SECRET_KEY` in `backend/.env`. If omitted, those endpoints safely return HTTP `503` without mocking or bypassing authentication.

## Running Tests

### Backend tests
```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v
```

### Frontend type-check & production build
```powershell
cd frontend
npm run build
```
