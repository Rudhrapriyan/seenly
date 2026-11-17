-- When the client last changed the resume itself (resume_at is only when the file was uploaded).
ALTER TABLE students ADD COLUMN resume_updated_on DATE NULL;
