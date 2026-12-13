SET lock_timeout = '2s';

ALTER TABLE users  DROP COLUMN IF EXISTS first_name;
ALTER TABLE users  DROP COLUMN IF EXISTS last_name;
ALTER TABLE orders DROP COLUMN IF EXISTS currency;