-- Schema snapshot; use schema.sql for normal initialization.
PRAGMA foreign_keys=ON;
CREATE TABLE app_user (
    user_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL,
    role    TEXT NOT NULL CHECK (role IN ('reporter', 'staff', 'admin'))
);
CREATE TABLE category (
    category_id INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL UNIQUE,
    parent_id   INTEGER REFERENCES category(category_id)
);
CREATE TABLE claim(claim_id INTEGER PRIMARY KEY, match_id INTEGER NOT NULL REFERENCES match_record(match_id),
 applicant_id INTEGER NOT NULL REFERENCES app_user(user_id), evidence TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
 reviewed_by INTEGER REFERENCES app_user(user_id), review_note TEXT, created_at TEXT NOT NULL,
 reviewed_at TEXT, UNIQUE(match_id, applicant_id));
CREATE TABLE credential(user_id INTEGER PRIMARY KEY REFERENCES app_user(user_id),
 username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL);
CREATE TABLE item (
    item_id      INTEGER PRIMARY KEY,
    item_type    TEXT    NOT NULL CHECK (item_type IN ('lost', 'found')),
    category_id  INTEGER NOT NULL REFERENCES category(category_id),
    location_id  INTEGER NOT NULL REFERENCES location(location_id),
    event_date   TEXT    NOT NULL,           -- ISO 'YYYY-MM-DD'
    color        TEXT,
    title        TEXT    NOT NULL,           -- 简短名称，如“黑色折叠伞”
    description  TEXT,
    keywords     TEXT,                       -- token 串，登记时生成，匹配时直接比较
    status       TEXT    NOT NULL DEFAULT 'open'
                 CHECK (status IN ('open', 'matched', 'claimed', 'closed', 'cancelled')),
    reporter_id  INTEGER REFERENCES app_user(user_id),
    contact      TEXT,
    created_at   TEXT    NOT NULL,
    updated_at   TEXT    NOT NULL
);
CREATE TABLE item_status_log (
    log_id       INTEGER PRIMARY KEY,
    item_id      INTEGER NOT NULL REFERENCES item(item_id),
    from_status  TEXT    NOT NULL,
    to_status    TEXT    NOT NULL,
    match_id     INTEGER REFERENCES match_record(match_id),
    operator_id  INTEGER REFERENCES app_user(user_id),
    note         TEXT,
    created_at   TEXT    NOT NULL
);
CREATE TABLE location (
    location_id INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    building    TEXT    NOT NULL,
    zone        TEXT    NOT NULL,
    floor       INTEGER,
    UNIQUE (name, building, zone)
);
CREATE TABLE match_record (
    match_id      INTEGER PRIMARY KEY,
    lost_item_id  INTEGER NOT NULL REFERENCES item(item_id),
    found_item_id INTEGER NOT NULL REFERENCES item(item_id),
    c_score       REAL    NOT NULL,
    p_score       REAL    NOT NULL,
    t_score       REAL    NOT NULL,
    color_score   REAL,
    desc_score    REAL    NOT NULL,
    total_score   REAL    NOT NULL,
    band          TEXT    NOT NULL CHECK (band IN ('high', 'candidate', 'hidden')),
    status        TEXT    NOT NULL DEFAULT 'candidate'
                  CHECK (status IN ('candidate', 'confirmed', 'rejected')),
    created_at    TEXT    NOT NULL,
    decided_by    INTEGER REFERENCES app_user(user_id), active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    UNIQUE (lost_item_id, found_item_id)
);
CREATE TABLE matching_config (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL,
    remark TEXT
);
CREATE TABLE session(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES app_user(user_id),
 csrf TEXT NOT NULL, expires REAL NOT NULL);
CREATE INDEX idx_claim_pending ON claim(status, created_at);
CREATE INDEX idx_item_loc     ON item (location_id);
CREATE INDEX idx_item_pick    ON item (category_id, status, event_date);
CREATE INDEX idx_item_sort ON item(event_date DESC, item_id DESC);
CREATE INDEX idx_item_type    ON item (item_type, status);
CREATE INDEX idx_item_window ON item(item_type, category_id, status, event_date);
CREATE INDEX idx_match_lost_score ON match_record (lost_item_id, total_score DESC);
CREATE INDEX idx_match_status     ON match_record (status, band);
CREATE UNIQUE INDEX idx_one_found_claim ON match_record(found_item_id) WHERE status='confirmed';
CREATE UNIQUE INDEX idx_one_lost_claim ON match_record(lost_item_id) WHERE status='confirmed';