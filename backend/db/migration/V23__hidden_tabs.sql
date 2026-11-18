-- Admin menu tabs each team member chose to tuck under "More", comma-separated keys.
ALTER TABLE users ADD hidden_tabs VARCHAR(255) NOT NULL DEFAULT '';
