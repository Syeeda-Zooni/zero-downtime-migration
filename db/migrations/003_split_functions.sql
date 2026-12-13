-- 003_split_function.sql
-- Splits a full name on its last space. Single names get an empty last name.

CREATE OR REPLACE FUNCTION split_full_name(
    full_name text,
    OUT first_part text,
    OUT last_part text
) AS $$
DECLARE
    cleaned text;
BEGIN
    cleaned := btrim(regexp_replace(full_name, '\s+', ' ', 'g'));

    IF position(' ' in cleaned) = 0 THEN
        first_part := cleaned;
        last_part  := '';
    ELSE
        first_part := regexp_replace(cleaned, ' [^ ]+$', '');
        last_part  := substring(cleaned from '[^ ]+$');
    END IF;
END;
$$ LANGUAGE plpgsql IMMUTABLE;