-- Quality checks are mutually exclusive in this order.
CREATE OR REPLACE TABLE tagged AS
WITH records AS (
 SELECT filename,ride_id, rideable_type AS kind, member_casual AS segment,
   try_cast(started_at AS timestamp) AS t, try_cast(ended_at AS timestamp) AS e,
   start_station_id AS src,end_station_id AS dst,start_station_name AS station_name,
   try_cast(start_lng AS double) AS lon,try_cast(start_lat AS double) AS lat,
   row_number() OVER (PARTITION BY ride_id ORDER BY filename,started_at,start_station_id,end_station_id,ended_at) AS rn
 FROM read_csv('data/stage/*.csv',header=true,all_varchar=true,filename=true,union_by_name=true)
)
SELECT *,CASE
 WHEN ride_id IS NULL OR rn>1 THEN 'id'
 WHEN t IS NULL OR e IS NULL OR e<=t OR e>t+interval '2 hour' OR t<'2024-07-01' OR t>='2025-10-01' THEN 'time'
 WHEN src IS NULL OR dst IS NULL OR station_name IS NULL THEN 'station'
 WHEN NOT regexp_matches(src,'^(JC|HB)[0-9]+$') OR NOT regexp_matches(dst,'^(JC|HB)[0-9]+$') THEN 'boundary'
 WHEN lon IS NULL OR lat IS NULL OR lon NOT BETWEEN -74.13 AND -74.00 OR lat NOT BETWEEN 40.66 AND 40.78 THEN 'coordinate'
 ELSE 'ok' END AS verdict
FROM records;

CREATE OR REPLACE TABLE stations AS
SELECT src AS id, mode(station_name ORDER BY station_name) AS label,median(lon) AS lon,median(lat) AS lat,
 count(*) AS aug_rides
FROM tagged WHERE verdict='ok' AND t>='2025-08-01' AND t<'2025-09-01'
GROUP BY src HAVING count(*)>=120 ORDER BY src;

CREATE OR REPLACE TABLE trips AS
SELECT ride_id,t,e,src,dst,kind,segment FROM tagged
WHERE verdict='ok' AND src IN (SELECT id FROM stations) AND dst IN (SELECT id FROM stations)
ORDER BY t,ride_id;
COPY trips TO 'data/trips.parquet' (FORMAT PARQUET,COMPRESSION ZSTD);

CREATE OR REPLACE TABLE hourly AS
SELECT date_trunc('hour',event_at) AS ts,id,sum(borrow)::INT AS departures,
       (count(*)-sum(borrow))::INT AS arrivals
FROM (SELECT t AS event_at,src AS id,1 AS borrow FROM trips
      UNION ALL SELECT e,dst,0 FROM trips)
GROUP BY 1,2 ORDER BY 1,2;
