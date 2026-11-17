-- Text the team pulls out of the resume (and can correct). Clients never see it.
-- Skipped when the column is already there (some databases got it before this migration ran).
SET @add_resume_text = IF(
  EXISTS(SELECT 1 FROM information_schema.columns
         WHERE table_schema = DATABASE() AND table_name = 'students' AND column_name = 'resume_text'),
  'DO 0',
  'ALTER TABLE students ADD COLUMN resume_text MEDIUMTEXT NULL');
PREPARE add_resume_text FROM @add_resume_text;
EXECUTE add_resume_text;
DEALLOCATE PREPARE add_resume_text;
