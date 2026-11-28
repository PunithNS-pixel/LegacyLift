CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
CREATE SCHEMA IF NOT EXISTS ll_modern;
CREATE TABLE ll_modern.repositories (
    repository_id text PRIMARY KEY CHECK (repository_id ~ '^[0-9a-f]{64}$'),
    model text NOT NULL,
    files jsonb NOT NULL CHECK (jsonb_typeof(files)='object'),
    manifest jsonb NOT NULL,
    chunk_count integer NOT NULL CHECK (chunk_count BETWEEN 1 AND 1000),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE ll_modern.chunks (
    repository_id text NOT NULL REFERENCES ll_modern.repositories(repository_id),
    path text NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    start_char integer NOT NULL CHECK (start_char >= 0),
    content text NOT NULL,
    embedding public.vector(768) NOT NULL,
    PRIMARY KEY (repository_id,path,ordinal)
);
CREATE TABLE ll_modern.proposals (
    proposal_id text PRIMARY KEY CHECK (proposal_id ~ '^[0-9a-f]{64}$'),
    repository_id text REFERENCES ll_modern.repositories(repository_id),
    artifact jsonb NOT NULL CHECK (artifact->>'status'='unverified' AND artifact->>'deployment_allowed'='false'),
    created_at timestamptz NOT NULL DEFAULT now()
);
