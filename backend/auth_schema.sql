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

CREATE TABLE IF NOT EXISTS request_types (
    code text PRIMARY KEY,
    label text NOT NULL
);

INSERT INTO request_types (code, label)
VALUES ('attestation-scolarite', 'Attestation de scolarité')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS agent_request_permissions (
    agent_id bigint NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
    request_type_code text NOT NULL REFERENCES request_types(code) ON DELETE CASCADE,
    PRIMARY KEY (agent_id, request_type_code)
);
