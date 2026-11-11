-- Base delivery is 10 posts a month. Anyone can add 5 more for a monthly add-on price (15 is the hard ceiling).
ALTER TABLE subscriptions ADD COLUMN extra_posts INT NOT NULL DEFAULT 0;
INSERT INTO settings (k, v) VALUES ('addon_posts', '5'), ('addon_price', '200');

-- Pro (15 posts) is now Growth + the add-on, so it comes off the site; existing Pro clients keep it.
UPDATE plans SET active = FALSE, featured = FALSE WHERE name = 'Pro';
UPDATE plans SET featured = TRUE WHERE name = 'Growth';

-- Shareable referral links (/r/CODE): count the clicks.
ALTER TABLE students ADD COLUMN ref_clicks INT NOT NULL DEFAULT 0;

-- Seenly-branded connect links (/connect/TOKEN). The provider's own URL stays server-side.
ALTER TABLE publishing_accounts
  ADD COLUMN connect_token CHAR(32) NULL,
  ADD COLUMN connect_url VARCHAR(500) NULL,
  ADD COLUMN connect_expires_at DATETIME NULL,
  ADD COLUMN connect_opened_at DATETIME NULL;
-- Separate statement: TiDB can't add a column with an inline UNIQUE.
ALTER TABLE publishing_accounts ADD UNIQUE (connect_token);
