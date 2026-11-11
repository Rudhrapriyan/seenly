-- Set when the user proves they own the email: the sign-up verification link, or any set-password link.
-- Everyone who exists today was added by the team or already used an invite, so they count as verified.
ALTER TABLE users ADD COLUMN email_verified_at DATETIME NULL;
UPDATE users SET email_verified_at = created_at;

-- Self sign-ups tell the team only once the email is verified (keeps bot sign-ups out of the CRM bell).
ALTER TABLE students
  ADD COLUMN self_signup BOOLEAN NOT NULL DEFAULT FALSE,
  ADD COLUMN signup_message TEXT NULL;
