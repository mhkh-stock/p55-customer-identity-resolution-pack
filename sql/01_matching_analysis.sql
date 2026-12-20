-- P55 matching analysis (SAMPLE): each query is executed by the
-- pipeline and its result lands in outputs/identity_summary_SAMPLE.json.

-- Q1: candidate pairs by tier
SELECT tier, COUNT(*) AS pairs, ROUND(AVG(score), 2) AS avg_score
FROM match_pairs GROUP BY tier ORDER BY tier;

-- Q2: records per source system, with contact-field completeness
SELECT source_system, COUNT(*) AS records,
       SUM(CASE WHEN phone_norm <> '' THEN 1 ELSE 0 END) AS with_phone,
       SUM(CASE WHEN email_norm <> '' THEN 1 ELSE 0 END) AS with_email
FROM source_records GROUP BY source_system ORDER BY source_system;

-- Q3: cluster-size distribution (how many records per golden record)
SELECT record_count, COUNT(*) AS golden_records
FROM golden_records GROUP BY record_count ORDER BY record_count;

-- Q4: review queue by trap/reason flag
SELECT CASE WHEN trap <> '' THEN trap ELSE 'score_band' END AS queue_reason,
       COUNT(*) AS pairs
FROM match_pairs WHERE tier = 'review'
GROUP BY queue_reason ORDER BY pairs DESC;

-- Q5: golden records spanning more than one source system
SELECT COUNT(*) AS multi_system_golden
FROM golden_records WHERE source_systems LIKE '%;%';
