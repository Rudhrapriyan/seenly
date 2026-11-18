-- "Starting from scratch" ticked with a profile link given: they have an account.
-- Students only where setup hasn't started, so a profile the team is building isn't touched.
UPDATE enquiries SET linkedin_status = 'has_account' WHERE linkedin_status = 'new' AND linkedin_url IS NOT NULL;
UPDATE students SET linkedin_status = 'has_account' WHERE linkedin_status = 'new' AND linkedin_url IS NOT NULL AND setup_json IS NULL;
