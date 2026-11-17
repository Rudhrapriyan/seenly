-- One resume per client (PDF or Word), stored under private-dir/resumes. Replacing it deletes the old file.
ALTER TABLE students ADD COLUMN resume_path VARCHAR(100) NULL;
ALTER TABLE students ADD COLUMN resume_name VARCHAR(150) NULL;
ALTER TABLE students ADD COLUMN resume_at DATETIME NULL;

-- Who changed a profile field: NULL = the client, otherwise the team member. Shown under each field on the client page.
ALTER TABLE profile_changes ADD COLUMN changed_by BIGINT NULL;
