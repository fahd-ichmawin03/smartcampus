CREATE TABLE IF NOT EXISTS auth_users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND email <> ''),
    password_hash text NOT NULL,
    is_active boolean NOT NULL DEFAULT true
);

ALTER TABLE auth_users ADD COLUMN IF NOT EXISTS role text NOT NULL DEFAULT 'Étudiant'
    CHECK (role IN ('Étudiant', 'Agent administratif', 'Administrateur'));

CREATE TABLE IF NOT EXISTS auth_login_attempts (
    email text PRIMARY KEY,
    failures bigint NOT NULL DEFAULT 0 CHECK (failures >= 0)
);

CREATE TABLE IF NOT EXISTS auth_security_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL,
    event_type text NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash bytea PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
