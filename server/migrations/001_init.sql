-- Tuần 3: phòng chơi, ô đất, con vật, người chơi khách
CREATE TABLE rooms (
    code        TEXT PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    saved_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    weather     JSONB NOT NULL DEFAULT '{}'
);

CREATE TABLE tiles (
    room_code   TEXT NOT NULL REFERENCES rooms(code) ON DELETE CASCADE,
    x           INT  NOT NULL,
    z           INT  NOT NULL,
    data        JSONB NOT NULL,
    PRIMARY KEY (room_code, x, z)
);

CREATE TABLE animals (
    room_code   TEXT NOT NULL REFERENCES rooms(code) ON DELETE CASCADE,
    id          TEXT NOT NULL,
    data        JSONB NOT NULL,
    PRIMARY KEY (room_code, id)
);

CREATE TABLE players (
    token       TEXT PRIMARY KEY,           -- bí mật của người chơi khách, lưu trong localStorage
    name        TEXT NOT NULL,
    inv         JSONB NOT NULL DEFAULT '{}',
    money       INT  NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen   TIMESTAMPTZ NOT NULL DEFAULT now()
);
