CREATE TABLE IF NOT EXISTS request_attachments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id bigint NOT NULL REFERENCES campus_requests(id),
    filename text NOT NULL CHECK (length(filename) BETWEEN 1 AND 120),
    media_type text NOT NULL CHECK (media_type IN ('application/pdf', 'image/jpeg', 'image/png')),
    content bytea NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 5242880),
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at)
);
CREATE INDEX IF NOT EXISTS attachments_request_idx ON request_attachments(request_id, created_at);
CREATE INDEX IF NOT EXISTS attachments_expiry_idx ON request_attachments(expires_at);

-- The audit trail contains neither file names nor file contents and survives expiry.
CREATE TABLE IF NOT EXISTS attachment_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id bigint NOT NULL REFERENCES campus_requests(id),
    attachment_id uuid NOT NULL,
    actor_id bigint REFERENCES auth_users(id),
    action text NOT NULL CHECK (action IN ('upload', 'download', 'purge')),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK ((action = 'purge') = (actor_id IS NULL))
);
CREATE INDEX IF NOT EXISTS attachment_events_request_idx ON attachment_events(request_id, occurred_at);
