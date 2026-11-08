-- Clients are college students or working professionals, with or without a LinkedIn account yet.
-- We never create an account for anyone or hold their password: someone new creates it themselves on the onboarding call,
-- and we write the profile.

ALTER TABLE enquiries
  ADD COLUMN segment ENUM('student','professional') NOT NULL DEFAULT 'student' AFTER email,
  ADD COLUMN company VARCHAR(150) NULL AFTER branch,
  ADD COLUMN job_title VARCHAR(150) NULL,
  ADD COLUMN experience VARCHAR(20) NULL,
  ADD COLUMN linkedin_status ENUM('has_account','new') NOT NULL DEFAULT 'has_account',
  ADD COLUMN linkedin_url VARCHAR(255) NULL;

ALTER TABLE students
  ADD COLUMN segment ENUM('student','professional') NOT NULL DEFAULT 'student' AFTER user_id,
  ADD COLUMN company VARCHAR(150) NULL AFTER branch,
  ADD COLUMN job_title VARCHAR(150) NULL,
  ADD COLUMN experience VARCHAR(20) NULL,
  -- new = starting from scratch; set_up = we finished their profile
  ADD COLUMN linkedin_status ENUM('has_account','new','set_up') NOT NULL DEFAULT 'has_account',
  -- profile setup checklist for new accounts: {"step key": true}
  ADD COLUMN setup_json JSON NULL;

INSERT INTO plans (name, posts_per_month, price, months, blurb, sort_order, active) VALUES
  ('Fresh start', 8, 699, 1, 'New to LinkedIn? We build your whole profile with you, then 8 posts in your first month.', 7, TRUE);
