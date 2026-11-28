CREATE TABLE ll_modern.jobs (
    job_id text PRIMARY KEY CHECK (job_id ~ '^[0-9a-f]{64}$'),
    repository_id text NOT NULL REFERENCES ll_modern.repositories(repository_id),
    request jsonb NOT NULL CHECK (jsonb_typeof(request)='object'),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','succeeded','failed')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
    lease_token text,
    lease_until timestamptz,
    available_at timestamptz NOT NULL DEFAULT now(),
    proposal_id text REFERENCES ll_modern.proposals(proposal_id),
    error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((status='running')=(lease_token IS NOT NULL AND lease_until IS NOT NULL)),
    CHECK ((status='succeeded')=(proposal_id IS NOT NULL))
);
CREATE INDEX jobs_claim ON ll_modern.jobs(status,available_at,lease_until,created_at);
