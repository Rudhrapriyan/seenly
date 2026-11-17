-- What clients tell the team: certificates, projects, scores... Clients can only add, never edit or delete,
-- so every version stays: "70%" and later "75%" for the same metric are two rows the team can compare.
CREATE TABLE wins (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id BIGINT NOT NULL,
  kind       VARCHAR(20) NOT NULL,
  title      VARCHAR(150) NOT NULL,
  note       TEXT,
  metric     VARCHAR(80) NULL,   -- scores only: what was scored, e.g. "Semester 5 CGPA"
  score      DECIMAL(8,2) NULL,
  out_of     DECIMAL(8,2) NULL,
  status     ENUM('sent','seen','used') NOT NULL DEFAULT 'sent',
  post_id    BIGINT NULL,        -- the post the team wrote from it
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE SET NULL,
  INDEX (student_id, created_at)
);

-- Photos and certificates attached to a win. Stored under <upload-dir>/wins/, never served directly (see Security).
CREATE TABLE win_files (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  win_id       BIGINT NOT NULL,
  path         VARCHAR(255) NOT NULL,
  name         VARCHAR(150) NOT NULL,
  content_type VARCHAR(40) NOT NULL,
  FOREIGN KEY (win_id) REFERENCES wins(id) ON DELETE CASCADE
);
