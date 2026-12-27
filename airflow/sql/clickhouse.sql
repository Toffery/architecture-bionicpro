CREATE TABLE IF NOT EXISTS reports.daily_reports
(
    issuer String,
    subject UUID,
    client_id UInt32,
    report_date Date,
    prosthesis_id String,
    movement_count UInt64,
    avg_response_ms Float64,
    load_id UUID
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(report_date)
ORDER BY (issuer, subject, report_date, prosthesis_id, load_id);

CREATE TABLE IF NOT EXISTS reports.client_snapshots
(
    load_id UUID,
    issuer String,
    subject UUID,
    client_id UInt32
)
ENGINE = MergeTree
ORDER BY (load_id, issuer, subject);

CREATE TABLE IF NOT EXISTS reports.publications
(
    report_date Date,
    load_id UUID,
    published_at DateTime64(6, 'UTC') DEFAULT now64(6)
)
ENGINE = MergeTree
ORDER BY (report_date, published_at);

CREATE VIEW IF NOT EXISTS reports.ready_days AS
SELECT report_date, argMax(load_id, published_at) AS load_id
FROM reports.publications
GROUP BY report_date;

CREATE VIEW IF NOT EXISTS reports.report_mart AS
SELECT issuer, subject, client_id, report_date, prosthesis_id, movement_count, avg_response_ms
FROM reports.daily_reports
WHERE (report_date, load_id) IN (SELECT report_date, load_id FROM reports.ready_days);

CREATE VIEW IF NOT EXISTS reports.clients AS
SELECT issuer, subject, client_id
FROM reports.client_snapshots
WHERE load_id IN (SELECT load_id FROM reports.ready_days ORDER BY report_date DESC LIMIT 1);
