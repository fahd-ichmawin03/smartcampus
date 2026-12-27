ALTER TABLE auth_users DROP CONSTRAINT IF EXISTS auth_users_role_check;
ALTER TABLE auth_users ADD CONSTRAINT auth_users_role_check
    CHECK (role IN ('Étudiant', 'Enseignant', 'Agent administratif', 'Administrateur'));

ALTER TABLE announcements DROP CONSTRAINT IF EXISTS announcements_audience_check;
ALTER TABLE announcements ADD CONSTRAINT announcements_audience_check
    CHECK (cardinality(audience) > 0 AND
           audience <@ ARRAY['Étudiant','Enseignant','Agent administratif','Administrateur']);

ALTER TABLE agenda_events DROP CONSTRAINT IF EXISTS agenda_events_audience_check;
ALTER TABLE agenda_events ADD CONSTRAINT agenda_events_audience_check
    CHECK (audience IN ('Campus', 'Étudiant', 'Enseignant', 'Agent administratif', 'Administrateur', 'Privé'));

CREATE TABLE IF NOT EXISTS course_groups (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course text NOT NULL CHECK (length(btrim(course)) BETWEEN 1 AND 120),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 80)
);
CREATE UNIQUE INDEX IF NOT EXISTS course_group_name ON course_groups(lower(course), lower(name));

CREATE TABLE IF NOT EXISTS course_members (
    group_id bigint NOT NULL REFERENCES course_groups(id) ON DELETE CASCADE,
    user_id bigint NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('Étudiant', 'Enseignant')),
    PRIMARY KEY (group_id, user_id)
);
CREATE INDEX IF NOT EXISTS course_member_user ON course_members(user_id);

CREATE TABLE IF NOT EXISTS course_resources (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    group_id bigint NOT NULL REFERENCES course_groups(id),
    author_id bigint NOT NULL REFERENCES auth_users(id),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 160),
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 5000),
    url text,
    published_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS course_resources_group ON course_resources(group_id, id DESC);
