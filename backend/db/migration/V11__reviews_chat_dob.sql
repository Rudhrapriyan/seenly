-- A client's review of Sync. Admin edits and approves; only approved ones show on the home page.
-- One per client: sending it again replaces the text and puts it back for approval.
CREATE TABLE testimonials (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id  BIGINT NOT NULL UNIQUE,
  rating      TINYINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
  body        TEXT NOT NULL,
  shown_as    VARCHAR(120) NOT NULL,   -- the line under the quote, e.g. "Ravi, CSE, PSG College of Technology"
  status      ENUM('pending','approved','hidden') NOT NULL DEFAULT 'pending',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approved_at DATETIME NULL,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  INDEX (status, approved_at)
);

-- One chat thread per client with the team. read_at = when the other side opened the thread.
-- sender_id NULL on a team message = sent by the app itself (birthday wishes) or by someone since removed.
CREATE TABLE messages (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id  BIGINT NOT NULL,
  from_client BOOLEAN NOT NULL,
  sender_id   BIGINT NULL,
  body        TEXT NOT NULL,
  read_at     DATETIME NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX (student_id, id)
);

ALTER TABLE students ADD COLUMN dob DATE NULL;
