CREATE TABLE IF NOT EXISTS agenda_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    creator_id bigint NOT NULL REFERENCES auth_users(id),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 160),
    kind text NOT NULL CHECK (kind IN ('Cours', 'Examen', 'Événement')),
    location text NOT NULL CHECK (length(btrim(location)) BETWEEN 1 AND 160),
    audience text NOT NULL CHECK (audience IN ('Campus', 'Étudiant', 'Agent administratif', 'Administrateur', 'Privé')),
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
    version integer NOT NULL DEFAULT 1,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS agenda_dates_idx ON agenda_events(starts_at, ends_at);
