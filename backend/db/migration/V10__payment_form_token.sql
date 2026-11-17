-- One token per payment form. A double-click or a resubmit carries the same token, so it's recorded once.
ALTER TABLE payments ADD COLUMN form_token CHAR(36) NULL;
ALTER TABLE payments ADD UNIQUE (form_token);
