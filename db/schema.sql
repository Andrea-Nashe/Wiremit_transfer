-- db/schema.sql
-- Wiremit Transfers Service Schema (PostgreSQL)

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

-- 1. Customers
CREATE TABLE customers (
    id          SERIAL PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE,
    phone       VARCHAR(30),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Recipients (each belongs to one customer)
CREATE TABLE recipients (
    id          SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    full_name   VARCHAR(120) NOT NULL,
    phone       VARCHAR(30) NOT NULL,
    country     VARCHAR(60) NOT NULL DEFAULT 'Zimbabwe',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Allows transfers to enforce that recipient belongs to the same customer
    CONSTRAINT uq_recipient_customer UNIQUE (id, customer_id)
);

-- 3. Transfers
CREATE TABLE transfers (
    id           SERIAL PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    recipient_id INTEGER NOT NULL,
    amount       NUMERIC(10, 2) NOT NULL CHECK (amount >= 10.00 AND amount <= 1000.00),
    fee          NUMERIC(10, 2) NOT NULL CHECK (fee >= 2.00),
    total        NUMERIC(10, 2) NOT NULL CHECK (total = amount + fee),
    status       VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Enforces ownership at the DB level
    CONSTRAINT fk_transfer_recipient_owner
        FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients(id, customer_id)
        ON DELETE RESTRICT
);

-- Indexes to optimize API lookups and analytical queries
CREATE INDEX idx_transfers_customer_created ON transfers (customer_id, created_at DESC);
CREATE INDEX idx_transfers_status_created   ON transfers (status, created_at);
CREATE INDEX idx_recipients_customer        ON recipients (customer_id);

-- ============================================================
-- Sample Data (4 customers, 5 recipients, 12 transfers)
-- Note: Customer 4 (Chipo) intentionally has 0 transfers for Query (c).
-- ============================================================

INSERT INTO customers (full_name, email, phone) VALUES
    ('Tendai Moyo',      'tendai.moyo@example.com',      '+263771000001'),
    ('Rumbidzai Ndlovu', 'rumbidzai.ndlovu@example.com', '+263771000002'),
    ('Farai Chikwanda',  'farai.chikwanda@example.com',  '+263771000003'),
    ('Chipo Mutasa',     'chipo.mutasa@example.com',     '+263771000004');

INSERT INTO recipients (customer_id, full_name, phone, country) VALUES
    (1, 'Nyasha Moyo',      '+263772000001', 'Zimbabwe'),
    (1, 'Tawanda Moyo',     '+263772000002', 'Zimbabwe'),
    (2, 'Sipho Ndlovu',     '+263772000003', 'Zimbabwe'),
    (3, 'Blessing Gumbo',   '+263772000004', 'Zimbabwe'),
    (4, 'Rutendo Mutasa',   '+263772000005', 'Zimbabwe');

-- Mix of statuses and dates (older than 1 hour, recent, and previous month)
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    -- PENDING older than 1 hour (matches Query a)
    (1, 1, 100.00,  3.00,  103.00, 'PENDING',   NOW() - INTERVAL '3 hours'),
    (2, 3,  50.00,  2.00,   52.00, 'PENDING',   NOW() - INTERVAL '2 hours 30 minutes'),
    -- PENDING within the last hour (should NOT match Query a)
    (1, 2,  25.00,  2.00,   27.00, 'PENDING',   NOW() - INTERVAL '20 minutes'),
    -- PAID this month (matches Query b)
    (1, 1, 500.00, 15.00,  515.00, 'PAID',      NOW() - INTERVAL '2 days'),
    (1, 2, 200.00,  6.00,  206.00, 'PAID',      NOW() - INTERVAL '4 days'),
    (2, 3, 800.00, 24.00,  824.00, 'PAID',      NOW() - INTERVAL '1 day'),
    (3, 4, 150.00,  4.50,  154.50, 'PAID',      NOW() - INTERVAL '3 days'),
    (3, 4,  66.67,  2.00,   68.67, 'PAID',      NOW() - INTERVAL '5 hours'),
    -- FAILED and CANCELLED this month
    (2, 3, 120.00,  3.60,  123.60, 'FAILED',    NOW() - INTERVAL '1 day'),
    (3, 4,  40.00,  2.00,   42.00, 'CANCELLED', NOW() - INTERVAL '6 hours'),
    -- Previous month transfers (should NOT be counted in Query b)
    (1, 1, 900.00, 27.00,  927.00, 'PAID',      DATE_TRUNC('month', NOW()) - INTERVAL '5 days'),
    (2, 3, 300.00,  9.00,  309.00, 'PAID',      DATE_TRUNC('month', NOW()) - INTERVAL '10 days');