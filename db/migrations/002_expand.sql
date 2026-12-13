-- EXPAND phase: add new columns alongside the old ones. Nothing v1 uses is changed.
SET lock_timeout = '2s';

ALTER TABLE users  ADD COLUMN first_name text;
ALTER TABLE users  ADD COLUMN last_name  text;
ALTER TABLE orders ADD COLUMN currency   text NOT NULL DEFAULT 'USD';