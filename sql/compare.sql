-- MySQL 8: keep latest run per experiment signature, then rank stations by changes.
WITH ranked AS (
 SELECT id,ROW_NUMBER() OVER (PARTITION BY signature ORDER BY id DESC) AS rn
 FROM experiments
)
SELECT a.station, COUNT(*) as experiments,
 SUM(a.miss-b.miss) AS avoided_misses,
 SUM(a.blocked-b.blocked) AS avoided_overflow
FROM ranked r JOIN station_outcomes a ON r.id=a.experiment AND a.policy=1
JOIN station_outcomes b ON a.experiment=b.experiment AND a.station=b.station AND b.policy=2
WHERE r.rn=1
GROUP BY a.station ORDER BY avoided_misses DESC, a.station;
