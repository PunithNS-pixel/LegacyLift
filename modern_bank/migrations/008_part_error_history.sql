ALTER TABLE ll_modern.project_parts ADD COLUMN error_history jsonb NOT NULL DEFAULT '[]'::jsonb;
