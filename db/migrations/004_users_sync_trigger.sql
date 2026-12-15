-- 004_users_sync_trigger.sql
-- Keeps full_name and first_name/last_name in sync on every write.
SET lock_timeout = '2s';

CREATE OR REPLACE FUNCTION users_sync_names() RETURNS trigger AS $$
DECLARE
    p record;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.first_name IS NULL AND NEW.last_name IS NULL THEN
            -- v1-style insert: only full_name was given
            SELECT * INTO p FROM split_full_name(NEW.full_name);
            NEW.first_name := p.first_part;
            NEW.last_name  := p.last_part;
        ELSE
            -- v2-style insert: the parts were given
            NEW.full_name := concat_ws(' ', NEW.first_name, NULLIF(NEW.last_name, ''));
        END IF;

    ELSE  -- UPDATE
        IF NEW.full_name IS DISTINCT FROM OLD.full_name THEN
            -- v1-style update: full_name changed
            SELECT * INTO p FROM split_full_name(NEW.full_name);
            NEW.first_name := p.first_part;
            NEW.last_name  := p.last_part;
        ELSIF NEW.first_name IS DISTINCT FROM OLD.first_name
           OR NEW.last_name  IS DISTINCT FROM OLD.last_name THEN
            -- v2-style update: a part changed
            NEW.full_name := concat_ws(' ', NEW.first_name, NULLIF(NEW.last_name, ''));
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_users_sync_names
    BEFORE INSERT OR UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION users_sync_names();