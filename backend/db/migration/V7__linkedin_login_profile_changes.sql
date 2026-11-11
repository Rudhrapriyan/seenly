-- The client's own LinkedIn login, entered by them on their profile. Password is AES-GCM (Crypto), never plain.
ALTER TABLE students
  ADD COLUMN linkedin_email VARCHAR(150) NULL,
  ADD COLUMN linkedin_password_enc VARCHAR(500) NULL;

-- What a client changed on their profile, old -> new, so the team can see it. Admin/staff may delete entries.
CREATE TABLE profile_changes (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id BIGINT NOT NULL,
  field      VARCHAR(40) NOT NULL,
  old_value  VARCHAR(255),
  new_value  VARCHAR(255),
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  INDEX (student_id)
);
