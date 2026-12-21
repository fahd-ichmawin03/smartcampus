ALTER TABLE request_types ADD COLUMN IF NOT EXISTS is_active boolean NOT NULL DEFAULT true;

CREATE TABLE IF NOT EXISTS campus_requests (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reference text NOT NULL UNIQUE,
    student_id bigint NOT NULL REFERENCES auth_users(id),
    type_code text NOT NULL REFERENCES request_types(code),
    description text NOT NULL CHECK (length(btrim(description)) BETWEEN 1 AND 5000),
    status text NOT NULL DEFAULT 'Soumise' CHECK (
        status IN ('Soumise','En cours','En attente de précision','Complétée','Rejetée')),
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS requests_owner_idx ON campus_requests(student_id, id DESC);
CREATE INDEX IF NOT EXISTS requests_type_idx ON campus_requests(type_code, id DESC);

CREATE TABLE IF NOT EXISTS request_history (
    request_id bigint NOT NULL REFERENCES campus_requests(id),
    version integer NOT NULL,
    actor_id bigint NOT NULL REFERENCES auth_users(id),
    actor_role text NOT NULL,
    status text NOT NULL,
    comment text,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (request_id, version),
    CHECK (status NOT IN ('Rejetée','En attente de précision') OR
           (comment IS NOT NULL AND btrim(comment) <> ''))
);
