CREATE TABLE IF NOT EXISTS si_links (
    kind text NOT NULL CHECK (kind IN ('person','group','event')),
    external_id text NOT NULL,
    local_id text NOT NULL,
    revision integer NOT NULL DEFAULT 1,
    PRIMARY KEY (kind, external_id),
    UNIQUE (kind, local_id)
);

CREATE TABLE IF NOT EXISTS si_runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor bigint NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
    stamp timestamptz NOT NULL DEFAULT clock_timestamp(),
    mode text NOT NULL CHECK (mode IN ('preview','apply')),
    report jsonb NOT NULL,
    fingerprint text NOT NULL,
    consumed boolean NOT NULL DEFAULT false
);
