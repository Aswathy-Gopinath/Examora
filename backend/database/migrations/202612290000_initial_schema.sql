-- ============================================================================
-- Examora Initial Database Migration
-- ============================================================================
-- File   : backend/database/migrations/202612290000_initial_schema.sql
-- Order  : Run FIRST, followed immediately by:
--          202612290001_schema_security_corrections.sql
-- Status : NOT EXECUTED. Review before running in Supabase (PostgreSQL 15+).
--
-- Scope & Non-Duplication Contract:
--   This initial migration defines all 13 ENUM types, 22 tables, baseline
--   indexes, shared updated_at triggers, private Storage buckets + policies,
--   and baseline non-overlapping RLS policies.
--   Objects intentionally deferred to 202612290001_schema_security_corrections.sql
--   (to avoid duplication):
--     * Composite FKs on question_answer_keys and results
--     * SECURITY DEFINER helper functions (current_user_role, etc.)
--     * Security/integrity triggers (student_answers, profiles, exam_attempts,
--       exams 97-98% publish gate)
--     * Hardened RLS policies on question_answer_keys, student_answers,
--       results, accessibility_reports, accessibility_issues, student exam
--       content SELECT, student exam_attempts, courses faculty policies, and
--       faculty_profiles_student_select
-- ============================================================================

BEGIN;

-- ----------------------------------------------------------------------------
-- 1. Extensions
-- ----------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ----------------------------------------------------------------------------
-- 2. Custom ENUM Types (13)
-- ----------------------------------------------------------------------------
CREATE TYPE public.user_role AS ENUM (
    'faculty',
    'student',
    'admin'
);

CREATE TYPE public.blindness_type AS ENUM (
    'none',
    'totally_blind',
    'low_vision',
    'colorblind_protanopia',
    'colorblind_deuteranopia',
    'colorblind_tritanopia',
    'achromatopsia',
    'low_vision_and_colorblind'
);

CREATE TYPE public.contrast_theme AS ENUM (
    'standard',
    'high_contrast_dark',
    'yellow_on_black',
    'black_on_cream'
);

CREATE TYPE public.exam_type AS ENUM (
    'mcq',
    'descriptive',
    'mixed'
);

CREATE TYPE public.exam_status AS ENUM (
    'draft',
    'analyzing',
    'needs_fixes',
    'ready_to_publish',
    'published',
    'archived'
);

CREATE TYPE public.results_release_mode AS ENUM (
    'instant_mcq',
    'manual_publish'
);

CREATE TYPE public.question_type AS ENUM (
    'mcq',
    'descriptive'
);

CREATE TYPE public.verification_status AS ENUM (
    'missing',
    'ai_draft',
    'needs_revision',
    'verified'
);

CREATE TYPE public.color_safety_status AS ENUM (
    'unchecked',
    'safe',
    'possible_issue',
    'confirmed_issue',
    'remediated'
);

CREATE TYPE public.file_processing_status AS ENUM (
    'uploaded',
    'processing',
    'completed',
    'failed'
);

CREATE TYPE public.attempt_status AS ENUM (
    'in_progress',
    'submitted',
    'timed_out'
);

CREATE TYPE public.input_mode AS ENUM (
    'voice',
    'typing',
    'mixed'
);

CREATE TYPE public.result_status AS ENUM (
    'pending_evaluation',
    'evaluated',
    'published'
);

-- ----------------------------------------------------------------------------
-- 3. Shared Trigger Function: updated_at
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

-- ----------------------------------------------------------------------------
-- 4. Tables (22) — Ordered by Foreign-Key Dependencies
-- ----------------------------------------------------------------------------

-- A. User Profiles & Roles
CREATE TABLE public.profiles (
    id                   UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role                 public.user_role NOT NULL,
    full_name            TEXT NOT NULL CHECK (char_length(trim(full_name)) >= 2),
    email                TEXT NOT NULL UNIQUE,
    phone                TEXT,
    is_active            BOOLEAN NOT NULL DEFAULT true,
    must_change_password BOOLEAN NOT NULL DEFAULT false,
    created_by           UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE public.faculty_profiles (
    user_id           UUID PRIMARY KEY REFERENCES public.profiles(id) ON DELETE CASCADE,
    employee_id       TEXT UNIQUE,
    department        TEXT,
    designation       TEXT,
    institution       TEXT,
    bio               TEXT,
    profile_completed BOOLEAN NOT NULL DEFAULT false,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- C. Courses (created before student_profiles and subjects for FK order)
CREATE TABLE public.courses (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code          TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    academic_year TEXT,
    description   TEXT,
    created_by    UUID REFERENCES public.faculty_profiles(user_id) ON DELETE SET NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE public.student_profiles (
    user_id                  UUID PRIMARY KEY REFERENCES public.profiles(id) ON DELETE CASCADE,
    roll_number              TEXT NOT NULL UNIQUE,
    course_id                UUID REFERENCES public.courses(id) ON DELETE SET NULL,
    semester                 TEXT,
    section                  TEXT,
    extended_time_multiplier NUMERIC(3,2) NOT NULL DEFAULT 1.00
                             CHECK (extended_time_multiplier BETWEEN 1.00 AND 3.00),
    profile_completed        BOOLEAN NOT NULL DEFAULT false,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- B. Student Accessibility Profiles & Preferences
CREATE TABLE public.student_accessibility_profiles (
    student_id              UUID PRIMARY KEY REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    blindness_type          public.blindness_type NOT NULL DEFAULT 'none',
    accessibility_notes     TEXT,
    voice_assistant_enabled BOOLEAN NOT NULL DEFAULT false,
    screen_reader_mode      BOOLEAN NOT NULL DEFAULT false,
    typing_char_echo        BOOLEAN NOT NULL DEFAULT true,
    speech_rate             NUMERIC(3,2) NOT NULL DEFAULT 1.00
                            CHECK (speech_rate BETWEEN 0.50 AND 2.00),
    speech_pitch            NUMERIC(3,2) NOT NULL DEFAULT 1.00
                            CHECK (speech_pitch BETWEEN 0.50 AND 2.00),
    preferred_voice         TEXT,
    auto_describe_images    BOOLEAN NOT NULL DEFAULT true,
    auto_read_math          BOOLEAN NOT NULL DEFAULT true,
    font_scale              NUMERIC(3,2) NOT NULL DEFAULT 1.00
                            CHECK (font_scale BETWEEN 1.00 AND 2.50),
    line_height             NUMERIC(3,2) NOT NULL DEFAULT 1.50
                            CHECK (line_height BETWEEN 1.20 AND 2.50),
    letter_spacing          NUMERIC(3,2) NOT NULL DEFAULT 0.00
                            CHECK (letter_spacing BETWEEN 0.00 AND 0.25),
    contrast_theme          public.contrast_theme NOT NULL DEFAULT 'standard',
    dyslexia_friendly_font  BOOLEAN NOT NULL DEFAULT false,
    avoid_color_diagrams    BOOLEAN NOT NULL DEFAULT false,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- C (cont.). Subjects & Faculty-Student Relationships
CREATE TABLE public.subjects (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    course_id   UUID REFERENCES public.courses(id) ON DELETE SET NULL,
    faculty_id  UUID NOT NULL REFERENCES public.faculty_profiles(user_id) ON DELETE CASCADE,
    code        TEXT NOT NULL,
    name        TEXT NOT NULL,
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_subjects_faculty_code UNIQUE (faculty_id, code)
);

CREATE TABLE public.faculty_student_links (
    faculty_id        UUID NOT NULL REFERENCES public.faculty_profiles(user_id) ON DELETE CASCADE,
    student_id        UUID NOT NULL REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    relationship_type TEXT NOT NULL DEFAULT 'instructor',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (faculty_id, student_id)
);

CREATE TABLE public.student_subjects (
    student_id UUID NOT NULL REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    subject_id UUID NOT NULL REFERENCES public.subjects(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, subject_id)
);

-- D. Examinations & Examination Schedules
CREATE TABLE public.exams (
    id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    faculty_id                 UUID NOT NULL REFERENCES public.faculty_profiles(user_id) ON DELETE CASCADE,
    subject_id                 UUID NOT NULL REFERENCES public.subjects(id) ON DELETE RESTRICT,
    title                      TEXT NOT NULL,
    description                TEXT,
    instructions               TEXT,
    exam_type                  public.exam_type NOT NULL,
    creation_source            TEXT NOT NULL DEFAULT 'manual'
                               CHECK (creation_source IN ('manual', 'file_upload')),
    duration_minutes           INT NOT NULL CHECK (duration_minutes > 0),
    total_marks                NUMERIC(6,2) NOT NULL DEFAULT 0 CHECK (total_marks >= 0),
    publish_threshold          NUMERIC(5,2) NOT NULL DEFAULT 97.00
                               CHECK (publish_threshold BETWEEN 97.00 AND 98.00),
    latest_accessibility_score NUMERIC(5,2)
                               CHECK (latest_accessibility_score BETWEEN 0 AND 100),
    critical_issue_count       INT NOT NULL DEFAULT 0 CHECK (critical_issue_count >= 0),
    status                     public.exam_status NOT NULL DEFAULT 'draft',
    results_release_mode       public.results_release_mode NOT NULL DEFAULT 'manual_publish',
    scheduled_start            TIMESTAMPTZ,
    scheduled_end              TIMESTAMPTZ,
    published_at               TIMESTAMPTZ,
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_exams_schedule_window CHECK (
        scheduled_end IS NULL
        OR scheduled_start IS NULL
        OR scheduled_end > scheduled_start
    )
);

CREATE TABLE public.exam_assignments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exam_id     UUID NOT NULL REFERENCES public.exams(id) ON DELETE CASCADE,
    course_id   UUID REFERENCES public.courses(id) ON DELETE CASCADE,
    student_id  UUID REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_exam_assignments_target CHECK (
        course_id IS NOT NULL OR student_id IS NOT NULL
    )
);

-- E. Questions, Options, Answer Keys, Images & Accessible Math
CREATE TABLE public.questions (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exam_id        UUID NOT NULL REFERENCES public.exams(id) ON DELETE CASCADE,
    order_index    INT NOT NULL CHECK (order_index >= 0),
    question_type  public.question_type NOT NULL,
    stem_text      TEXT NOT NULL,
    stem_source    TEXT NOT NULL DEFAULT 'manual'
                   CHECK (stem_source IN ('manual', 'pdf_text', 'docx_text', 'ocr')),
    ocr_confidence NUMERIC(5,2) CHECK (ocr_confidence BETWEEN 0 AND 100),
    marks          NUMERIC(5,2) NOT NULL DEFAULT 1.00 CHECK (marks > 0),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_questions_exam_order UNIQUE (exam_id, order_index)
);

CREATE TABLE public.question_options (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id  UUID NOT NULL REFERENCES public.questions(id) ON DELETE CASCADE,
    label        CHAR(1) NOT NULL CHECK (label IN ('A', 'B', 'C', 'D', 'E', 'F')),
    option_text  TEXT NOT NULL,
    latex_source TEXT,
    mathml       TEXT,
    speech_text  TEXT,
    order_index  INT NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_question_options_question_label UNIQUE (question_id, label)
);

-- Base FK only; upgraded to composite same-question FK in 202612290001.
CREATE TABLE public.question_answer_keys (
    question_id       UUID PRIMARY KEY REFERENCES public.questions(id) ON DELETE CASCADE,
    correct_option_id UUID REFERENCES public.question_options(id) ON DELETE SET NULL,
    explanation       TEXT,
    grading_rubric    TEXT,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE public.question_images (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id          UUID NOT NULL REFERENCES public.questions(id) ON DELETE CASCADE,
    storage_path         TEXT NOT NULL,
    alt_text_short       TEXT,
    description_detailed TEXT,
    description_source   TEXT NOT NULL DEFAULT 'manual'
                         CHECK (description_source IN ('manual', 'vlm')),
    verification_status  public.verification_status NOT NULL DEFAULT 'missing',
    color_safety_status  public.color_safety_status NOT NULL DEFAULT 'unchecked',
    color_safety_notes   TEXT,
    reviewed_by          UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    reviewed_at          TIMESTAMPTZ,
    order_index          INT NOT NULL DEFAULT 0,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE public.question_equations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question_id         UUID NOT NULL REFERENCES public.questions(id) ON DELETE CASCADE,
    position_token      TEXT NOT NULL,
    latex_source        TEXT NOT NULL,
    mathml              TEXT,
    speech_text         TEXT,
    speech_override     BOOLEAN NOT NULL DEFAULT false,
    source_type         TEXT NOT NULL DEFAULT 'manual'
                        CHECK (source_type IN ('manual', 'docx_omml', 'ocr_draft')),
    verification_status public.verification_status NOT NULL DEFAULT 'missing',
    compile_error       TEXT,
    reviewed_by         UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    reviewed_at         TIMESTAMPTZ,
    order_index         INT NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_question_equations_question_token UNIQUE (question_id, position_token)
);

-- F. Uploaded Question Papers & Associated Files
-- Correction #1 applied directly: uploaded_by is nullable to match ON DELETE SET NULL.
CREATE TABLE public.exam_files (
    id                        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exam_id                   UUID NOT NULL REFERENCES public.exams(id) ON DELETE CASCADE,
    uploaded_by               UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    original_filename         TEXT NOT NULL,
    file_type                 TEXT NOT NULL CHECK (file_type IN ('pdf', 'docx', 'doc')),
    mime_type                 TEXT,
    file_size_bytes           BIGINT CHECK (file_size_bytes > 0),
    storage_path              TEXT NOT NULL,
    processing_status         public.file_processing_status NOT NULL DEFAULT 'uploaded',
    ocr_used                  BOOLEAN NOT NULL DEFAULT false,
    avg_ocr_confidence        NUMERIC(5,2) CHECK (avg_ocr_confidence BETWEEN 0 AND 100),
    extracted_questions_count INT NOT NULL DEFAULT 0 CHECK (extracted_questions_count >= 0),
    error_message             TEXT,
    processed_at              TIMESTAMPTZ,
    created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- G. Accessibility Analysis Reports & Identified Issues
CREATE TABLE public.accessibility_reports (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exam_id              UUID NOT NULL REFERENCES public.exams(id) ON DELETE CASCADE,
    overall_score        NUMERIC(5,2) NOT NULL CHECK (overall_score BETWEEN 0 AND 100),
    readability_score    NUMERIC(5,2) NOT NULL CHECK (readability_score BETWEEN 0 AND 100),
    image_score          NUMERIC(5,2) NOT NULL CHECK (image_score BETWEEN 0 AND 100),
    math_score           NUMERIC(5,2) NOT NULL CHECK (math_score BETWEEN 0 AND 100),
    color_safety_score   NUMERIC(5,2) NOT NULL CHECK (color_safety_score BETWEEN 0 AND 100),
    compatibility_score  NUMERIC(5,2) NOT NULL CHECK (compatibility_score BETWEEN 0 AND 100),
    threshold_applied    NUMERIC(5,2) NOT NULL CHECK (threshold_applied BETWEEN 97.00 AND 98.00),
    critical_issue_count INT NOT NULL DEFAULT 0 CHECK (critical_issue_count >= 0),
    publish_eligible     BOOLEAN NOT NULL DEFAULT false,
    is_wcag_certified    BOOLEAN NOT NULL DEFAULT false,
    student_scores_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by           UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE public.accessibility_issues (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id       UUID NOT NULL REFERENCES public.accessibility_reports(id) ON DELETE CASCADE,
    question_id     UUID REFERENCES public.questions(id) ON DELETE CASCADE,
    target_type     TEXT NOT NULL
                    CHECK (target_type IN ('exam', 'question', 'option', 'image', 'equation', 'file')),
    target_id       UUID,
    severity        TEXT NOT NULL CHECK (severity IN ('critical', 'warning', 'info')),
    category        TEXT NOT NULL,
    affected_groups TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    message         TEXT NOT NULL,
    suggestion      TEXT NOT NULL,
    points_impact   NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (points_impact >= 0),
    is_resolved     BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- H. Student Examination Attempts, Answers, Results & Simulation Audit Logs
CREATE TABLE public.exam_attempts (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exam_id               UUID NOT NULL REFERENCES public.exams(id) ON DELETE RESTRICT,
    student_id            UUID NOT NULL REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    status                public.attempt_status NOT NULL DEFAULT 'in_progress',
    started_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at            TIMESTAMPTZ NOT NULL,
    submitted_at          TIMESTAMPTZ,
    last_question_index   INT NOT NULL DEFAULT 0 CHECK (last_question_index >= 0),
    answer_sheet_pdf_path TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_exam_attempts_exam_student UNIQUE (exam_id, student_id),
    CONSTRAINT chk_exam_attempts_expiry CHECK (expires_at > started_at)
);

CREATE TABLE public.student_answers (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    attempt_id         UUID NOT NULL REFERENCES public.exam_attempts(id) ON DELETE CASCADE,
    question_id        UUID NOT NULL REFERENCES public.questions(id) ON DELETE RESTRICT,
    selected_option_id UUID REFERENCES public.question_options(id) ON DELETE SET NULL,
    answer_text        TEXT,
    input_mode         public.input_mode NOT NULL DEFAULT 'typing',
    client_revision    INT NOT NULL DEFAULT 0 CHECK (client_revision >= 0),
    last_synced_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_correct         BOOLEAN,
    marks_awarded      NUMERIC(5,2) CHECK (marks_awarded IS NULL OR marks_awarded >= 0),
    faculty_feedback   TEXT,
    graded_by          UUID REFERENCES public.faculty_profiles(user_id) ON DELETE SET NULL,
    graded_at          TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_student_answers_attempt_question UNIQUE (attempt_id, question_id)
);

-- Base FK only; upgraded to composite matching-attempt FK in 202612290001.
CREATE TABLE public.results (
    attempt_id        UUID PRIMARY KEY REFERENCES public.exam_attempts(id) ON DELETE CASCADE,
    exam_id           UUID NOT NULL REFERENCES public.exams(id) ON DELETE RESTRICT,
    student_id        UUID NOT NULL REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    mcq_score         NUMERIC(6,2) NOT NULL DEFAULT 0 CHECK (mcq_score >= 0),
    descriptive_score NUMERIC(6,2) NOT NULL DEFAULT 0 CHECK (descriptive_score >= 0),
    total_score       NUMERIC(6,2) NOT NULL DEFAULT 0 CHECK (total_score >= 0),
    max_score         NUMERIC(6,2) NOT NULL DEFAULT 0 CHECK (max_score >= 0),
    result_status     public.result_status NOT NULL DEFAULT 'pending_evaluation',
    overall_feedback  TEXT,
    evaluated_by      UUID REFERENCES public.faculty_profiles(user_id) ON DELETE SET NULL,
    evaluated_at      TIMESTAMPTZ,
    published_at      TIMESTAMPTZ,
    review_heard_at   TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Optional audit log for faculty exam-window simulation previews.
CREATE TABLE public.simulation_logs (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exam_id              UUID NOT NULL REFERENCES public.exams(id) ON DELETE CASCADE,
    faculty_id           UUID NOT NULL REFERENCES public.faculty_profiles(user_id) ON DELETE CASCADE,
    simulated_student_id UUID NOT NULL REFERENCES public.student_profiles(user_id) ON DELETE CASCADE,
    started_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at             TIMESTAMPTZ
);

-- ----------------------------------------------------------------------------
-- 5. Indexes
-- ----------------------------------------------------------------------------
CREATE INDEX idx_profiles_role_active ON public.profiles (role, is_active);
CREATE INDEX idx_student_profiles_course_id ON public.student_profiles (course_id);
CREATE INDEX idx_subjects_course_id ON public.subjects (course_id);
CREATE INDEX idx_subjects_faculty_id ON public.subjects (faculty_id);
CREATE INDEX idx_faculty_student_links_student_id ON public.faculty_student_links (student_id);
CREATE INDEX idx_student_subjects_subject_id ON public.student_subjects (subject_id);
CREATE INDEX idx_exams_faculty_status ON public.exams (faculty_id, status);
CREATE INDEX idx_exams_subject_id ON public.exams (subject_id);
CREATE INDEX idx_exams_schedule ON public.exams (scheduled_start, scheduled_end);
CREATE INDEX idx_exam_assignments_exam_id ON public.exam_assignments (exam_id);
CREATE INDEX idx_exam_assignments_course_id ON public.exam_assignments (course_id) WHERE course_id IS NOT NULL;
CREATE INDEX idx_exam_assignments_student_id ON public.exam_assignments (student_id) WHERE student_id IS NOT NULL;
CREATE UNIQUE INDEX uq_exam_assignments_exam_course
    ON public.exam_assignments (exam_id, course_id) WHERE course_id IS NOT NULL;
CREATE UNIQUE INDEX uq_exam_assignments_exam_student
    ON public.exam_assignments (exam_id, student_id) WHERE student_id IS NOT NULL;
CREATE INDEX idx_questions_exam_id ON public.questions (exam_id);
CREATE INDEX idx_question_options_question_id ON public.question_options (question_id);
CREATE INDEX idx_question_images_question_id ON public.question_images (question_id);
CREATE INDEX idx_question_images_verification ON public.question_images (verification_status);
CREATE INDEX idx_question_equations_question_id ON public.question_equations (question_id);
CREATE INDEX idx_question_equations_verification ON public.question_equations (verification_status);
CREATE INDEX idx_exam_files_exam_id ON public.exam_files (exam_id);
CREATE INDEX idx_accessibility_reports_exam_created
    ON public.accessibility_reports (exam_id, created_at DESC);
CREATE INDEX idx_accessibility_issues_report_severity
    ON public.accessibility_issues (report_id, severity, is_resolved);
CREATE INDEX idx_exam_attempts_student_id ON public.exam_attempts (student_id);
CREATE INDEX idx_exam_attempts_exam_status ON public.exam_attempts (exam_id, status);
CREATE INDEX idx_student_answers_attempt_id ON public.student_answers (attempt_id);
CREATE INDEX idx_results_student_status ON public.results (student_id, result_status);
CREATE INDEX idx_results_exam_id ON public.results (exam_id);
CREATE INDEX idx_simulation_logs_exam_faculty ON public.simulation_logs (exam_id, faculty_id);

-- ----------------------------------------------------------------------------
-- 6. updated_at Triggers (all mutable tables)
-- ----------------------------------------------------------------------------
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_faculty_profiles_updated_at
    BEFORE UPDATE ON public.faculty_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_courses_updated_at
    BEFORE UPDATE ON public.courses
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_student_profiles_updated_at
    BEFORE UPDATE ON public.student_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_student_accessibility_profiles_updated_at
    BEFORE UPDATE ON public.student_accessibility_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_subjects_updated_at
    BEFORE UPDATE ON public.subjects
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_exams_updated_at
    BEFORE UPDATE ON public.exams
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_questions_updated_at
    BEFORE UPDATE ON public.questions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_question_options_updated_at
    BEFORE UPDATE ON public.question_options
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_question_answer_keys_updated_at
    BEFORE UPDATE ON public.question_answer_keys
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_question_images_updated_at
    BEFORE UPDATE ON public.question_images
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_question_equations_updated_at
    BEFORE UPDATE ON public.question_equations
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_exam_files_updated_at
    BEFORE UPDATE ON public.exam_files
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_exam_attempts_updated_at
    BEFORE UPDATE ON public.exam_attempts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_student_answers_updated_at
    BEFORE UPDATE ON public.student_answers
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_results_updated_at
    BEFORE UPDATE ON public.results
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ----------------------------------------------------------------------------
-- 7. Enable Row Level Security (Baseline Policies — Non-Overlapping)
-- ----------------------------------------------------------------------------
-- Policies for question_answer_keys, student_answers, results,
-- accessibility_reports, accessibility_issues, courses (faculty),
-- faculty_profiles (student select), student SELECT on exam content tables,
-- and student exam_attempts policies are defined in:
--   202612290001_schema_security_corrections.sql
-- ----------------------------------------------------------------------------
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.faculty_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.student_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.student_accessibility_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subjects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.faculty_student_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.student_subjects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exams ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.question_options ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.question_answer_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.question_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.question_equations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.accessibility_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.accessibility_issues ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.exam_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.student_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.simulation_logs ENABLE ROW LEVEL SECURITY;

-- profiles (immutable privileged columns guarded by trigger in 202612290001)
CREATE POLICY profiles_self_select
    ON public.profiles FOR SELECT TO authenticated
    USING (id = auth.uid());

CREATE POLICY profiles_self_update
    ON public.profiles FOR UPDATE TO authenticated
    USING (id = auth.uid())
    WITH CHECK (id = auth.uid());

CREATE POLICY profiles_faculty_select_linked_students
    ON public.profiles FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = profiles.id
        )
    );

-- faculty_profiles (faculty_profiles_student_select added in 202612290001)
CREATE POLICY faculty_profiles_self_select
    ON public.faculty_profiles FOR SELECT TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY faculty_profiles_self_update
    ON public.faculty_profiles FOR UPDATE TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

-- student_profiles
CREATE POLICY student_profiles_self_select
    ON public.student_profiles FOR SELECT TO authenticated
    USING (user_id = auth.uid());

CREATE POLICY student_profiles_faculty_select_linked
    ON public.student_profiles FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = student_profiles.user_id
        )
    );

CREATE POLICY student_profiles_faculty_update_linked
    ON public.student_profiles FOR UPDATE TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = student_profiles.user_id
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = student_profiles.user_id
        )
    );

-- student_accessibility_profiles
CREATE POLICY accessibility_prefs_student_select
    ON public.student_accessibility_profiles FOR SELECT TO authenticated
    USING (student_id = auth.uid());

CREATE POLICY accessibility_prefs_student_update
    ON public.student_accessibility_profiles FOR UPDATE TO authenticated
    USING (student_id = auth.uid())
    WITH CHECK (student_id = auth.uid());

CREATE POLICY accessibility_prefs_faculty_select_linked
    ON public.student_accessibility_profiles FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = student_accessibility_profiles.student_id
        )
    );

CREATE POLICY accessibility_prefs_faculty_update_linked
    ON public.student_accessibility_profiles FOR UPDATE TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = student_accessibility_profiles.student_id
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = student_accessibility_profiles.student_id
        )
    );

-- courses (faculty policies added in 202612290001)
CREATE POLICY courses_student_select_enrolled
    ON public.courses FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.student_profiles AS sp
            WHERE sp.user_id = auth.uid()
              AND sp.course_id = courses.id
        )
    );

-- subjects
CREATE POLICY subjects_faculty_all
    ON public.subjects FOR ALL TO authenticated
    USING (faculty_id = auth.uid())
    WITH CHECK (faculty_id = auth.uid());

CREATE POLICY subjects_student_select_enrolled
    ON public.subjects FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.student_subjects AS ss
            WHERE ss.subject_id = subjects.id
              AND ss.student_id = auth.uid()
        )
    );

-- faculty_student_links
CREATE POLICY faculty_student_links_faculty_select
    ON public.faculty_student_links FOR SELECT TO authenticated
    USING (faculty_id = auth.uid());

CREATE POLICY faculty_student_links_faculty_insert
    ON public.faculty_student_links FOR INSERT TO authenticated
    WITH CHECK (faculty_id = auth.uid());

CREATE POLICY faculty_student_links_faculty_delete
    ON public.faculty_student_links FOR DELETE TO authenticated
    USING (faculty_id = auth.uid());

CREATE POLICY faculty_student_links_student_select
    ON public.faculty_student_links FOR SELECT TO authenticated
    USING (student_id = auth.uid());

-- student_subjects
CREATE POLICY student_subjects_student_select
    ON public.student_subjects FOR SELECT TO authenticated
    USING (student_id = auth.uid());

CREATE POLICY student_subjects_faculty_all
    ON public.student_subjects FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.subjects AS s
            WHERE s.id = student_subjects.subject_id
              AND s.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.subjects AS s
            WHERE s.id = student_subjects.subject_id
              AND s.faculty_id = auth.uid()
        )
    );

-- exams (publish gate trigger enforced in 202612290001)
CREATE POLICY exams_faculty_all
    ON public.exams FOR ALL TO authenticated
    USING (faculty_id = auth.uid())
    WITH CHECK (faculty_id = auth.uid());

CREATE POLICY exams_student_select_assigned_published
    ON public.exams FOR SELECT TO authenticated
    USING (
        status = 'published'::public.exam_status
        AND EXISTS (
            SELECT 1
            FROM public.exam_assignments AS ea
            LEFT JOIN public.student_profiles AS sp ON sp.user_id = auth.uid()
            WHERE ea.exam_id = exams.id
              AND (
                  ea.student_id = auth.uid()
                  OR (ea.course_id IS NOT NULL AND ea.course_id = sp.course_id)
              )
        )
    );

-- exam_assignments
CREATE POLICY exam_assignments_faculty_all
    ON public.exam_assignments FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = exam_assignments.exam_id
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = exam_assignments.exam_id
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY exam_assignments_student_select_own
    ON public.exam_assignments FOR SELECT TO authenticated
    USING (
        (
            student_id = auth.uid()
            OR EXISTS (
                SELECT 1
                FROM public.student_profiles AS sp
                WHERE sp.user_id = auth.uid()
                  AND sp.course_id = exam_assignments.course_id
            )
        )
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = exam_assignments.exam_id
              AND e.status = 'published'::public.exam_status
        )
    );

-- questions, question_options, question_images, question_equations
-- (faculty ownership here; window-gated student SELECT policies added in 202612290001)
CREATE POLICY questions_faculty_all
    ON public.questions FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = questions.exam_id
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = questions.exam_id
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY question_options_faculty_all
    ON public.question_options FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            JOIN public.exams AS e ON e.id = q.exam_id
            WHERE q.id = question_options.question_id
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            JOIN public.exams AS e ON e.id = q.exam_id
            WHERE q.id = question_options.question_id
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY question_images_faculty_all
    ON public.question_images FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            JOIN public.exams AS e ON e.id = q.exam_id
            WHERE q.id = question_images.question_id
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            JOIN public.exams AS e ON e.id = q.exam_id
            WHERE q.id = question_images.question_id
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY question_equations_faculty_all
    ON public.question_equations FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            JOIN public.exams AS e ON e.id = q.exam_id
            WHERE q.id = question_equations.question_id
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            JOIN public.exams AS e ON e.id = q.exam_id
            WHERE q.id = question_equations.question_id
              AND e.faculty_id = auth.uid()
        )
    );

-- exam_files (faculty own exams only; students have no access)
CREATE POLICY exam_files_faculty_all
    ON public.exam_files FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = exam_files.exam_id
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = exam_files.exam_id
              AND e.faculty_id = auth.uid()
        )
    );

-- exam_attempts (faculty SELECT here; student policies & column guard added in 202612290001)
CREATE POLICY exam_attempts_faculty_select
    ON public.exam_attempts FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = exam_attempts.exam_id
              AND e.faculty_id = auth.uid()
        )
    );

-- simulation_logs (faculty own preview logs only; students have no access)
CREATE POLICY simulation_logs_faculty_select
    ON public.simulation_logs FOR SELECT TO authenticated
    USING (
        faculty_id = auth.uid()
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = simulation_logs.exam_id
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY simulation_logs_faculty_insert
    ON public.simulation_logs FOR INSERT TO authenticated
    WITH CHECK (
        faculty_id = auth.uid()
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id = simulation_logs.exam_id
              AND e.faculty_id = auth.uid()
        )
        AND EXISTS (
            SELECT 1
            FROM public.faculty_student_links AS fsl
            WHERE fsl.faculty_id = auth.uid()
              AND fsl.student_id = simulation_logs.simulated_student_id
        )
    );

CREATE POLICY simulation_logs_faculty_update
    ON public.simulation_logs FOR UPDATE TO authenticated
    USING (faculty_id = auth.uid())
    WITH CHECK (faculty_id = auth.uid());

-- ----------------------------------------------------------------------------
-- 8. Private Supabase Storage Buckets & Defense-in-Depth Policies
-- ----------------------------------------------------------------------------
-- Path conventions (compared safely as TEXT to avoid invalid UUID cast errors):
--   exam-source-papers/{exam_id}/{filename}
--   exam-question-images/{exam_id}/{question_id}/{filename}
--   student-answer-sheets/{exam_id}/{student_id}/{filename}
-- Note: FastAPI should still serve downloads via short-lived signed URLs.
-- ----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    (
        'exam-source-papers',
        'exam-source-papers',
        false,
        52428800,
        ARRAY[
            'application/pdf',
            'application/msword',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        ]
    ),
    (
        'exam-question-images',
        'exam-question-images',
        false,
        10485760,
        ARRAY['image/png', 'image/jpeg', 'image/webp', 'image/svg+xml']
    ),
    (
        'student-answer-sheets',
        'student-answer-sheets',
        false,
        26214400,
        ARRAY['application/pdf']
    )
ON CONFLICT (id) DO NOTHING;

-- exam-source-papers: owning faculty only
CREATE POLICY storage_source_papers_faculty_all
    ON storage.objects FOR ALL TO authenticated
    USING (
        bucket_id = 'exam-source-papers'
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        bucket_id = 'exam-source-papers'
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND e.faculty_id = auth.uid()
        )
    );

-- exam-question-images: owning faculty manage; assigned students read inside window
-- (or with existing attempt / published result)
CREATE POLICY storage_question_images_faculty_all
    ON storage.objects FOR ALL TO authenticated
    USING (
        bucket_id = 'exam-question-images'
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND e.faculty_id = auth.uid()
        )
    )
    WITH CHECK (
        bucket_id = 'exam-question-images'
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY storage_question_images_student_select
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id = 'exam-question-images'
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            JOIN public.exam_assignments AS ea ON ea.exam_id = e.id
            LEFT JOIN public.student_profiles AS sp ON sp.user_id = auth.uid()
            WHERE e.id::text = (storage.foldername(name))[1]
              AND e.status = 'published'::public.exam_status
              AND (
                  ea.student_id = auth.uid()
                  OR (ea.course_id IS NOT NULL AND ea.course_id = sp.course_id)
              )
              AND (
                  (
                      e.scheduled_start IS NOT NULL
                      AND now() >= e.scheduled_start
                      AND (e.scheduled_end IS NULL OR now() <= e.scheduled_end)
                  )
                  OR EXISTS (
                      SELECT 1
                      FROM public.exam_attempts AS a
                      WHERE a.exam_id = e.id
                        AND a.student_id = auth.uid()
                  )
                  OR EXISTS (
                      SELECT 1
                      FROM public.results AS r
                      WHERE r.exam_id = e.id
                        AND r.student_id = auth.uid()
                        AND r.result_status = 'published'::public.result_status
                  )
              )
        )
    );

-- student-answer-sheets: owning faculty read; owning student read once published;
-- writes are performed strictly by the backend service role.
CREATE POLICY storage_answer_sheets_faculty_select
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id = 'student-answer-sheets'
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND e.faculty_id = auth.uid()
        )
    );

CREATE POLICY storage_answer_sheets_student_select
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id = 'student-answer-sheets'
        AND (storage.foldername(name))[2] = auth.uid()::text
        AND EXISTS (
            SELECT 1
            FROM public.results AS r
            WHERE r.exam_id::text = (storage.foldername(name))[1]
              AND r.student_id = auth.uid()
              AND r.result_status = 'published'::public.result_status
        )
    );

COMMIT;
