-- name: q01_metro_revenue_summary
SELECT
    metro,
    COUNT(*) AS subscriber_count,
    ROUND(SUM(total_bill_inr), 2) AS total_revenue_inr,
    ROUND(AVG(total_bill_inr), 2) AS avg_arpu_inr,
    ROUND(AVG(churn) * 100.0, 2) AS churn_rate_pct
FROM subscribers
GROUP BY metro
ORDER BY total_revenue_inr DESC;

-- name: q02_plan_adoption_and_usage
SELECT
    p.plan_id,
    p.monthly_inr,
    COUNT(s.subscriber_id) AS active_subs,
    ROUND(AVG(s.data_used_gb), 2) AS avg_data_gb,
    ROUND(AVG(s.voice_mins), 1) AS avg_voice_mins
FROM plans p
LEFT JOIN subscribers s ON p.plan_id = s.plan_id
GROUP BY p.plan_id, p.monthly_inr
ORDER BY p.monthly_inr ASC;

-- name: q03_ticket_sla_by_priority
SELECT
    priority,
    COUNT(*) AS ticket_count,
    ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours,
    ROUND(SUM(refund_inr), 2) AS total_refund_inr
FROM tickets
GROUP BY priority
ORDER BY avg_resolution_hours DESC;

-- name: q04_high_value_churn_risk
SELECT
    subscriber_id,
    metro,
    plan_id,
    tenure_months,
    total_bill_inr
FROM subscribers
WHERE churn = 1 AND total_bill_inr >= 700.0
ORDER BY total_bill_inr DESC, tenure_months ASC
LIMIT 25;

-- name: q05_metro_category_refunds
SELECT
    metro,
    category,
    COUNT(*) AS tickets,
    ROUND(SUM(refund_inr), 2) AS refund_inr
FROM tickets
GROUP BY metro, category
HAVING SUM(refund_inr) > 0
ORDER BY refund_inr DESC;

-- name: q06_billing_collection_efficiency
SELECT
    s.metro,
    COUNT(b.ledger_id) AS invoices,
    ROUND(SUM(b.billed_inr), 2) AS total_billed_inr,
    ROUND(SUM(b.paid_inr), 2) AS total_paid_inr,
    ROUND(SUM(b.billed_inr - b.paid_inr), 2) AS outstanding_inr
FROM billing_ledger b
JOIN subscribers s ON b.subscriber_id = s.subscriber_id
GROUP BY s.metro
ORDER BY outstanding_inr DESC;

-- name: q07_subscriber_ticket_revenue_rollup
SELECT
    s.subscriber_id,
    s.metro,
    s.plan_id,
    s.total_bill_inr,
    COUNT(t.ticket_id) AS ticket_count,
    COALESCE(ROUND(SUM(t.refund_inr), 2), 0.0) AS total_refund_inr,
    ROUND(s.total_bill_inr - COALESCE(SUM(t.refund_inr), 0.0), 2) AS net_revenue_inr
FROM subscribers s
LEFT JOIN tickets t ON s.subscriber_id = t.subscriber_id
GROUP BY s.subscriber_id, s.metro, s.plan_id, s.total_bill_inr
ORDER BY ticket_count DESC, net_revenue_inr DESC;

-- name: q08_metro_percentile_and_lifecycle
WITH sub_events AS (
    SELECT
        t.subscriber_id,
        COUNT(e.event_id) AS event_count,
        AVG(e.elapsed_hours) AS avg_stage_hours
    FROM tickets t
    JOIN ticket_events e ON t.ticket_id = e.ticket_id
    GROUP BY t.subscriber_id
)
SELECT
    s.metro,
    s.plan_id,
    COUNT(s.subscriber_id) AS subs,
    ROUND(AVG(s.total_bill_inr), 2) AS mean_bill_inr,
    ROUND(AVG(COALESCE(se.event_count, 0)), 2) AS avg_ticket_events,
    ROUND(AVG(COALESCE(se.avg_stage_hours, 0)), 2) AS avg_stage_hours
FROM subscribers s
LEFT JOIN sub_events se ON s.subscriber_id = se.subscriber_id
GROUP BY s.metro, s.plan_id
ORDER BY s.metro, mean_bill_inr DESC;

-- name: q09_tenure_cohort_retention
SELECT
    CASE
        WHEN tenure_months < 12 THEN '0-11m'
        WHEN tenure_months < 36 THEN '12-35m'
        ELSE '36m+'
    END AS tenure_band,
    COUNT(*) AS subscribers,
    ROUND(AVG(total_bill_inr), 2) AS avg_bill_inr,
    ROUND((1.0 - AVG(churn)) * 100.0, 2) AS retention_pct
FROM subscribers
GROUP BY tenure_band
ORDER BY subscribers DESC;