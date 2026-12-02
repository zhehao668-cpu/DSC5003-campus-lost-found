-- DSC5003 Track 1: Smart Lost and Found Management System
-- schema v1 (frozen at Gate 1)  --  SQLite dialect, PostgreSQL 差异见 docs/02-schema.md
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS claim;
DROP TABLE IF EXISTS session;
DROP TABLE IF EXISTS credential;
DROP TABLE IF EXISTS item_status_log;
DROP TABLE IF EXISTS match_record;
DROP TABLE IF EXISTS item_status_log;
DROP TABLE IF EXISTS item;
DROP TABLE IF EXISTS location;
DROP TABLE IF EXISTS category;
DROP TABLE IF EXISTS app_user;
DROP TABLE IF EXISTS matching_config;

-- 类别：一级类目，parent_id 预留子类（MVP 阶段不使用）
CREATE TABLE category (
    category_id INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL UNIQUE,
    parent_id   INTEGER REFERENCES category(category_id)
);

-- 地点：building 用于“同建筑”判定，zone 用于“同区域”判定，floor 预留
CREATE TABLE location (
    location_id INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    building    TEXT    NOT NULL,
    zone        TEXT    NOT NULL,
    floor       INTEGER,
    UNIQUE (name, building, zone)
);

-- 角色：reporter 失主/拾得人，staff 值班人员，admin 管理员
CREATE TABLE app_user (
    user_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL,
    role    TEXT NOT NULL CHECK (role IN ('reporter', 'staff', 'admin'))
);

-- 物品主表：lost 代表丢失登记，found 代表拾获登记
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

CREATE INDEX idx_item_pick    ON item (category_id, status, event_date);
CREATE INDEX idx_item_loc     ON item (location_id);
CREATE INDEX idx_item_type    ON item (item_type, status);

-- 匹配结果：一条 lost-found 组合只留一行，(lost,f ound) 唯一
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
    decided_by    INTEGER REFERENCES app_user(user_id),
    UNIQUE (lost_item_id, found_item_id)
);

CREATE INDEX idx_match_lost_score ON match_record (lost_item_id, total_score DESC);
CREATE INDEX idx_match_status     ON match_record (status, band);

-- 状态流转留痕：每次状态变更写一行，认领可追溯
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

-- 参数表：权重与阈值不写死，改值即生效
CREATE TABLE matching_config (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL,
    remark TEXT
);

INSERT INTO matching_config (key, value, remark) VALUES
 ('w_category',           '0.30', '类别权重（A.2 完整版）'),
 ('w_location',           '0.25', '地点权重（A.2 完整版）'),
 ('w_time',               '0.20', '时间权重（A.2 完整版）'),
 ('w_color',              '0.10', '颜色权重（A.2 完整版，S5 后补齐）'),
 ('w_desc',               '0.15', '描述权重（A.2 完整版）'),
 ('band_high',            '0.85', '高置信档下限（A.3 完整版口径）'),
 ('band_candidate',       '0.65', '候选档下限，低于此不展示'),
 ('coverage_enabled',     '1',    'A.4 覆盖层开关，对比实验时置 0'),
 ('max_candidates',       '5',    '每件失物最多返回条数'),
 ('time_window_days',     '30',   '|拾获-丢失| 窗口上限'),
 ('early_tolerance_days', '3',    '拾获早于丢失的容忍天数');

-- v2 credentials are separate from profile and never contain plaintext passwords.
CREATE TABLE credential(user_id INTEGER PRIMARY KEY REFERENCES app_user(user_id),
 username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL);
CREATE TABLE session(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES app_user(user_id),
 csrf TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE claim(claim_id INTEGER PRIMARY KEY, match_id INTEGER NOT NULL REFERENCES match_record(match_id),
 applicant_id INTEGER NOT NULL REFERENCES app_user(user_id), evidence TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
 reviewed_by INTEGER REFERENCES app_user(user_id), review_note TEXT, created_at TEXT NOT NULL,
 reviewed_at TEXT, UNIQUE(match_id, applicant_id));
ALTER TABLE match_record ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1));
CREATE UNIQUE INDEX idx_one_lost_claim ON match_record(lost_item_id) WHERE status='confirmed';
CREATE UNIQUE INDEX idx_one_found_claim ON match_record(found_item_id) WHERE status='confirmed';
CREATE INDEX idx_item_window ON item(item_type, category_id, status, event_date);
CREATE INDEX idx_item_sort ON item(event_date DESC, item_id DESC);
CREATE INDEX idx_claim_pending ON claim(status, created_at);
