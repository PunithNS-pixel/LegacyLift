ALTER TABLE ll_modern.projects ADD COLUMN profile text NOT NULL DEFAULT 'cobol-python';
ALTER TABLE ll_modern.projects ADD COLUMN strategy text NOT NULL DEFAULT 'verified_units';
CREATE TABLE ll_modern.project_parts (
 project_id text NOT NULL REFERENCES ll_modern.projects(project_id),
 part_id text NOT NULL,
 descriptor jsonb NOT NULL,
 status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','generated','failed')),
 attempts integer NOT NULL DEFAULT 0,
 error text,
 artifact jsonb,
 PRIMARY KEY(project_id,part_id)
);
