-- Dev-only seed (loaded by the dev profile). Every password is: seenly123
SET @pw = '$2a$10$Wm0R5fnlXksvO6P8lPUY0.8hrpIeyIjKQEbbpij5toTkw2Fv1zEX.';

INSERT INTO users (id, name, email, phone, password_hash, role) VALUES
  (1, 'Kaushik', 'admin@seenly.test', '9000000001', @pw, 'admin'),
  (2, 'Meena Staff', 'staff@seenly.test', '9000000002', @pw, 'staff'),
  (3, 'Ravi Kumar', 'ravi@seenly.test', '9876544821', @pw, 'student'),
  (4, 'Priya Sharma', 'priya@seenly.test', '9123451234', @pw, 'student');

UPDATE settings SET v = 'admin@seenly.test' WHERE k = 'admin_email';

-- The staff user from the "done when" check: posts edit, students view, payments none.
INSERT INTO permissions (user_id, module, level) VALUES
  (2, 'enquiries', 'view'), (2, 'students', 'view'), (2, 'plans', 'none'),
  (2, 'payments', 'none'), (2, 'posts', 'edit'), (2, 'referrals', 'none'), (2, 'settings', 'none');

INSERT INTO students (user_id, college, year, branch, linkedin_url, ref_code, referred_by, assigned_staff_id) VALUES
  (3, 'PSG College of Technology', '3', 'CSE', 'https://www.linkedin.com/in/example-ravi', 'RAVI4821', NULL, 2),
  (4, 'Anna University', '4', 'ECE', 'https://www.linkedin.com/in/example-priya', 'PRIYA1234', 3, 2);

INSERT INTO publishing_accounts (student_id, login_email, linkedin_status) VALUES
  (3, 'seenly.posts+ravi4821@gmail.com', 'not_connected'),
  (4, 'seenly.posts+priya1234@gmail.com', 'not_connected');

INSERT INTO subscriptions (id, student_id, plan_id, starts_on, ends_on, price_paid, status) VALUES
  (1, 3, 3, CURDATE() - INTERVAL 10 DAY, CURDATE() + INTERVAL 20 DAY, 499, 'active'),
  (2, 4, 2, CURDATE() - INTERVAL 40 DAY, CURDATE() + INTERVAL 20 DAY, 548, 'active');

INSERT INTO payments (student_id, subscription_id, amount, method, paid_on, months_covered, reference, recorded_by) VALUES
  (3, 1, 499, 'cash', CURDATE() - INTERVAL 10 DAY, 1, 'Cash at college', 1),
  (4, 2, 249, 'upi', CURDATE() - INTERVAL 40 DAY, 1, 'UPI ref 1001, Rs50 referral discount', 1),
  (4, 2, 299, 'upi', CURDATE() - INTERVAL 10 DAY, 1, 'UPI ref 1002', 1);

INSERT INTO posts (id, student_id, title, body, scheduled_at, status, provider_post_id, error, created_by) VALUES
  (1, 3, 'Hackathon win', 'Draft: we built a campus bus tracker in 24 hours...', NOW() + INTERVAL 3 DAY, 'draft', NULL, NULL, 1),
  (2, 3, 'Internship week 1', 'First week at my internship taught me one thing...', NOW() + INTERVAL 5 DAY, 'pending_approval', NULL, NULL, 1),
  (3, 3, 'Final year project', 'Our final year project started as a joke...', NOW() + INTERVAL 7 DAY, 'changes_requested', NULL, NULL, 2),
  (4, 3, 'DSA streak', '100 days of DSA. Here is what actually stuck...', NOW() + INTERVAL 9 DAY, 'approved', NULL, NULL, 2),
  (5, 4, 'IoT plant monitor', 'My plant kept dying, so I wired it to the internet...', NOW() + INTERVAL 2 DAY, 'scheduled', 'seed-group-1', NULL, 1),
  (6, 4, 'Workshop talk', 'Last week I gave my first talk to juniors...', NOW() - INTERVAL 4 DAY, 'published', 'seed-group-2', NULL, 1),
  (7, 4, 'Paper accepted', 'Our paper got accepted at a student conference...', NOW() - INTERVAL 1 DAY, 'failed', NULL, 'No posting account key set for this student.', 1);

INSERT INTO post_versions (post_id, body, edited_by) SELECT id, body, created_by FROM posts;

INSERT INTO post_comments (post_id, user_id, body) VALUES
  (3, 3, 'Please mention my teammate Arjun and cut the joke in the first line.');

INSERT INTO enquiries (name, phone, email, college, year, branch, plan_id, referral_code, message) VALUES
  ('Karthik R', '9988776655', 'karthik@example.test', 'SRM Institute', '2', 'IT', 3, 'RAVI4821', 'I have 3 projects but no posts. Can you help?');
