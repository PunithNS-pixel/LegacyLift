CREATE SCHEMA IF NOT EXISTS ll_data;
CREATE TABLE IF NOT EXISTS ll_data.customers(customer_id text PRIMARY KEY,name text NOT NULL);
CREATE TABLE IF NOT EXISTS ll_data.accounts(account_id text PRIMARY KEY,customer_id text NOT NULL REFERENCES ll_data.customers,balance bigint NOT NULL CHECK(balance>=0));
CREATE TABLE IF NOT EXISTS ll_data.transactions(transaction_id text PRIMARY KEY,account_id text NOT NULL REFERENCES ll_data.accounts,amount bigint NOT NULL);
CREATE TABLE IF NOT EXISTS ll_data.interest(interest_id text PRIMARY KEY,account_id text NOT NULL REFERENCES ll_data.accounts,amount bigint NOT NULL CHECK(amount>=0));
