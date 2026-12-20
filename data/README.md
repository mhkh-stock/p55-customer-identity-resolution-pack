# Data (SAMPLE)

All data is synthetic (seed 55) for the fictional **Shalimar Home
Store SAMPLE**. No real customer data.

| File | Rows | What |
|---|---|---|
| `raw/pos_customers_SAMPLE.csv` | 1,014 | POS extract: name, phone, email (often missing), city, address, dates |
| `raw/online_customers_SAMPLE.csv` | 997 | Online store extract (email almost always present) |
| `raw/loyalty_customers_SAMPLE.csv` | 1,003 | Loyalty/CRM extract |
| `raw/orders_SAMPLE.csv` | 5,443 | Orders hanging off SOURCE records (completed/cancelled/refunded) |
| `raw/ground_truth_SAMPLE.csv` | 3,014 | **Scoring only.** Maps each source record to its invented true customer. The matching pipeline never reads this file; it is opened once, after tiers are fixed, to compute precision/recall. In a real client job this file would not exist. |
| `processed/shalimar_home_store_SAMPLE.db` | — | SQLite built by the pipeline (rebuildable; delete and re-run `python src/run_all.py`) |

Corruptions planted on purpose: name spelling/transliteration
variants, phone format variants (+92/0, dashes, spaces), email
typos/case, missing phone/email/address, address abbreviation,
changed phone numbers, duplicate records inside the same system,
and 40 pairs of different people sharing one family phone.
