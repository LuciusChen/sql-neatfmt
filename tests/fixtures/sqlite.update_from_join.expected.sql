UPDATE jobs AS j
SET retry = 1
FROM pending AS p JOIN allowed AS a ON p.id = a.id
WHERE j.id = p.id;
