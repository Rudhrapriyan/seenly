-- Everything a person does is tracked (passwords and keys are stripped before logging).
ALTER TABLE audit_log
  ADD COLUMN student_id BIGINT NULL AFTER entity_id,
  ADD COLUMN detail TEXT NULL,
  ADD COLUMN ip VARCHAR(45) NULL;
-- Separate statement: TiDB can't index a column added in the same ALTER.
ALTER TABLE audit_log ADD INDEX (student_id, id);

ALTER TABLE users
  ADD COLUMN last_login_at DATETIME NULL,
  ADD COLUMN login_count INT NOT NULL DEFAULT 0;

-- A timeline of notes per student or enquiry, instead of one overwritten text box.
CREATE TABLE notes (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id BIGINT NULL,
  enquiry_id BIGINT NULL,
  author_id  BIGINT NOT NULL,
  body       TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (enquiry_id) REFERENCES enquiries(id) ON DELETE CASCADE,
  FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX (student_id), INDEX (enquiry_id)
);
INSERT INTO notes (student_id, author_id, body)
  SELECT s.user_id, (SELECT MIN(id) FROM users WHERE role='admin'), s.notes FROM students s
  WHERE s.notes IS NOT NULL AND s.notes <> '' AND EXISTS (SELECT 1 FROM users WHERE role='admin');
INSERT INTO notes (enquiry_id, author_id, body)
  SELECT e.id, (SELECT MIN(id) FROM users WHERE role='admin'), e.notes FROM enquiries e
  WHERE e.notes IS NOT NULL AND e.notes <> '' AND EXISTS (SELECT 1 FROM users WHERE role='admin');

-- Approval: who approved and how. Posts with no reply by auto_approve_at go out automatically.
ALTER TABLE posts
  ADD COLUMN sent_at DATETIME NULL,
  ADD COLUMN auto_approve_at DATETIME NULL,
  ADD COLUMN approved_at DATETIME NULL,
  ADD COLUMN approved_via ENUM('student','staff','auto') NULL;
ALTER TABLE posts ADD INDEX (status, auto_approve_at);

-- Offer pricing. price = what we charge now. regular_price = the real normal price, shown struck through.
-- seats_total limits an offer (e.g. founding batch of 10); seats left = seats_total minus students who took it.
ALTER TABLE plans
  ADD COLUMN regular_price INT NULL,
  ADD COLUMN offer_label VARCHAR(60) NULL,
  ADD COLUMN offer_ends_on DATE NULL,
  ADD COLUMN seats_total INT NULL,
  ADD COLUMN featured BOOLEAN NOT NULL DEFAULT FALSE;

UPDATE plans SET regular_price = 499, offer_label = 'Founding batch', seats_total = 10 WHERE name = 'Pro (founding batch)';
UPDATE plans SET regular_price = 2994, offer_label = '1 month free' WHERE name = '6-month Pro';
UPDATE plans SET featured = TRUE WHERE name = 'Pro';

INSERT INTO settings (k, v) VALUES ('auto_approve_hours', '24');

-- Students (or staff for them) can switch automatic posting off; then only approved posts go out.
ALTER TABLE students ADD COLUMN auto_approve BOOLEAN NOT NULL DEFAULT TRUE;
