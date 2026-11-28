CREATE SCHEMA IF NOT EXISTS bank;
CREATE TABLE bank.accounts (
    account_id text PRIMARY KEY CHECK (account_id ~ '^ACC-[0-9]{4}$'),
    customer_id text NOT NULL CHECK (customer_id ~ '^CUS-[0-9]{4}$'),
    balance_paise bigint NOT NULL CHECK (balance_paise BETWEEN 0 AND 999999999999),
    account_type text NOT NULL CHECK (account_type IN ('SAVINGS','CURRENT')),
    status text NOT NULL CHECK (status IN ('ACTIVE','INACTIVE'))
);
CREATE TABLE bank.events (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id text UNIQUE NOT NULL CHECK (transaction_id ~ '^[A-Za-z0-9_-]{1,80}$'),
    request jsonb NOT NULL CHECK (jsonb_typeof(request)='object'),
    status text NOT NULL CHECK (status IN ('OK','ACCOUNT_EXISTS','ACCOUNT_NOT_FOUND','ACCOUNT_INACTIVE','INVALID_AMOUNT','INSUFFICIENT_FUNDS','BALANCE_OVERFLOW')),
    changes jsonb NOT NULL CHECK (jsonb_typeof(changes)='object'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (status = 'OK' OR changes = '{}'::jsonb)
);
CREATE TABLE bank.ledger (
    event_id bigint NOT NULL REFERENCES bank.events(event_id),
    account_id text NOT NULL REFERENCES bank.accounts(account_id),
    before_paise bigint CHECK (before_paise BETWEEN 0 AND 999999999999),
    after_paise bigint NOT NULL CHECK (after_paise BETWEEN 0 AND 999999999999),
    delta_paise bigint GENERATED ALWAYS AS (after_paise - coalesce(before_paise,0)) STORED,
    PRIMARY KEY(event_id,account_id)
);
CREATE INDEX ledger_account_event ON bank.ledger(account_id,event_id);
CREATE TABLE bank.metadata (key text PRIMARY KEY, value text NOT NULL);
