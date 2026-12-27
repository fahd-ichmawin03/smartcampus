CREATE TABLE IF NOT EXISTS rooms (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE,
    capacity integer NOT NULL CHECK (capacity > 0),
    equipment text NOT NULL,
    accessibility text NOT NULL
);

CREATE TABLE IF NOT EXISTS room_agents (
    room_id bigint REFERENCES rooms ON DELETE CASCADE,
    agent_id bigint REFERENCES auth_users ON DELETE CASCADE,
    PRIMARY KEY (room_id, agent_id)
);

CREATE TABLE IF NOT EXISTS room_bookings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id bigint NOT NULL REFERENCES rooms,
    owner_id bigint NOT NULL REFERENCES auth_users ON DELETE CASCADE,
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
    attendees integer NOT NULL CHECK (attendees > 0),
    status text NOT NULL DEFAULT 'Demandée' CHECK (status IN ('Demandée','Confirmée','Annulée')),
    -- Singleton room ranges use PostgreSQL's built-in GiST range operator class.
    EXCLUDE USING gist (int8range(room_id,room_id,'[]') WITH &&,
                        tstzrange(starts_at,ends_at,'[)') WITH &&) WHERE (status <> 'Annulée')
);

CREATE TABLE IF NOT EXISTS room_booking_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_id bigint NOT NULL REFERENCES room_bookings ON DELETE CASCADE,
    actor_id bigint REFERENCES auth_users ON DELETE SET NULL,
    status text NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
