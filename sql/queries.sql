-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). helpers.py sets the search_path to this project's schema, so use bare table names.
-- Synthetic data: a simulated 4-week A/B test of the SIPP pension page (arm = today or plain_words).

-- name: viewers_by_segment
-- Who opens the pension page, by the rule that sets their access date.
SELECT segment,
       COUNT(*) AS viewers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_viewers,
       MIN(access_date) AS earliest_access, MAX(access_date) AS latest_access
FROM sipp_customers
GROUP BY segment
ORDER BY viewers DESC;

-- name: pension_calls_per_1000
-- The headline: pension-age calls within 7 days of viewing, per 1,000 viewers, by arm.
WITH first_call AS (
  SELECT c.customer_id, MIN(k.call_date::date - c.view_date::date) AS day
  FROM sipp_customers c
  JOIN calls k ON k.customer_id = c.customer_id AND k.reason = 'pension_age'
  GROUP BY c.customer_id
)
SELECT c.arm,
       COUNT(*) AS viewers,
       COUNT(f.customer_id) FILTER (WHERE f.day BETWEEN 0 AND 6) AS called_7d,
       ROUND(1000.0 * COUNT(f.customer_id) FILTER (WHERE f.day BETWEEN 0 AND 6) / COUNT(*), 1) AS per_1000
FROM sipp_customers c
LEFT JOIN first_call f ON f.customer_id = c.customer_id
GROUP BY c.arm
ORDER BY c.arm DESC;

-- name: calls_by_segment
-- Where the screen helps most: the same rate per segment, both arms side by side.
WITH called AS (
  SELECT c.customer_id, c.segment, c.arm,
         EXISTS (SELECT 1 FROM calls k WHERE k.customer_id = c.customer_id AND k.reason = 'pension_age'
                 AND k.call_date::date - c.view_date::date BETWEEN 0 AND 6) AS called_7d
  FROM sipp_customers c
)
SELECT segment,
       ROUND(1000.0 * AVG(called_7d::int) FILTER (WHERE arm = 'today'), 1) AS today_per_1000,
       ROUND(1000.0 * AVG(called_7d::int) FILTER (WHERE arm = 'plain_words'), 1) AS plain_per_1000,
       ROUND(100 * (1 - AVG(called_7d::int) FILTER (WHERE arm = 'plain_words')
                      / NULLIF(AVG(called_7d::int) FILTER (WHERE arm = 'today'), 0)), 0) AS pct_fewer
FROM called
GROUP BY segment
ORDER BY today_per_1000 DESC;

-- name: days_to_call
-- How soon after viewing people call: a running share that justifies the 7-day window.
WITH d AS (
  SELECT k.call_date::date - c.view_date::date AS day, COUNT(*) AS calls
  FROM calls k JOIN sipp_customers c USING (customer_id)
  WHERE k.reason = 'pension_age' AND c.arm = 'today'
  GROUP BY 1
)
SELECT day, calls,
       ROUND(100.0 * SUM(calls) OVER (ORDER BY day) / SUM(calls) OVER (), 1) AS cumulative_pct,
       calls - LAG(calls) OVER (ORDER BY day) AS change_vs_day_before
FROM d
ORDER BY day;

-- name: call_reasons
-- Why these customers phone, with queue and agent minutes (both arms, whole period).
SELECT reason,
       COUNT(*) AS calls,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_calls,
       ROUND(AVG(wait_minutes) FILTER (WHERE channel = 'phone')::numeric, 1) AS avg_wait_min,
       ROUND(AVG(handle_minutes)::numeric, 1) AS avg_handle_min,
       RANK() OVER (ORDER BY COUNT(*) DESC) AS rank
FROM calls
GROUP BY reason
ORDER BY calls DESC;

-- name: minutes_per_1000
-- Agent and customer time on pension-age calls within 7 days, per 1,000 viewers in each arm.
WITH v AS (SELECT arm, COUNT(*) AS viewers FROM sipp_customers GROUP BY arm),
k AS (
  SELECT c.arm,
         COUNT(*) AS calls,
         COUNT(*) FILTER (WHERE k.channel = 'callback') AS callbacks,
         SUM(k.handle_minutes) AS agent_min,
         SUM(k.handle_minutes + k.wait_minutes) AS customer_min
  FROM calls k JOIN sipp_customers c USING (customer_id)
  WHERE k.reason = 'pension_age' AND k.call_date::date - c.view_date::date BETWEEN 0 AND 6
  GROUP BY c.arm
)
SELECT v.arm, k.calls, k.callbacks,
       ROUND((1000 * k.agent_min / v.viewers)::numeric, 0) AS agent_min_per_1000,
       ROUND((1000 * k.customer_min / v.viewers)::numeric, 0) AS customer_min_per_1000
FROM v JOIN k USING (arm)
ORDER BY v.arm DESC;
