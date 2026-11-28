-- Preserve historical candidates and evidence. Stop only unfinished legacy split plans.
UPDATE ll_modern.projects p
SET status='failed', error='Old split-file plan; restart full modernization from saved source', updated_at=now()
WHERE p.strategy='candidate_parts' AND p.status IN ('queued','active')
AND EXISTS (SELECT 1 FROM ll_modern.project_parts s WHERE s.project_id=p.project_id
    AND s.descriptor->>'whole_file' IS DISTINCT FROM 'true');

UPDATE ll_modern.project_parts s
SET status='failed', error='Old split-file plan; restart full modernization from saved source'
WHERE s.status='queued' AND EXISTS (SELECT 1 FROM ll_modern.projects p
    WHERE p.project_id=s.project_id AND p.error='Old split-file plan; restart full modernization from saved source');
