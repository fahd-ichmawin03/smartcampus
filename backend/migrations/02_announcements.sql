CREATE TABLE IF NOT EXISTS announcement_categories (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label text NOT NULL CHECK (length(btrim(label)) BETWEEN 1 AND 80),
    creator_id bigint NOT NULL REFERENCES auth_users(id)
);
CREATE UNIQUE INDEX IF NOT EXISTS announcement_category_label ON announcement_categories(lower(label));

CREATE TABLE IF NOT EXISTS announcements (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    author_id bigint NOT NULL REFERENCES auth_users(id),
    category_id bigint NOT NULL REFERENCES announcement_categories(id),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 160),
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 5000),
    audience text[] NOT NULL CHECK (cardinality(audience) > 0 AND
        audience <@ ARRAY['Étudiant','Agent administratif','Administrateur']),
    status text NOT NULL DEFAULT 'Brouillon' CHECK (status IN ('Brouillon','Publiée','Archivée')),
    version integer NOT NULL DEFAULT 1,
    published_at timestamptz
);
CREATE INDEX IF NOT EXISTS announcements_author_idx ON announcements(author_id);
