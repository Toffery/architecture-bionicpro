CREATE SCHEMA crm;
CREATE TABLE crm.clients (
    client_id integer PRIMARY KEY,
    issuer text NOT NULL,
    subject uuid NOT NULL,
    UNIQUE (issuer, subject)
);
CREATE TABLE crm.orders (
    order_id integer PRIMARY KEY,
    client_id integer NOT NULL REFERENCES crm.clients
);
CREATE TABLE crm.prostheses (
    prosthesis_id text PRIMARY KEY,
    order_id integer NOT NULL REFERENCES crm.orders
);

CREATE SCHEMA telemetry;
CREATE TABLE telemetry.events (
    event_id bigint PRIMARY KEY,
    prosthesis_id text NOT NULL,
    occurred_at timestamptz NOT NULL,
    response_ms integer NOT NULL CHECK (response_ms >= 0)
);
CREATE INDEX events_by_time ON telemetry.events (occurred_at);

SET TIME ZONE 'UTC';
INSERT INTO telemetry.events VALUES
    (1, 'BP-101', CURRENT_DATE - 3 + TIME '12:00', 90),
    (2, 'BP-201', CURRENT_DATE - 3 + TIME '23:59:59', 85),
    (3, 'BP-101', CURRENT_DATE - 1 + TIME '00:00', 80),
    (4, 'BP-101', CURRENT_DATE - 1 + TIME '12:00', 120),
    (5, 'BP-102', CURRENT_DATE - 1 + TIME '14:00', 75),
    (6, 'BP-201', CURRENT_DATE - 1 + TIME '15:00', 110),
    (7, 'BP-301', CURRENT_DATE - 1 + TIME '16:00', 95),
    (8, 'BP-101', CURRENT_DATE + TIME '00:00', 50);
