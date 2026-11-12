-- Referral codes stop carrying the last 4 digits of the phone (V17 rewrites them from the user id).
-- The old code keeps working, so links people already shared don't break.
ALTER TABLE students ADD COLUMN old_ref_code VARCHAR(30) NULL;
ALTER TABLE students ADD INDEX (old_ref_code);

-- Public-site visits by anonymous visitor (seenly_vid cookie): referral link opens with browser and rough location,
-- and how long each plan was on screen. Joined to an enquiry or sign-up by the same visitor id.
CREATE TABLE visits (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  visitor     CHAR(32) NOT NULL,
  kind        ENUM('ref_click','plan_view') NOT NULL,
  referrer_id BIGINT NULL,
  plan        VARCHAR(60) NULL,
  secs        INT NULL,
  tapped      BOOLEAN NOT NULL DEFAULT FALSE,
  page        VARCHAR(100) NULL,
  browser     VARCHAR(100) NULL,
  location    VARCHAR(150) NULL,
  ip          VARCHAR(45) NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (referrer_id) REFERENCES students(user_id) ON DELETE SET NULL,
  INDEX (visitor), INDEX (referrer_id, id)
);

ALTER TABLE enquiries ADD COLUMN visitor CHAR(32) NULL;
ALTER TABLE enquiries ADD INDEX (visitor);
ALTER TABLE students ADD COLUMN visitor CHAR(32) NULL;
