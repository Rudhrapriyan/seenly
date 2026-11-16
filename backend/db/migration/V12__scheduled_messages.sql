-- Messages the admin writes ahead of time (festival wishes, reminders) and sends to many clients at send_at.
-- Editable until sent; sent_at is set once, so a message never goes out twice.
CREATE TABLE scheduled_messages (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  audience   ENUM('active','all') NOT NULL,
  body       TEXT NOT NULL,
  send_at    DATETIME NOT NULL,
  sent_at    DATETIME NULL,
  sent_count INT NULL,
  created_by BIGINT NULL,
  FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
  INDEX (sent_at, send_at)
);
