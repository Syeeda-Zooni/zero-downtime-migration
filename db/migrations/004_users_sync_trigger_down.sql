SET lock_timeout = '2s';
DROP TRIGGER IF EXISTS trg_users_sync_names ON users;
DROP FUNCTION IF EXISTS users_sync_names();