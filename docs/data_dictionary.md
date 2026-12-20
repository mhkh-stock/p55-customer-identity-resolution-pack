# Data Dictionary — P55 (SAMPLE)

## Source extracts (`data/raw/*_customers_SAMPLE.csv`)

| Field | Meaning |
|---|---|
| `source_record_id` | Unique record ID, e.g. `POS-0001` (prefix = system) |
| `source_system` | `POS` / `ONLINE` / `LOYALTY` |
| `source_customer_id` | The source system's own customer ID |
| `full_name` | As captured — may carry spelling/transliteration variants, case noise |
| `phone` | As captured — `0300-…`, `+92 300 …`, `92…`, or blank |
| `email` | As captured — typos/case possible, often blank in POS |
| `city` | City as captured (occasionally wrong after a move) |
| `address` | Free text; abbreviations/dropped house numbers possible, may be blank |
| `created_at` / `updated_at` | Record dates (survivorship uses `updated_at`) |

## Orders (`data/raw/orders_SAMPLE.csv`)

| Field | Meaning |
|---|---|
| `order_id` | Unique order ID |
| `source_record_id` | The duplicate-prone record the order hangs off |
| `source_system`, `order_date` | Channel and date (Jul 2025–Jun 2026) |
| `status` | `completed` / `cancelled` / `refunded` — revenue counts completed only |
| `amount_pkr` | Order amount in PKR |

## Ground truth (`data/raw/ground_truth_SAMPLE.csv`) — scoring only

| Field | Meaning |
|---|---|
| `source_record_id` | Source record |
| `true_customer_id` | Invented true customer (`T0001`…) — matching never reads this |
| `shared_phone_trap` | `yes` if this customer shares a family phone with a different person |

## SQLite (`data/processed/shalimar_home_store_SAMPLE.db`)

`source_records` (raw + `phone_norm`, `email_norm`, `name_norm`,
`city_norm`, `address_norm`), `orders`, `match_pairs` (score, tier,
evidence flags, reasons, trap), `clusters` (record → golden ID),
`golden_records`, `review_queue`. Schema: `sql/00_schema.sql`.

## Outputs

### `golden_records_SAMPLE.csv` (1,450 rows)
`golden_id`, survived `full_name`/`phone` (+92 format)/`email`/
`city`/`address`, `record_count`, `source_systems` (`;`-joined),
`source_record_ids` (lineage), `first_seen`, `last_seen`,
`completed_orders`, `revenue_pkr`.

### `match_pairs_SAMPLE.csv` (auto + review pairs)
`record_a`, `record_b`, `score` (0–100), `tier` (`auto`/`review`),
`phone_exact`, `email_exact`, `name_sim`, `city_same`,
`address_sim`, `reasons` (`;`-joined evidence), `trap` (guard that
fired, if any).

### `review_queue_SAMPLE.csv` (371 rows)
Cross-cluster review pairs with `score`, `reasons` and
`suggested_action` for the human reviewer.

### `identity_summary_SAMPLE.json`
Every headline number: counts per system, candidate/auto/review/
no-match pairs, TP/FP/FN, precision/recall/F1 (pair and cluster
level), duplicate rates, customer-count inflation, repeat-buyer
rates, revenue per customer, thresholds, verification check count.
