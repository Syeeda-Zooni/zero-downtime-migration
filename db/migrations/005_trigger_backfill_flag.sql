-- 005_trigger_backfill_flag.sql
-- Same trigger as 004, with one change: when the backfill sets the session flag
-- app.backfill = 'on', a change to the parts no longer rebuilds full_name.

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
        ELSIF (NEW.first_name IS DISTINCT FROM OLD.first_name
            OR NEW.last_name  IS DISTINCT FROM OLD.last_name)
          AND COALESCE(current_setting('app.backfill', true), '') <> 'on' THEN
            -- v2-style update: a part changed (skipped during backfill)
            NEW.full_name := concat_ws(' ', NEW.first_name, NULLIF(NEW.last_name, ''));
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;