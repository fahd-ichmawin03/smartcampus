-- Leave historical drafts undated rather than assigning them the migration date.
ALTER TABLE announcements ADD COLUMN IF NOT EXISTS created_at timestamptz;
ALTER TABLE announcements ALTER COLUMN created_at SET DEFAULT clock_timestamp();
