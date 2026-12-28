UPDATE jobs j
SET done = 1
FROM (SELECT id, job_id FROM events ORDER BY id DESC LIMIT 1) recent(event_id, id)
WHERE j.id = recent.id;
