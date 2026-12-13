-- WasteWise Desa Mentari: SQLite database schema
-- Owner: tech lead (Stewart). Explained table by table in docs/DATABASE.md.
--
-- Rules for everyone:
--   * Never store a phone number. Residents are identified only by reporter_hash
--     (a salted SHA-256 of the number, see core/privacy.py).
--   * Times are local Malaysian time as text: 'YYYY-MM-DDTHH:MM:SS'.
--   * Flag any change to this file to the tech lead first (it affects every module).

-- Places residents can pick by number in WhatsApp (8-10 confirmed with the JMB/MC).
CREATE TABLE IF NOT EXISTS landmarks (
    id          INTEGER PRIMARY KEY,
    number      INTEGER NOT NULL UNIQUE,              -- number residents reply with
    name        TEXT    NOT NULL,
    lat         REAL    NOT NULL,
    lng         REAL    NOT NULL,
    owner       TEXT    NOT NULL DEFAULT 'JMB/MC'
                CHECK (owner IN ('JMB/MC', 'MBPJ')),  -- who cleans it: strata or council
    near_drain  INTEGER NOT NULL DEFAULT 0 CHECK (near_drain IN (0, 1)),  -- used by the risk score
    active      INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

-- One row per WhatsApp number that has messaged the bot. No number, no name.
CREATE TABLE IF NOT EXISTS reporters (
    reporter_hash TEXT PRIMARY KEY,
    language      TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ms', 'zh', 'ta')),
    first_seen    TEXT NOT NULL,
    last_seen     TEXT NOT NULL
);

-- One row per report. A duplicate report is still a row, linked to the first case.
CREATE TABLE IF NOT EXISTS cases (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    ref               TEXT    UNIQUE,                 -- 'WW-0001', shown to residents
    created_at        TEXT    NOT NULL,
    source            TEXT    NOT NULL
                      CHECK (source IN ('whatsapp', 'fake', 'assisted', 'seed')),
    reporter_hash     TEXT    REFERENCES reporters(reporter_hash),  -- NULL for assisted reports
    language          TEXT,
    landmark_id       INTEGER NOT NULL REFERENCES landmarks(id),
    description       TEXT,                           -- assisted reports

    -- AI tag from ai_evaluation/tagger.py (arrives a few seconds after the report)
    ai_tag            TEXT,                           -- one of the 6 labels or 'error'; NULL = not tagged
    ai_confidence     REAL,
    ai_reason         TEXT,
    ai_model          TEXT,
    size              TEXT,                           -- none / small / medium / large
    standing_water    INTEGER,                        -- 0 / 1
    needs_review      INTEGER NOT NULL DEFAULT 0,     -- low confidence: JMB/MC should check
    tagged_at         TEXT,
    final_tag         TEXT,                           -- label set by the JMB/MC; wins over ai_tag

    -- Health risk from ai_evaluation/risk.py
    risk_score        INTEGER,                        -- 0-100, NULL = can't score yet
    risk_level        TEXT,                           -- High / Medium / Low / None / Unknown
    risk_reasons      TEXT,                           -- JSON list of strings

    -- Workflow
    status            TEXT    NOT NULL DEFAULT 'New'
                      CHECK (status IN ('New', 'Assigned', 'Escalated', 'Resolved', 'Returned')),
    assigned_to       TEXT,                           -- a team, not a person's name
    escalation_note   TEXT,
    duplicate_of      INTEGER REFERENCES cases(id),   -- set by the duplicate rule
    duplicate_reason  TEXT,
    returned          INTEGER NOT NULL DEFAULT 0,     -- came back within 14 days of a cleanup
    previous_case_id  INTEGER REFERENCES cases(id),   -- the case that was cleaned up before
    processed_at      TEXT,                           -- when the rules last ran
    resolved_at       TEXT
);
CREATE INDEX IF NOT EXISTS idx_cases_landmark_time ON cases(landmark_id, created_at);
CREATE INDEX IF NOT EXISTS idx_cases_status        ON cases(status);
CREATE INDEX IF NOT EXISTS idx_cases_duplicate     ON cases(duplicate_of);

-- Photos saved in data/photos/. 'before' = the report, 'after' = the cleaned spot.
CREATE TABLE IF NOT EXISTS photos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id     INTEGER NOT NULL REFERENCES cases(id),
    kind        TEXT    NOT NULL CHECK (kind IN ('before', 'after')),
    file_name   TEXT    NOT NULL,
    sha256      TEXT    NOT NULL,                     -- finds the exact same photo sent twice
    created_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_photos_case ON photos(case_id);
CREATE INDEX IF NOT EXISTS idx_photos_hash ON photos(sha256);

-- Everything that happened to a case: the timeline on the case page.
CREATE TABLE IF NOT EXISTS case_events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id  INTEGER NOT NULL REFERENCES cases(id),
    at       TEXT    NOT NULL,
    action   TEXT    NOT NULL,  -- reported, tagged, duplicate, returned, scored, assigned,
                                -- escalated, relabelled, resolved, notified, hotspot
    detail   TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_case ON case_events(case_id);

-- Every WhatsApp message the system sends on its own (alerts and closing messages).
CREATE TABLE IF NOT EXISTS notifications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT    NOT NULL,
    recipient_hash  TEXT    NOT NULL,
    recipient_role  TEXT    NOT NULL CHECK (recipient_role IN ('resident', 'jmb')),
    kind            TEXT    NOT NULL,   -- new_case, hotspot, closing
    case_id         INTEGER REFERENCES cases(id),
    landmark_id     INTEGER REFERENCES landmarks(id),
    body            TEXT    NOT NULL,
    status          TEXT    NOT NULL,   -- queued, sent, demo, pending, delivered_on_reply, failed
    error           TEXT,
    sent_at         TEXT
);
CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient_hash, id);
