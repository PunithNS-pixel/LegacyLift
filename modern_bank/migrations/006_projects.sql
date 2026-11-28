CREATE TABLE ll_modern.projects (
 project_id text PRIMARY KEY,
 label text NOT NULL,
 origin text NOT NULL,
 files jsonb NOT NULL,
 assessment jsonb NOT NULL,
 graph jsonb NOT NULL,
 runs jsonb NOT NULL DEFAULT '{}'::jsonb,
 status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','active','complete','review_required','failed')),
 error text,
 attempts integer NOT NULL DEFAULT 0,
 updated_at timestamptz NOT NULL DEFAULT now(),
 created_at timestamptz NOT NULL DEFAULT now()
);
