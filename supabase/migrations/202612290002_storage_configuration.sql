-- ============================================================================
-- Examora Supabase Storage Configuration & Hardened RLS Policies
-- ============================================================================
-- File   : supabase/migrations/202612290002_storage_configuration.sql
-- Order  : Run AFTER 202612290000_initial_schema.sql and
--          202612290001_schema_security_corrections.sql.
-- Status : NOT EXECUTED. Review before running in Supabase SQL Editor.
--
-- Compatibility & Non-Duplication:
--   * Preserves existing buckets created in 202612290000 and enforces private
--     settings idempotently (public = false).
--   * Keeps existing storage_source_papers_faculty_all and
--     storage_question_images_faculty_all policies from 202612290000 without
--     duplicating them.
--   * Replaces only policies that require updated access rules and adds
--     student answer-sheet upload/update policies plus admin access.
--   * Uses public.current_user_role(), public.is_faculty_owner_of_exam(), and
--     public.can_student_access_exam_content() defined in 202612290001.
--
-- Path Conventions (compared as TEXT to avoid invalid UUID cast errors):
--   exam-source-papers/{exam_id}/{filename}
--   exam-question-images/{exam_id}/{question_id}/{filename}
--   student-answer-sheets/{exam_id}/{student_id}/{filename}
-- ============================================================================

BEGIN;

-- ----------------------------------------------------------------------------
-- 1. Enforce Private Buckets, Size Limits & Safe MIME Types
-- ----------------------------------------------------------------------------
-- Security hardening: image/svg+xml removed from exam-question-images to
-- prevent stored-XSS script execution if an uploaded SVG is opened directly.
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    (
        'exam-source-papers',
        'exam-source-papers',
        false,
        52428800, -- 50 MB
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
        10485760, -- 10 MB
        ARRAY['image/png', 'image/jpeg', 'image/webp']
    ),
    (
        'student-answer-sheets',
        'student-answer-sheets',
        false,
        26214400, -- 25 MB
        ARRAY['application/pdf']
    )
ON CONFLICT (id) DO UPDATE
SET
    public             = false,
    file_size_limit    = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- ----------------------------------------------------------------------------
-- 2. exam-question-images: Tighten Student SELECT Using Helper + Path Validation
-- ----------------------------------------------------------------------------
-- Note: storage_source_papers_faculty_all and storage_question_images_faculty_all
--       already exist from 202612290000_initial_schema.sql.
DROP POLICY IF EXISTS storage_question_images_student_select ON storage.objects;

CREATE POLICY storage_question_images_student_select
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id = 'exam-question-images'
        AND array_length(storage.foldername(name), 1) = 2
        AND EXISTS (
            SELECT 1
            FROM public.questions AS q
            WHERE q.id::text = (storage.foldername(name))[2]
              AND q.exam_id::text = (storage.foldername(name))[1]
              AND public.can_student_access_exam_content(q.exam_id)
        )
    );

-- ----------------------------------------------------------------------------
-- 3. student-answer-sheets: Faculty Full Management for Owned Exams
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS storage_answer_sheets_faculty_select ON storage.objects;
DROP POLICY IF EXISTS storage_answer_sheets_faculty_all ON storage.objects;

CREATE POLICY storage_answer_sheets_faculty_all
    ON storage.objects FOR ALL TO authenticated
    USING (
        bucket_id = 'student-answer-sheets'
        AND array_length(storage.foldername(name), 1) = 2
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND public.is_faculty_owner_of_exam(e.id)
        )
    )
    WITH CHECK (
        bucket_id = 'student-answer-sheets'
        AND array_length(storage.foldername(name), 1) = 2
        AND EXISTS (
            SELECT 1
            FROM public.exams AS e
            WHERE e.id::text = (storage.foldername(name))[1]
              AND public.is_faculty_owner_of_exam(e.id)
        )
    );

-- ----------------------------------------------------------------------------
-- 4. student-answer-sheets: Student Own Access & Active-Attempt Upload/Update
-- ----------------------------------------------------------------------------
-- Students can read only their own answer sheets for exams they attempted.
-- Students can upload/replace only inside {exam_id}/{auth.uid()}/{filename}
-- while their attempt is active (in_progress and before expires_at).
-- No student DELETE policy is granted (prevents deleting submitted sheets).
DROP POLICY IF EXISTS storage_answer_sheets_student_select ON storage.objects;
DROP POLICY IF EXISTS storage_answer_sheets_student_insert ON storage.objects;
DROP POLICY IF EXISTS storage_answer_sheets_student_update ON storage.objects;

CREATE POLICY storage_answer_sheets_student_select
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id = 'student-answer-sheets'
        AND array_length(storage.foldername(name), 1) = 2
        AND (storage.foldername(name))[2] = auth.uid()::text
        AND public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.exam_id::text = (storage.foldername(name))[1]
              AND a.student_id = auth.uid()
        )
    );

CREATE POLICY storage_answer_sheets_student_insert
    ON storage.objects FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id = 'student-answer-sheets'
        AND array_length(storage.foldername(name), 1) = 2
        AND (storage.foldername(name))[2] = auth.uid()::text
        AND public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.exam_id::text = (storage.foldername(name))[1]
              AND a.student_id = auth.uid()
              AND a.status = 'in_progress'::public.attempt_status
              AND now() < a.expires_at
        )
    );

CREATE POLICY storage_answer_sheets_student_update
    ON storage.objects FOR UPDATE TO authenticated
    USING (
        bucket_id = 'student-answer-sheets'
        AND array_length(storage.foldername(name), 1) = 2
        AND (storage.foldername(name))[2] = auth.uid()::text
        AND public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.exam_id::text = (storage.foldername(name))[1]
              AND a.student_id = auth.uid()
              AND a.status = 'in_progress'::public.attempt_status
              AND now() < a.expires_at
        )
    )
    WITH CHECK (
        bucket_id = 'student-answer-sheets'
        AND array_length(storage.foldername(name), 1) = 2
        AND (storage.foldername(name))[2] = auth.uid()::text
        AND public.current_user_role() = 'student'::public.user_role
        AND EXISTS (
            SELECT 1
            FROM public.exam_attempts AS a
            WHERE a.exam_id::text = (storage.foldername(name))[1]
              AND a.student_id = auth.uid()
              AND a.status = 'in_progress'::public.attempt_status
              AND now() < a.expires_at
        )
    );

-- ----------------------------------------------------------------------------
-- 5. Admin Full Access Across Examora Buckets (Following Existing Role Model)
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS storage_admin_all ON storage.objects;

CREATE POLICY storage_admin_all
    ON storage.objects FOR ALL TO authenticated
    USING (
        bucket_id IN (
            'exam-source-papers',
            'exam-question-images',
            'student-answer-sheets'
        )
        AND public.current_user_role() = 'admin'::public.user_role
    )
    WITH CHECK (
        bucket_id IN (
            'exam-source-papers',
            'exam-question-images',
            'student-answer-sheets'
        )
        AND public.current_user_role() = 'admin'::public.user_role
    );

COMMIT;
