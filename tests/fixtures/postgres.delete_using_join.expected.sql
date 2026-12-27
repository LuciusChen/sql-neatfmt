DELETE FROM jobs
USING pending JOIN allowed ON pending.id = allowed.id
WHERE jobs.id = pending.id;
