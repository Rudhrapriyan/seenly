-- Indexes for lookups that were scanning whole tables.
-- Unread client messages: the staff chat dot (every page) and the per-thread unread count.
ALTER TABLE messages ADD INDEX (from_client, read_at, student_id);
-- A student's notes include their old enquiry's notes: enquiries by student_id.
ALTER TABLE enquiries ADD INDEX (student_id);
-- Referral-link opens joined to sign-ups by visitor id, and the old-visits purge.
ALTER TABLE students ADD INDEX (visitor);
-- Students list and payments: a student's active subscription, latest end date first.
ALTER TABLE subscriptions ADD INDEX (student_id, status, ends_on);
