-- ============================================================
-- Digital Governance Engine — Raw SQL Schema
-- Use this if you prefer raw SQL over SQLAlchemy ORM.
-- For PostgreSQL, change "REAL" → "FLOAT", "INTEGER PRIMARY KEY" → "SERIAL PRIMARY KEY"
-- ============================================================

-- ── USERS ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    username         VARCHAR(80)  NOT NULL UNIQUE,
    email            VARCHAR(120) NOT NULL UNIQUE,
    hashed_password  VARCHAR(256) NOT NULL,
    role             VARCHAR(30)  NOT NULL DEFAULT 'citizen'
                         CHECK (role IN ('citizen','researcher','government_official','admin')),
    reputation_score REAL         NOT NULL DEFAULT 0.5
                         CHECK (reputation_score >= 0.0 AND reputation_score <= 1.0),
    is_active        INTEGER      NOT NULL DEFAULT 1,   -- boolean: 0|1
    is_flagged       INTEGER      NOT NULL DEFAULT 0,   -- boolean: 0|1
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_email    ON users(email);


-- ── RESOURCES ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS resources (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           VARCHAR(120) NOT NULL UNIQUE,
    description    TEXT         NOT NULL DEFAULT '',
    total_capacity REAL         NOT NULL CHECK (total_capacity > 0),
    used_capacity  REAL         NOT NULL DEFAULT 0.0 CHECK (used_capacity >= 0),
    per_user_limit REAL         NOT NULL CHECK (per_user_limit > 0),
    priority_level INTEGER      NOT NULL DEFAULT 1 CHECK (priority_level BETWEEN 1 AND 5),
    is_active      INTEGER      NOT NULL DEFAULT 1,
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ── RESOURCE REQUESTS ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS resource_requests (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id)     ON DELETE CASCADE,
    resource_id      INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    requested_amount REAL    NOT NULL CHECK (requested_amount > 0),
    allocated_amount REAL    NOT NULL DEFAULT 0.0,
    status           VARCHAR(20) NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending','approved','rejected','overridden')),
    fairness_score   REAL    NOT NULL DEFAULT 0.0,
    rejection_reason TEXT    NOT NULL DEFAULT '',
    admin_note       TEXT    NOT NULL DEFAULT '',
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at      DATETIME
);

CREATE INDEX IF NOT EXISTS idx_rr_user     ON resource_requests(user_id);
CREATE INDEX IF NOT EXISTS idx_rr_resource ON resource_requests(resource_id);
CREATE INDEX IF NOT EXISTS idx_rr_status   ON resource_requests(status);
CREATE INDEX IF NOT EXISTS idx_rr_created  ON resource_requests(created_at);


-- ── AUDIT LOG ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     VARCHAR(120) NOT NULL,
    detail     TEXT         NOT NULL DEFAULT '',
    created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_audit_actor   ON audit_log(actor_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at);


-- ── SAMPLE SEED DATA (optional — remove in production) ────────────────────────
-- Admin user (password = "admin123" → bcrypt hash; regenerate with security.hash_password())
-- INSERT INTO users (username, email, hashed_password, role, reputation_score)
-- VALUES ('admin', 'admin@gov.example', '$2b$12$PLACEHOLDER_BCRYPT_HASH', 'admin', 0.9);

-- Sample resources
-- INSERT INTO resources (name, description, total_capacity, per_user_limit, priority_level)
-- VALUES
--   ('National Dataset Alpha', 'Census and demographic data', 1000.0, 50.0, 4),
--   ('Compute Cluster Beta',   'HPC allocation in GPU-hours',  500.0, 20.0, 5),
--   ('Research Subsidy Fund',  'Annual grant pool in USD k',   200.0, 10.0, 3);
