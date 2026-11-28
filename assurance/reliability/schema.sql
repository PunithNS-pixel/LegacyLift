CREATE TABLE IF NOT EXISTS accounts (
    account_id VARCHAR(20) PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    balance BIGINT NOT NULL CHECK (balance >= 0),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id VARCHAR(100) PRIMARY KEY,
    sender_id VARCHAR(20) NOT NULL REFERENCES accounts(account_id),
    receiver_id VARCHAR(20) REFERENCES accounts(account_id),
    amount BIGINT NOT NULL CHECK (amount > 0),
    transaction_type VARCHAR(20) NOT NULL
        CHECK (transaction_type IN ('TRANSFER', 'WITHDRAWAL')),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('COMMITTED', 'ROLLED_BACK')),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (transaction_type = 'TRANSFER'
         AND receiver_id IS NOT NULL
         AND sender_id <> receiver_id)
        OR
        (transaction_type = 'WITHDRAWAL'
         AND receiver_id IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS ledger_entries (
    entry_id BIGSERIAL PRIMARY KEY,
    transaction_id VARCHAR(100) NOT NULL
        REFERENCES transactions(transaction_id),
    account_id VARCHAR(20) NOT NULL
        REFERENCES accounts(account_id),
    amount BIGINT NOT NULL CHECK (amount <> 0),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (transaction_id, account_id)
);

CREATE INDEX IF NOT EXISTS idx_ledger_account
ON ledger_entries(account_id);

CREATE INDEX IF NOT EXISTS idx_transactions_sender
ON transactions(sender_id);

INSERT INTO accounts (account_id, customer_name, balance)
VALUES
    ('A001', 'Test Customer 1', 1000000),
    ('A002', 'Test Customer 2', 500000),
    ('A003', 'Test Customer 3', 300000),
    ('A004', 'Test Customer 4', 200000),
    ('A005', 'Test Customer 5', 100000)
ON CONFLICT (account_id) DO NOTHING;
