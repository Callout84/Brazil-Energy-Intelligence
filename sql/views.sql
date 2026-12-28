-- 1 MWmed over a verified one-hour interval = 1 MWh; no extra factor of 24.
-- SIN is a direct national rollup from ONS; filter it separately, never sum with regions.
CREATE VIEW v_daily AS
WITH agg AS (
 SELECT f.date, f.subsystem_id, COUNT(*) AS observed_hours,
 COUNT(load_mw) AS n_load, COUNT(hydro_mw) AS n_hydro,
 COUNT(thermal_mw) AS n_thermal, COUNT(wind_mw) AS n_wind,
 COUNT(solar_mw) AS n_solar, COUNT(net_interchange_mw) AS n_interchange,
 SUM(load_mw) AS load_sum, SUM(hydro_mw) AS hydro_sum,
 SUM(thermal_mw) AS thermal_sum, SUM(wind_mw) AS wind_sum,
 SUM(solar_mw) AS solar_sum, SUM(net_interchange_mw) AS net_sum,
 MAX(load_mw) AS peak, MIN(load_mw) AS trough, AVG(load_mw) AS mean
 FROM fact_hourly f GROUP BY f.date,f.subsystem_id
), peak_rank AS (
 SELECT date,subsystem_id,hour, ROW_NUMBER() OVER (
  PARTITION BY date,subsystem_id ORDER BY load_mw DESC,hour ASC
 ) AS rank FROM fact_hourly WHERE load_mw IS NOT NULL
)
SELECT d.date,s.subsystem_id,s.subsystem,COALESCE(a.observed_hours,0) AS observed_hours,
 d.expected_hours,
 CASE WHEN a.n_load=d.expected_hours THEN a.load_sum END AS load_mwh,
 CASE WHEN a.n_hydro=d.expected_hours THEN a.hydro_sum END AS hydro_mwh,
 CASE WHEN a.n_thermal=d.expected_hours THEN a.thermal_sum END AS thermal_mwh,
 CASE WHEN a.n_wind=d.expected_hours THEN a.wind_sum END AS wind_mwh,
 CASE WHEN a.n_solar=d.expected_hours THEN a.solar_sum END AS solar_mwh,
 CASE WHEN a.n_hydro=d.expected_hours AND a.n_thermal=d.expected_hours
 AND a.n_wind=d.expected_hours AND a.n_solar=d.expected_hours
 THEN a.hydro_sum+a.thermal_sum+a.wind_sum+a.solar_sum END AS generation_mwh,
 CASE WHEN a.n_load=d.expected_hours THEN a.peak END AS peak_load_mw,
 CASE WHEN a.n_load=d.expected_hours THEN a.trough END AS min_load_mw,
 CASE WHEN a.n_load=d.expected_hours THEN a.mean END AS load_mean_mw,
 CASE WHEN a.n_load=d.expected_hours THEN p.hour END AS peak_hour,
 CASE WHEN a.n_interchange=d.expected_hours THEN a.net_sum END AS net_interchange_mwh,
 CASE WHEN a.observed_hours=d.expected_hours AND a.n_load=d.expected_hours
 AND a.n_hydro=d.expected_hours AND a.n_thermal=d.expected_hours
 AND a.n_wind=d.expected_hours AND a.n_solar=d.expected_hours THEN 1 ELSE 0 END AS complete_day
FROM dim_date d CROSS JOIN dim_subsystem s
LEFT JOIN agg a ON a.date=d.date AND a.subsystem_id=s.subsystem_id
LEFT JOIN peak_rank p ON p.date=d.date AND p.subsystem_id=s.subsystem_id AND p.rank=1;

-- n_intervals counts non-null load measurements, not number of raw rows.
CREATE VIEW v_hourly_profile AS
SELECT d.month,f.subsystem_id,f.hour,AVG(f.load_mw) AS avg_load_mw,
 COUNT(f.load_mw) AS n_intervals,MAX(f.load_mw) AS peak_load_mw
FROM fact_hourly f JOIN dim_date d ON f.date=d.date
GROUP BY d.month,f.subsystem_id,f.hour;

-- Directional gross energy: when signed origin->destination is negative,
-- count abs(value) in its reverse direction, not as negative energy.
-- Both directions exist for each corridor/day, even if observed flow is zero.
CREATE VIEW v_interchange_daily AS
WITH agg AS (
 SELECT date,origin,destination,COUNT(*) AS observed_hours,COUNT(signed_flow_mw) AS valid_hours,
 SUM(CASE WHEN signed_flow_mw > 0 THEN signed_flow_mw ELSE 0 END) AS forward,
 SUM(CASE WHEN signed_flow_mw < 0 THEN -signed_flow_mw ELSE 0 END) AS reverse
 FROM fact_interchange_hourly GROUP BY date,origin,destination
), skeleton AS (
 SELECT d.date,c.origin,c.destination,d.expected_hours,
 COALESCE(a.observed_hours,0) AS observed_hours,
 CASE WHEN a.valid_hours=d.expected_hours THEN a.forward END AS forward,
 CASE WHEN a.valid_hours=d.expected_hours THEN a.reverse END AS reverse,
 CASE WHEN a.valid_hours=d.expected_hours THEN 1 ELSE 0 END AS complete_day
 FROM dim_date d CROSS JOIN dim_corridor c
 LEFT JOIN agg a ON a.date=d.date AND a.origin=c.origin AND a.destination=c.destination
)
SELECT date,origin,destination,forward AS flow_mwh,observed_hours,expected_hours,complete_day FROM skeleton
UNION ALL
SELECT date,destination AS origin,origin AS destination,reverse AS flow_mwh,
 observed_hours,expected_hours,complete_day FROM skeleton;

-- Example analytical windows: change versus seven days ago; missing dates explicit.
CREATE VIEW v_load_weekly_comparison AS
SELECT date,subsystem_id,load_mwh,
 LAG(load_mwh,7) OVER (PARTITION BY subsystem_id ORDER BY date) AS previous_week_load_mwh,
 CASE WHEN LAG(load_mwh,7) OVER (PARTITION BY subsystem_id ORDER BY date)>0
 THEN 100.0*(load_mwh/LAG(load_mwh,7) OVER (PARTITION BY subsystem_id ORDER BY date)-1) END AS change_pct
FROM v_daily;
