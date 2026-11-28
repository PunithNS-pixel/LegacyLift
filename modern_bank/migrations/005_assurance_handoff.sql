CREATE TABLE ll_modern.reviews (
    run_id text NOT NULL,
    unit_id text NOT NULL,
    revision integer NOT NULL CHECK (revision BETWEEN 0 AND 2),
    proposal_id text NOT NULL REFERENCES ll_modern.proposals(proposal_id),
    report_id text NOT NULL UNIQUE CHECK (report_id ~ '^[0-9a-f]{64}$'),
    report jsonb NOT NULL,
    repair_job_id text REFERENCES ll_modern.jobs(job_id),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id,unit_id,revision),
    FOREIGN KEY (run_id,unit_id) REFERENCES ll_modern.run_units(run_id,unit_id)
);
