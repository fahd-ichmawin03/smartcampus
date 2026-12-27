-- Historical notifications have no reliable target. Keep them as plain messages.
ALTER TABLE notifications
    ADD COLUMN IF NOT EXISTS request_id bigint REFERENCES campus_requests(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS announcement_id bigint REFERENCES announcements(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS notifications_unread_idx ON notifications(recipient_id) WHERE read_at IS NULL;
