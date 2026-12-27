UPDATE jobs
SET done = 1
WHERE done = 0
ORDER BY id DESC
LIMIT 1;
