PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS ticket_events;
DROP TABLE IF EXISTS billing_ledger;
DROP TABLE IF EXISTS tickets;
DROP TABLE IF EXISTS subscribers;
DROP TABLE IF EXISTS plans;

CREATE TABLE plans (
    plan_id TEXT PRIMARY KEY,
    monthly_inr REAL NOT NULL CHECK (monthly_inr >= 0),
    daily_gb REAL NOT NULL CHECK (daily_gb > 0),
    validity_days INTEGER NOT NULL CHECK (validity_days > 0)
);

CREATE TABLE subscribers (
    subscriber_id TEXT PRIMARY KEY,
    phone TEXT NOT NULL UNIQUE,
    metro TEXT NOT NULL CHECK (metro IN ('Delhi NCR', 'Mumbai', 'Bengaluru', 'Kolkata')),
    plan_id TEXT NOT NULL REFERENCES plans(plan_id),
    tenure_months INTEGER NOT NULL CHECK (tenure_months >= 0),
    base_charge_inr REAL NOT NULL CHECK (base_charge_inr >= 0),
    extra_charge_inr REAL NOT NULL CHECK (extra_charge_inr >= 0),
    total_bill_inr REAL NOT NULL CHECK (total_bill_inr >= 0),
    data_used_gb REAL NOT NULL CHECK (data_used_gb >= 0),
    voice_mins INTEGER NOT NULL CHECK (voice_mins >= 0),
    churn INTEGER NOT NULL CHECK (churn IN (0, 1))
);

CREATE TABLE tickets (
    ticket_id TEXT PRIMARY KEY,
    subscriber_id TEXT NOT NULL REFERENCES subscribers(subscriber_id),
    metro TEXT NOT NULL CHECK (metro IN ('Delhi NCR', 'Mumbai', 'Bengaluru', 'Kolkata')),
    category TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    resolution_hours REAL NOT NULL CHECK (resolution_hours >= 0),
    refund_inr REAL NOT NULL CHECK (refund_inr >= 0),
    created_day INTEGER NOT NULL CHECK (created_day BETWEEN 1 AND 31)
);

CREATE TABLE billing_ledger (
    ledger_id INTEGER PRIMARY KEY AUTOINCREMENT,
    subscriber_id TEXT NOT NULL REFERENCES subscribers(subscriber_id),
    billed_inr REAL NOT NULL CHECK (billed_inr >= 0),
    paid_inr REAL NOT NULL CHECK (paid_inr >= 0),
    payment_status TEXT NOT NULL CHECK (payment_status IN ('PAID', 'PARTIAL', 'OVERDUE'))
);

CREATE TABLE ticket_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL REFERENCES tickets(ticket_id),
    stage TEXT NOT NULL CHECK (stage IN ('OPENED', 'ASSIGNED', 'RESOLVED')),
    elapsed_hours REAL NOT NULL CHECK (elapsed_hours >= 0)
);

CREATE INDEX idx_subscribers_metro_plan ON subscribers(metro, plan_id);
CREATE INDEX idx_tickets_sub_prio ON tickets(subscriber_id, priority);
CREATE INDEX idx_billing_sub ON billing_ledger(subscriber_id);