-- P55 Customer Identity Resolution & Golden Record Pack (SAMPLE)
-- SQLite schema: source records -> scored pairs -> clusters -> golden.
DROP TABLE IF EXISTS review_queue;
DROP TABLE IF EXISTS golden_records;
DROP TABLE IF EXISTS clusters;
DROP TABLE IF EXISTS match_pairs;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS source_records;

CREATE TABLE source_records (
    source_record_id TEXT PRIMARY KEY,
    source_system    TEXT NOT NULL CHECK (source_system IN ('POS','ONLINE','LOYALTY')),
    source_customer_id TEXT,
    full_name TEXT, phone TEXT, email TEXT, city TEXT, address TEXT,
    created_at TEXT, updated_at TEXT,
    phone_norm TEXT, email_norm TEXT, name_norm TEXT,
    city_norm TEXT, address_norm TEXT
);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    source_record_id TEXT NOT NULL REFERENCES source_records(source_record_id),
    source_system TEXT, order_date TEXT, status TEXT, amount_pkr REAL
);

CREATE TABLE match_pairs (
    pair_id INTEGER PRIMARY KEY,
    record_a TEXT NOT NULL REFERENCES source_records(source_record_id),
    record_b TEXT NOT NULL REFERENCES source_records(source_record_id),
    score REAL NOT NULL, tier TEXT NOT NULL
        CHECK (tier IN ('auto','review','no_match')),
    phone_exact INTEGER, email_exact INTEGER,
    name_sim REAL, city_same INTEGER, address_sim REAL,
    reasons TEXT, trap TEXT,
    UNIQUE (record_a, record_b)
);

CREATE TABLE clusters (
    source_record_id TEXT PRIMARY KEY
        REFERENCES source_records(source_record_id),
    cluster_id TEXT NOT NULL
);

CREATE TABLE golden_records (
    golden_id TEXT PRIMARY KEY,
    full_name TEXT, phone TEXT, email TEXT, city TEXT, address TEXT,
    record_count INTEGER, source_systems TEXT, source_record_ids TEXT,
    first_seen TEXT, last_seen TEXT,
    completed_orders INTEGER, revenue_pkr REAL
);

CREATE TABLE review_queue (
    pair_id INTEGER PRIMARY KEY REFERENCES match_pairs(pair_id),
    record_a TEXT, record_b TEXT, score REAL, reasons TEXT,
    suggested_action TEXT
);

CREATE INDEX idx_pairs_tier ON match_pairs(tier);
CREATE INDEX idx_clusters_cluster ON clusters(cluster_id);
CREATE INDEX idx_orders_record ON orders(source_record_id);
