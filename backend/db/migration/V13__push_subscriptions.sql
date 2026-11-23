-- Web push: one row per browser/device that said yes to notifications. Rows the push service reports gone are deleted.
CREATE TABLE push_subscriptions (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  endpoint   VARCHAR(500) NOT NULL UNIQUE,
  p256dh     VARCHAR(100) NOT NULL,
  auth       VARCHAR(50) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX (user_id)
);
