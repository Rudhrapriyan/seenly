-- Every message to many clients (sent now, scheduled, festival) is one scheduled_messages row; its copies point back to it,
-- so the team can see who has seen it (messages.read_at = when the client opened their chat).
ALTER TABLE messages
  ADD COLUMN batch_id BIGINT NULL;
-- Separate statements: TiDB can't index or reference a column added in the same ALTER.
ALTER TABLE messages ADD INDEX (batch_id);
ALTER TABLE messages ADD FOREIGN KEY (batch_id) REFERENCES scheduled_messages(id) ON DELETE SET NULL;

-- The birthday wish, editable by admin. {name} = the client's first name.
INSERT INTO settings (k, v) VALUES ('birthday_message', 'Happy birthday, {name}! 🎉 Wishing you a brilliant year ahead from all of us at Sync.');

-- Set when this year's wish went out, so a rerun of the daily job (or a second server) never wishes twice.
ALTER TABLE students ADD COLUMN birthday_wished_on DATE NULL;
