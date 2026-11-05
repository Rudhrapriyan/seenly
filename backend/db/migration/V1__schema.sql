-- Money is stored in whole rupees (INT). Every price in the plan sheet is a whole number.

CREATE TABLE users (
  id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  name          VARCHAR(100) NOT NULL,
  email         VARCHAR(150) NOT NULL UNIQUE,
  phone         VARCHAR(20)  UNIQUE,
  password_hash VARCHAR(100),
  role          ENUM('admin','staff','student') NOT NULL,
  active        BOOLEAN NOT NULL DEFAULT TRUE,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE permissions (
  user_id BIGINT NOT NULL,
  module  VARCHAR(20) NOT NULL,
  level   ENUM('none','view','edit') NOT NULL,
  PRIMARY KEY (user_id, module),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE invite_tokens (
  token      CHAR(43) PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  expires_at DATETIME NOT NULL,
  used_at    DATETIME,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE plans (
  id              BIGINT AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(60) NOT NULL,
  posts_per_month INT NOT NULL CHECK (posts_per_month BETWEEN 1 AND 15),
  price           INT NOT NULL CHECK (price >= 0),
  months          INT NOT NULL CHECK (months >= 1),
  blurb           VARCHAR(200),
  active          BOOLEAN NOT NULL DEFAULT TRUE,
  sort_order      INT NOT NULL DEFAULT 0
);

CREATE TABLE enquiries (
  id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  name          VARCHAR(100) NOT NULL,
  phone         VARCHAR(20)  NOT NULL,
  email         VARCHAR(150) NOT NULL,
  college       VARCHAR(150),
  year          VARCHAR(10),
  branch        VARCHAR(100),
  plan_id       BIGINT,
  referral_code VARCHAR(30),
  message       TEXT,
  status        ENUM('new','contacted','converted','lost') NOT NULL DEFAULT 'new',
  notes         TEXT,
  follow_up_on  DATE,
  student_id    BIGINT,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE SET NULL,
  INDEX (status)
);

CREATE TABLE students (
  user_id           BIGINT PRIMARY KEY,
  college           VARCHAR(150),
  year              VARCHAR(10),
  branch            VARCHAR(100),
  linkedin_url      VARCHAR(255),
  ref_code          VARCHAR(30) NOT NULL UNIQUE,
  referred_by       BIGINT,
  onboarding_json   JSON,
  assigned_staff_id BIGINT,
  notes             TEXT,
  cancelled_on      DATE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (referred_by) REFERENCES students(user_id) ON DELETE SET NULL,
  FOREIGN KEY (assigned_staff_id) REFERENCES users(id) ON DELETE SET NULL
);

-- One posting-provider account per student, owned by Seenly. Never holds a Gmail or LinkedIn password.
-- Workspace mode: provider_user_id is set and the workspace key (env var) is used.
-- Personal mode: api_key_enc holds that account's own key (AES-GCM).
CREATE TABLE publishing_accounts (
  student_id           BIGINT PRIMARY KEY,
  login_email          VARCHAR(150) NOT NULL UNIQUE,
  provider_user_id     VARCHAR(64),
  api_key_enc          VARCHAR(500),
  api_key_last4        CHAR(4),
  linkedin_platform_id VARCHAR(100),
  linkedin_status      ENUM('not_connected','link_sent','connected','expired') NOT NULL DEFAULT 'not_connected',
  monthly_quota        INT NOT NULL DEFAULT 15,
  connected_at         DATETIME,
  last_checked_at      DATETIME,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE
);

CREATE TABLE subscriptions (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id BIGINT NOT NULL,
  plan_id    BIGINT NOT NULL,
  starts_on  DATE NOT NULL,
  ends_on    DATE NOT NULL,
  price_paid INT NOT NULL,
  status     ENUM('active','expired','cancelled') NOT NULL DEFAULT 'active',
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (plan_id) REFERENCES plans(id),
  INDEX (status, ends_on)
);

-- Add an 'online' method here when a payment gateway plugs in.
CREATE TABLE payments (
  id              BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id      BIGINT NOT NULL,
  subscription_id BIGINT,
  amount          INT NOT NULL CHECK (amount >= 0),
  method          ENUM('cash','upi') NOT NULL,
  paid_on         DATE NOT NULL,
  months_covered  INT NOT NULL CHECK (months_covered >= 1),
  reference       VARCHAR(200),
  recorded_by     BIGINT,
  refunded        BOOLEAN NOT NULL DEFAULT FALSE,
  credit_used     INT NOT NULL DEFAULT 0,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (subscription_id) REFERENCES subscriptions(id) ON DELETE SET NULL,
  FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE posts (
  id              BIGINT AUTO_INCREMENT PRIMARY KEY,
  student_id      BIGINT NOT NULL,
  title           VARCHAR(150) NOT NULL,
  body            TEXT NOT NULL,
  image_path      VARCHAR(255),
  scheduled_at    DATETIME,
  status          ENUM('draft','pending_approval','changes_requested','approved','scheduled','published','failed') NOT NULL DEFAULT 'draft',
  provider_post_id VARCHAR(64),
  error           TEXT,
  created_by      BIGINT,
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (student_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
  INDEX (status), INDEX (scheduled_at)
);

CREATE TABLE post_versions (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  post_id    BIGINT NOT NULL,
  body       TEXT NOT NULL,
  edited_by  BIGINT,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
);

CREATE TABLE post_comments (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  post_id    BIGINT NOT NULL,
  user_id    BIGINT NOT NULL,
  body       TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- referred_id is UNIQUE: one reward per referred student, ever.
CREATE TABLE referral_rewards (
  id               BIGINT AUTO_INCREMENT PRIMARY KEY,
  referrer_id      BIGINT NOT NULL,
  referred_id      BIGINT NOT NULL UNIQUE,
  amount           INT NOT NULL,
  due_on           DATE NOT NULL,
  given_on         DATE,
  given_payment_id BIGINT,
  FOREIGN KEY (referrer_id) REFERENCES students(user_id) ON DELETE CASCADE,
  FOREIGN KEY (referred_id) REFERENCES students(user_id) ON DELETE CASCADE
);

CREATE TABLE notifications (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  type       VARCHAR(40) NOT NULL,
  message    VARCHAR(500) NOT NULL,
  link       VARCHAR(255),
  read_at    DATETIME,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX (user_id, read_at)
);

CREATE TABLE audit_log (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id    BIGINT,
  action     VARCHAR(60) NOT NULL,
  entity     VARCHAR(40) NOT NULL,
  entity_id  BIGINT,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE settings (
  k VARCHAR(60) PRIMARY KEY,
  v VARCHAR(500)
);

INSERT INTO settings (k, v) VALUES
  ('admin_email', ''),
  ('posting_inbox', 'seenly.posts@gmail.com'),
  ('default_post_time', '10:00');

INSERT INTO plans (name, posts_per_month, price, months, blurb, sort_order) VALUES
  ('Starter', 5, 199, 1, 'Try it out. About one post a week.', 1),
  ('Growth', 10, 299, 1, 'Steady presence through the semester.', 2),
  ('Pro', 15, 499, 1, 'Maximum visibility before placements.', 3),
  ('Pro (founding batch)', 15, 399, 1, 'First 10 students only. Price locked.', 4),
  ('6-month Pro', 15, 2499, 6, 'Six months for the price of five.', 5),
  ('Placement pack', 15, 999, 2, 'About 20 posts over 6 weeks plus a profile rewrite.', 6);
