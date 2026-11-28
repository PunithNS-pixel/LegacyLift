CREATE TABLE ll_modern.runs (
    run_id text PRIMARY KEY CHECK (run_id ~ '^[0-9a-f]{64}$'),
    repository_id text NOT NULL REFERENCES ll_modern.repositories(repository_id),
    request jsonb NOT NULL,
    plan jsonb NOT NULL,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','proposals_ready','review_required')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE ll_modern.run_units (
    run_id text NOT NULL REFERENCES ll_modern.runs(run_id),
    unit_id text NOT NULL,
    state text NOT NULL CHECK (state IN ('waiting','submitted','generated','context_only','blocked','failed')),
    job_id text REFERENCES ll_modern.jobs(job_id),
    reason text,
    PRIMARY KEY (run_id,unit_id),
    CHECK ((state IN ('submitted','generated','failed')) = (job_id IS NOT NULL))
);
CREATE INDEX runs_active ON ll_modern.runs(status,updated_at,run_id);
