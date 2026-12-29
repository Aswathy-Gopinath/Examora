-- ============================================================================
-- Examora Database Schema — Targeted Security & Integrity Corrections
-- ============================================================================
-- Purpose: Delta migration applying ONLY the 7 reviewed schema and RLS fixes.
-- Status : NOT EXECUTED. Run AFTER the base Examora schema tables exist
--          (PostgreSQL 15+ required for column-list ON DELETE SET NULL).
-- ============================================================================

BEGIN;

-- ----------------------------------------------------------------------------
-- 1. Fix exam_files.uploaded_by NOT NULL vs ON DELETE SET NULL conflict
-- ----------------------------------------------------------------------------
ALTER TABLE public.exam_files
    ALTER COLUMN uploaded_by DROP NOT NULL;

-- Ensure FK explicitly uses ON DELETE SET NULL (idempotent replacement).
ALTER TABLE public.exam_files
    DROP CONSTRAINT IF EXISTS exam_files_uploaded_by_fkey;

ALTER TABLE public.exam_files
    ADD CONSTRAINT exam_files_uploaded_by_fkey
    FOREIGN KEY (uploaded_by)
    REFERENCES public.profiles(id)
    ON DELETE SET NULL;

-- ----------------------------------------------------------------------------
-- 4. Ensure question_answer_keys.correct_option_id belongs to same question
-- ----------------------------------------------------------------------------
ALTER TABLE public.question_options
    DROP CONSTRAINT IF EXISTS uq_question_options_id_question;

ALTER TABLE public.question_options
    ADD CONSTRAINT uq_question_options_id_question
    UNIQUE (id, question_id);

ALTER TABLE public.question_answer_keys
    DROP CONSTRAINT IF EXISTS question_answer_keys_correct_option_id_fkey;

ALTER TABLE public.question_answer_keys
    DROP CONSTRAINT IF EXISTS fk_answer_key_option_same_question;

ALTER TABLE public.question_answer_keys
    ADD CONSTRAINT fk_answer_key_option_same_question
    FOREIGN KEY (correct_option_id, question_id)
    REFERENCES public.question_options (id, question_id)
    MATCH SIMPLE
    ON DELETE SET NULL (correct_option_id);

-- ----------------------------------------------------------------------------
-- 5. Ensure results.(exam_id, student_id) match the referenced exam_attempts
-- ----------------------------------------------------------------------------
ALTER TABLE public.exam_attempts
    DROP CONSTRAINT IF EXISTS uq_exam_attempts_id_exam_student;

ALTER TABLE public.exam_attempts
    ADD CONSTRAINT uq_exam_attempts_id_exam_student
    UNIQUE (id, exam_id, student_id);

ALTER TABLE public.results
    DROP CONSTRAINT IF EXISTS results_attempt_id_fkey;

ALTER TABLE public.results
    DROP CONSTRAINT IF EXISTS fk_results_matches_attempt;

ALTER TABLE public.results
    ADD CONSTRAINT fk_results_matches_attempt
    FOREIGN KEY (attempt_id, exam_id, student_id)
    REFERENCES public.exam_attempts (id, exam_id, student_id)
    ON DELETE CASCADE;

-- ----------------------------------------------------------------------------
-- 7a. Hardened SECURITY DEFINER helper functions (fixed search_path)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS public.user_role
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT p.role
    FROM public.profiles AS p
    WHERE p.id = auth.uid()
      AND p.is_active = true;
$$;

CREATE OR REPLACE FUNCTION public.is_faculty_of_student(target_student_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.faculty_student_links AS fsl
        WHERE fsl.faculty_id = auth.uid()
          AND fsl.student_id = target_student_id
    )
    AND public.current_user_role() = 'faculty'::public.user_role;
$$;

CREATE OR REPLACE FUNCTION public.is_faculty_owner_of_exam(target_exam_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.exams AS e
        WHERE e.id = target_exam_id
          AND e.faculty_id = auth.uid()
    )
    AND public.current_user_role() = 'faculty'::public.user_role;
$$;

CREATE OR REPLACE FUNCTION public.is_student_assigned_exam(target_exam_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.exams AS e
        JOIN public.exam_assignments AS ea ON ea.exam_id = e.id
        LEFT JOIN public.student_profiles AS sp ON sp.user_id = auth.uid()
        WHERE e.id = target_exam_id
          AND e.status = 'published'::public.exam_status
          AND (
              ea.student_id = auth.uid()
              OR (ea.course_id IS NOT NULL AND ea.course_id = sp.course_id)
          )
    )
    AND public.current_user_role() = 'student'::public.user_role;
$$;

CREATE OR REPLACE FUNCTION public.can_student_access_exam_content(target_exam_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT public.is_student_assigned_exam(target_exam_id)
       AND (
           EXISTS (
               SELECT 1
               FROM public.exams AS e
               WHERE e.id = target_exam_id
                 AND e.scheduled_start IS NOT NULL
                 AND now() >= e.scheduled_start
                 AND (e.scheduled_end IS NULL OR now() <= e.scheduled_end)
           )
           OR EXISTS (
               SELECT 1
               FROM public.exam_attempts AS a
               WHERE a.exam_id = target_exam_id
                 AND a.student_id = auth.uid()
           )
           OR EXISTS (
               SELECT 1
               FROM public.results AS r
               WHERE r.exam_id = target_exam_id
                 AND r.student_id = auth.uid()
                 AND r.result_status = 'published'::public.result_status
           )
       );
$$;

REVOKE ALL ON FUNCTION public.current_user_role() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.is_faculty_of_student(UUID) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.is_faculty_owner_of_exam(UUID) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.is_student_assigned_exam(UUID) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.can_student_access_exam_content(UUID) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION public.current_user_role() TO authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.is_faculty_of_student(UUID) TO authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.is_faculty_owner_of_exam(UUID) TO authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.is_student_assigned_exam(UUID) TO authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.can_student_access_exam_content(UUID) TO authenticated, service_role;

-- ----------------------------------------------------------------------------
-- 2 & 3. Protect student_answers grading columns & enforce same-exam integrity
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.enforce_student_answer_security()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_attempt_exam_id UUID;
    v_attempt_student_id UUID;
    v_attempt_status public.attempt_status;
    v_attempt_expires_at TIMESTAMPTZ;
    v_question_exam_id UUID;
    v_option_question_id UUID;
    v_is_service_role BOOLEAN;
    v_role public.user_role;
BEGIN
    v_is_service_role := (COALESCE(auth.role(), '') = 'service_role');
    v_role := public.current_user_role();

    -- Correction 3: Question must belong to the same exam as the attempt.
    SELECT a.exam_id, a.student_id, a.status, a.expires_at
      INTO v_attempt_exam_id, v_attempt_student_id, v_attempt_status, v_attempt_expires_at
    FROM public.exam_attempts AS a
    WHERE a.id = NEW.attempt_id;

    IF v_attempt_exam_id IS NULL THEN
        RAISE EXCEPTION 'Referenced exam attempt does not exist.';
    END IF;

    SELECT q.exam_id
      INTO v_question_exam_id
    FROM public.questions AS q
    WHERE q.id = NEW.question_id;

    IF v_question_exam_id IS NULL THEN
        RAISE EXCEPTION 'Referenced question does not exist.';
    END IF;

    IF v_attempt_exam_id <> v_question_exam_id THEN
        RAISE EXCEPTION 'Question % does not belong to the same exam as attempt %.',
            NEW.question_id, NEW.attempt_id;
    END IF;

    -- Also verify selected MCQ option belongs to the referenced question.
    IF NEW.selected_option_id IS NOT NULL THEN
        SELECT qo.question_id
          INTO v_option_question_id
        FROM public.question_options AS qo
        WHERE qo.id = NEW.selected_option_id;

        IF v_option_question_id IS NULL OR v_option_question_id <> NEW.question_id THEN
            RAISE EXCEPTION 'Selected option % does not belong to question %.',
                NEW.selected_option_id, NEW.question_id;
        END IF;
    END IF;

    -- Correction 2: Students cannot modify grading columns or closed attempts.
    IF NOT v_is_service_role AND v_role = 'student'::public.user_role THEN
        IF v_attempt_student_id <> auth.uid() THEN
            RAISE EXCEPTION 'Students may only submit answers for their own attempts.';
        END IF;

        IF v_attempt_status <> 'in_progress'::public.attempt_status
           OR now() >= v_attempt_expires_at THEN
            RAISE EXCEPTION 'Cannot modify answers after the attempt is closed or expired.';
        END IF;

        IF TG_OP = 'INSERT' THEN
            IF NEW.is_correct IS NOT NULL
               OR NEW.marks_awarded IS NOT NULL
               OR NEW.faculty_feedback IS NOT NULL
               OR NEW.graded_by IS NOT NULL
               OR NEW.graded_at IS NOT NULL THEN
                RAISE EXCEPTION 'Students are not allowed to set grading fields.';
            END IF;
        ELSIF TG_OP = 'UPDATE' THEN
            IF NEW.attempt_id IS DISTINCT FROM OLD.attempt_id
               OR NEW.question_id IS DISTINCT FROM OLD.question_id THEN
                RAISE EXCEPTION 'Students cannot reassign an answer to a different attempt or question.';
            END IF;

            IF NEW.is_correct IS DISTINCT FROM OLD.is_correct
               OR NEW.marks_awarded IS DISTINCT FROM OLD.marks_awarded
               OR NEW.faculty_feedback IS DISTINCT FROM OLD.faculty_feedback
               OR NEW.graded_by IS DISTINCT FROM OLD.graded_by
               OR NEW.graded_at IS DISTINCT FROM OLD.graded_at THEN
                RAISE EXCEPTION 'Students are not allowed to modify grading fields.';
            END IF;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_enforce_student_answer_security ON public.student_answers;
CREATE TRIGGER trg_enforce_student_answer_security
    BEFORE INSERT OR UPDATE ON public.student_answers
    FOR EACH ROW
    EXECUTE FUNCTION public.enforce_student_answer_security();

-- Prevent direct profile privilege escalation (role, is_active, etc.).
CREATE OR REPLACE FUNCTION public.protect_profile_immutable_columns()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NOT NULL
       AND COALESCE(auth.role(), '') <> 'service_role'
       AND COALESCE(public.current_user_role()::text, '') <> 'admin' THEN
        IF NEW.role IS DISTINCT FROM OLD.role
           OR NEW.is_active IS DISTINCT FROM OLD.is_active
           OR NEW.email IS DISTINCT FROM OLD.email
           OR NEW.created_by IS DISTINCT FROM OLD.created_by
           OR NEW.must_change_password IS DISTINCT FROM OLD.must_change_password THEN
            RAISE EXCEPTION 'Privileged profile fields can only be changed by an admin or backend service.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_protect_profile_immutable_columns ON public.profiles;
CREATE TRIGGER trg_protect_profile_immutable_columns
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.protect_profile_immutable_columns();

-- Prevent students from tampering with exam attempt ownership, timer, or PDF path.
CREATE OR REPLACE FUNCTION public.protect_exam_attempt_columns()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NOT NULL
       AND COALESCE(auth.role(), '') <> 'service_role'
       AND public.current_user_role() = 'student'::public.user_role THEN
        IF NEW.exam_id IS DISTINCT FROM OLD.exam_id
           OR NEW.student_id IS DISTINCT FROM OLD.student_id
           OR NEW.started_at IS DISTINCT FROM OLD.started_at
           OR NEW.expires_at IS DISTINCT FROM OLD.expires_at
           OR NEW.answer_sheet_pdf_path IS DISTINCT FROM OLD.answer_sheet_pdf_path THEN
            RAISE EXCEPTION 'Students cannot modify protected attempt fields.';
        END IF;

        IF OLD.status <> 'in_progress'::public.attempt_status
           OR now() >= OLD.expires_at THEN
            RAISE EXCEPTION 'Attempt is already closed or expired.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_protect_exam_attempt_columns ON public.exam_attempts;
CREATE TRIGGER trg_protect_exam_attempt_columns
    BEFORE UPDATE ON public.exam_attempts
    FOR EACH ROW
    EXECUTE FUNCTION public.protect_exam_attempt_columns();

-- ----------------------------------------------------------------------------
-- 6. Enforce 97–98% accessibility publish gate & critical blockers on backend/DB
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.enforce_exam_publish_gate()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_report public.accessibility_reports%ROWTYPE;
    v_unresolved_critical INT;
    v_unverified_images INT;
    v_unverified_equations INT;
    v_missing_mcq_keys INT;
    v_color_blocker INT;
BEGIN
    -- Prevent non-service-role callers from forging cached audit summary columns.
    IF auth.uid() IS NOT NULL
       AND COALESCE(auth.role(), '') <> 'service_role'
       AND TG_OP = 'UPDATE' THEN
        IF NEW.latest_accessibility_score IS DISTINCT FROM OLD.latest_accessibility_score
           OR NEW.critical_issue_count IS DISTINCT FROM OLD.critical_issue_count THEN
            RAISE EXCEPTION 'Accessibility score summaries can only be updated by the backend scoring engine.';
        END IF;
    END IF;

    -- Enforce threshold bounds (97.00–98.00) and gate whenever publishing.
    IF NEW.status = 'published'::public.exam_status
       AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM 'published'::public.exam_status) THEN

        IF NEW.publish_threshold < 97.00 OR NEW.publish_threshold > 98.00 THEN
            RAISE EXCEPTION 'Exam publish threshold must be between 97.00 and 98.00.';
        END IF;

        -- Latest audit snapshot must exist and meet threshold with zero blockers.
        SELECT r.*
          INTO v_report
        FROM public.accessibility_reports AS r
        WHERE r.exam_id = NEW.id
        ORDER BY r.created_at DESC
        LIMIT 1;

        IF v_report.id IS NULL THEN
            RAISE EXCEPTION 'Exam cannot be published without a completed accessibility audit report.';
        END IF;

        SELECT COUNT(*)
          INTO v_unresolved_critical
        FROM public.accessibility_issues AS i
        WHERE i.report_id = v_report.id
          AND i.severity = 'critical'
          AND i.is_resolved = false;

        IF v_report.overall_score < NEW.publish_threshold
           OR v_report.critical_issue_count > 0
           OR v_unresolved_critical > 0
           OR v_report.publish_eligible IS NOT TRUE THEN
            RAISE EXCEPTION 'Exam cannot be published: score (%) is below threshold (%) or unresolved critical accessibility issues exist.',
                v_report.overall_score, NEW.publish_threshold;
        END IF;

        -- Live DB integrity checks so stale audit rows cannot bypass publish rules.
        SELECT COUNT(*)
          INTO v_unverified_images
        FROM public.question_images AS qi
        JOIN public.questions AS q ON q.id = qi.question_id
        WHERE q.exam_id = NEW.id
          AND qi.verification_status <> 'verified'::public.verification_status;

        IF v_unverified_images > 0 THEN
            RAISE EXCEPTION 'Exam cannot be published: % image description(s) are not faculty-verified.',
                v_unverified_images;
        END IF;

        SELECT COUNT(*)
          INTO v_unverified_equations
        FROM public.question_equations AS qe
        JOIN public.questions AS q ON q.id = qe.question_id
        WHERE q.exam_id = NEW.id
          AND (
              qe.verification_status <> 'verified'::public.verification_status
              OR qe.compile_error IS NOT NULL
          );

        IF v_unverified_equations > 0 THEN
            RAISE EXCEPTION 'Exam cannot be published: % math equation(s) are unverified or contain compile errors.',
                v_unverified_equations;
        END IF;

        SELECT COUNT(*)
          INTO v_missing_mcq_keys
        FROM public.questions AS q
        LEFT JOIN public.question_answer_keys AS qak ON qak.question_id = q.id
        WHERE q.exam_id = NEW.id
          AND q.question_type = 'mcq'::public.question_type
          AND qak.correct_option_id IS NULL;

        IF v_missing_mcq_keys > 0 THEN
            RAISE EXCEPTION 'Exam cannot be published: % MCQ question(s) are missing a correct answer key.',
                v_missing_mcq_keys;
        END IF;

        SELECT COUNT(*)
          INTO v_color_blocker
        FROM public.question_images AS qi
        JOIN public.questions AS q ON q.id = qi.question_id
        WHERE q.exam_id = NEW.id
          AND qi.color_safety_status = 'confirmed_issue'::public.color_safety_status
          AND EXISTS (
              SELECT 1
              FROM public.exam_assignments AS ea
              LEFT JOIN public.student_profiles AS sp ON sp.course_id = ea.course_id
              JOIN public.student_accessibility_profiles AS sap
                ON sap.student_id = COALESCE(ea.student_id, sp.user_id)
              WHERE ea.exam_id = NEW.id
                AND sap.blindness_type IN (
                    'colorblind_protanopia'::public.blindness_type,
                    'colorblind_deuteranopia'::public.blindness_type,
                    'colorblind_tritanopia'::public.blindness_type,
                    'achromatopsia'::public.blindness_type,
                    'low_vision_and_colorblind'::public.blindness_type
                )
          );

        IF v_color_blocker > 0 THEN
            RAISE EXCEPTION 'Exam cannot be published: % confirmed color-reliant diagram(s) affect assigned colorblind students.',
                v_color_blocker;
        END IF;

        -- Sync authoritative values from the latest report.
        NEW.latest_accessibility_score := v_report.overall_score;
        NEW.critical_issue_count := 0;
        NEW.published_at := COALESCE(NEW.published_at, now());
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_enforce_exam_publish_gate ON public.exams;
CREATE TRIGGER trg_enforce_exam_publish_gate
    BEFORE INSERT OR UPDATE ON public.exams
    FOR EACH ROW
    EXECUTE FUNCTION public.enforce_exam_publish_gate();

-- ----------------------------------------------------------------------------
-- 7b. Revoke anonymous access & harden RLS policies
-- ----------------------------------------------------------------------------
REVOKE ALL ON public.profiles,
    public.faculty_profiles,
    public.student_profiles,
    public.student_accessibility_profiles,
    public.courses,
    public.subjects,
    public.faculty_student_links,
    public.student_subjects,
    public.exams,
    public.exam_assignments,
    public.questions,
    public.question_options,
    public.question_answer_keys,
    public.question_images,
    public.question_equations,
    public.exam_files,
    public.accessibility_reports,
    public.accessibility_issues,
    public.exam_attempts,
    public.student_answers,
    public.results,
    public.simulation_logs
FROM anon;

-- Ensure RLS is enabled on every table.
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

-- question_answer_keys: strictly NO student access (faculty own exams + admin only).
DROP POLICY IF EXISTS answer_keys_student_select ON public.question_answer_keys;
DROP POLICY IF EXISTS answer_keys_faculty_all ON public.question_answer_keys;
DROP POLICY IF EXISTS answer_keys_admin_all ON public.question_answer_keys;

CREATE POLICY answer_keys_faculty_all
    ON public.question_answer_keys
    FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            WHERE q.id = question_answer_keys.question_id
              AND public.is_faculty_owner_of_exam(q.exam_id)
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            WHERE q.id = question_answer_keys.question_id
              AND public.is_faculty_owner_of_exam(q.exam_id)
        )
    );

CREATE POLICY answer_keys_admin_all
    ON public.question_answer_keys
    FOR ALL
    TO authenticated
    USING (public.current_user_role() = 'admin'::public.user_role)
    WITH CHECK (public.current_user_role() = 'admin'::public.user_role);

-- faculty_profiles: students see only faculty teaching their subjects/assigned exams.
DROP POLICY IF EXISTS faculty_profiles_student_select ON public.faculty_profiles;
CREATE POLICY faculty_profiles_student_select
    ON public.faculty_profiles
    FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() = 'student'::public.user_role
        AND (
            EXISTS (
                SELECT 1
                FROM public.subjects AS s
                JOIN public.student_subjects AS ss ON ss.subject_id = s.id
                WHERE s.faculty_id = faculty_profiles.user_id
                  AND ss.student_id = auth.uid()
            )
            OR EXISTS (
                SELECT 1
                FROM public.exams AS e
                WHERE e.faculty_id = faculty_profiles.user_id
                  AND public.is_student_assigned_exam(e.id)
            )
        )
    );

-- courses: faculty manage only courses they created; view courses tied to their subjects.
DROP POLICY IF EXISTS courses_faculty_all ON public.courses;
DROP POLICY IF EXISTS courses_faculty_select ON public.courses;
DROP POLICY IF EXISTS courses_faculty_write ON public.courses;

CREATE POLICY courses_faculty_select
    ON public.courses
    FOR SELECT
    TO authenticated
    USING (
        public.current_user_role() = 'faculty'::public.user_role
        AND (
            created_by = auth.uid()
            OR EXISTS (
                SELECT 1
                FROM public.subjects AS s
                WHERE s.course_id = courses.id
                  AND s.faculty_id = auth.uid()
            )
        )
    );

CREATE POLICY courses_faculty_write
    ON public.courses
    FOR ALL
    TO authenticated
    USING (
        public.current_user_role() = 'faculty'::public.user_role
        AND created_by = auth.uid()
    )
    WITH CHECK (
        public.current_user_role() = 'faculty'::public.user_role
        AND created_by = auth.uid()
    );

-- Exam content tables: students can read ONLY assigned published exams inside the
-- scheduled window (or after starting / published result for review).
DROP POLICY IF EXISTS questions_student_select ON public.questions;
CREATE POLICY questions_student_select
    ON public.questions
    FOR SELECT
    TO authenticated
    USING (public.can_student_access_exam_content(exam_id));

DROP POLICY IF EXISTS question_options_student_select ON public.question_options;
CREATE POLICY question_options_student_select
    ON public.question_options
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            WHERE q.id = question_options.question_id
              AND public.can_student_access_exam_content(q.exam_id)
        )
    );

DROP POLICY IF EXISTS question_images_student_select ON public.question_images;
CREATE POLICY question_images_student_select
    ON public.question_images
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            WHERE q.id = question_images.question_id
              AND public.can_student_access_exam_content(q.exam_id)
        )
    );

DROP POLICY IF EXISTS question_equations_student_select ON public.question_equations;
CREATE POLICY question_equations_student_select
    ON public.question_equations
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.questions AS q
            WHERE q.id = question_equations.question_id
              AND public.can_student_access_exam_content(q.exam_id)
        )
    );

-- student_answers: strict student ownership + active attempt; no student DELETE.
DROP POLICY IF EXISTS student_answers_student_select ON public.student_answers;
DROP POLICY IF EXISTS student_answers_student_insert ON public.student_answers;
DROP POLICY IF EXISTS student_answers_student_update ON public.student_answers;
DROP POLICY IF EXISTS student_answers_faculty_select ON public.student_answers;
DROP POLICY IF EXISTS student_answers_faculty_update ON public.student_answers;

CREATE POLICY student_answers_student_select
    ON public.student_answers
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND a.student_id = auth.uid()
        )
    );

CREATE POLICY student_answers_student_insert
    ON public.student_answers
    FOR INSERT
    TO authenticated
    WITH CHECK (
        public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND a.student_id = auth.uid()
              AND a.status = 'in_progress'::public.attempt_status
              AND now() < a.expires_at
        )
    );

CREATE POLICY student_answers_student_update
    ON public.student_answers
    FOR UPDATE
    TO authenticated
    USING (
        public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND a.student_id = auth.uid()
              AND a.status = 'in_progress'::public.attempt_status
              AND now() < a.expires_at
        )
    )
    WITH CHECK (
        public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND a.student_id = auth.uid()
              AND a.status = 'in_progress'::public.attempt_status
              AND now() < a.expires_at
        )
    );

CREATE POLICY student_answers_faculty_select
    ON public.student_answers
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND public.is_faculty_owner_of_exam(a.exam_id)
        )
    );

CREATE POLICY student_answers_faculty_update
    ON public.student_answers
    FOR UPDATE
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND public.is_faculty_owner_of_exam(a.exam_id)
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.id = student_answers.attempt_id
              AND public.is_faculty_owner_of_exam(a.exam_id)
        )
    );

-- results: students read strictly their own PUBLISHED results; faculty own exams only.
DROP POLICY IF EXISTS results_student_select ON public.results;
DROP POLICY IF EXISTS results_faculty_select ON public.results;
DROP POLICY IF EXISTS results_faculty_update ON public.results;

CREATE POLICY results_student_select
    ON public.results
    FOR SELECT
    TO authenticated
    USING (
        student_id = auth.uid()
        AND result_status = 'published'::public.result_status
    );

CREATE POLICY results_faculty_select
    ON public.results
    FOR SELECT
    TO authenticated
    USING (public.is_faculty_owner_of_exam(exam_id));

CREATE POLICY results_faculty_update
    ON public.results
    FOR UPDATE
    TO authenticated
    USING (public.is_faculty_owner_of_exam(exam_id))
    WITH CHECK (public.is_faculty_owner_of_exam(exam_id));

-- accessibility_reports & accessibility_issues: read-only for owning faculty;
-- writes performed strictly by FastAPI scoring engine (service_role).
DROP POLICY IF EXISTS accessibility_reports_faculty_all ON public.accessibility_reports;
DROP POLICY IF EXISTS accessibility_reports_faculty_select ON public.accessibility_reports;
DROP POLICY IF EXISTS accessibility_issues_faculty_all ON public.accessibility_issues;
DROP POLICY IF EXISTS accessibility_issues_faculty_select ON public.accessibility_issues;

CREATE POLICY accessibility_reports_faculty_select
    ON public.accessibility_reports
    FOR SELECT
    TO authenticated
    USING (public.is_faculty_owner_of_exam(exam_id));

CREATE POLICY accessibility_issues_faculty_select
    ON public.accessibility_issues
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.accessibility_reports AS r
            WHERE r.id = accessibility_issues.report_id
              AND public.is_faculty_owner_of_exam(r.exam_id)
        )
    );

-- exam_attempts: remove direct student INSERT (create via backend for timer integrity);
-- keep student SELECT/UPDATE restricted to own active attempt.
DROP POLICY IF EXISTS exam_attempts_student_insert ON public.exam_attempts;
DROP POLICY IF EXISTS exam_attempts_student_select ON public.exam_attempts;
DROP POLICY IF EXISTS exam_attempts_student_update ON public.exam_attempts;

CREATE POLICY exam_attempts_student_select
    ON public.exam_attempts
    FOR SELECT
    TO authenticated
    USING (student_id = auth.uid());

CREATE POLICY exam_attempts_student_update
    ON public.exam_attempts
    FOR UPDATE
    TO authenticated
    USING (
        student_id = auth.uid()
        AND status = 'in_progress'::public.attempt_status
        AND now() < expires_at
    )
    WITH CHECK (
        student_id = auth.uid()
        AND status = 'in_progress'::public.attempt_status
    );

COMMIT;
