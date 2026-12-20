# P55 — Documentation

Customer Identity Resolution & Golden Record Pack for **Shalimar
Home Store SAMPLE** (fictional). SAMPLE/synthetic data only, seed 55;
never claimed as real client work. Ground truth exists only because
the data was invented and is used solely to score match quality
after matching — the pipeline never reads it.

## File map

| Path | Purpose |
|---|---|
| `README.md` | Findings, method summary, outputs, rerun |
| `PACKAGE-NOTE.md` | Fiverr-ready gig tiers ($20/$65/$140) |
| `docs/method.md` | Full matching method, thresholds, survivorship, honesty notes |
| `docs/data_dictionary.md` | Every table/field defined |
| `data/README.md` | Raw extracts and the ground-truth warning |
| `data/raw/*_SAMPLE.csv` | POS / online / loyalty extracts, orders, ground truth (scoring only) |
| `data/processed/shalimar_home_store_SAMPLE.db` | SQLite database (rebuildable) |
| `sql/00_schema.sql` | Schema: source_records, orders, match_pairs, clusters, golden_records, review_queue |
| `sql/01_matching_analysis.sql` | Tier counts, completeness, cluster sizes, queue reasons (executed by pipeline) |
| `sql/02_customer_mart.sql` | Revenue/repeat-buyer mart at golden vs source grain (executed) |
| `src/generate_data.py` | Deterministic SAMPLE generator (1,200 true customers -> 3,014 records) |
| `src/matching.py` | Normalisation, blocking, Levenshtein/Jaro-Winkler/token similarity, scoring, trap guards, union-find |
| `src/build_outputs.py` | Pipeline: match -> cluster -> survivorship -> SQLite -> CSV/JSON/charts |
| `src/build_workbook.py` | Formatted Excel workbook with live formulas |
| `src/build_report.py` | Multi-page PDF report (reportlab) |
| `src/checks.py` | Verification suite (210 checks, independent recomputation + variant inputs) |
| `src/run_all.py` | One command: regenerate everything, then verify twice |
| `outputs/` | Golden records, match pairs, review queue, summary JSON, workbook, PDF, 4 charts |

## Rerun

```bash
pip install -r requirements.txt
python src/run_all.py
```

Deterministic: same seed, same outputs. Deleting `outputs/` and
`data/processed/*.db` first is safe — everything rebuilds.

## Key numbers (SAMPLE)

3,014 source records (POS 1,014 / ONLINE 997 / LOYALTY 1,003) for
1,200 true customers; 1,450 golden records after auto-matching;
2,140 auto pairs at 100.00% precision / 80.03% recall / 88.91% F1;
371-pair review queue (184 true duplicates); 0 shared-phone trap
merges; repeat-buyer rate 59.60% -> 81.04%; revenue per customer
PKR 11,816.78 -> PKR 24,562.60 on PKR 35,615,764.75 completed
revenue (5,005 completed of 5,443 orders).

## Adapting to a real client

Replace the three extracts with the client's (anonymised) exports,
re-calibrate thresholds on a hand-labelled sample of a few hundred
pairs, agree survivorship rules with the business, and ship the
review queue as a human confirmation sheet. The ground-truth file
and precision/recall scoring are replaced by a sampled manual audit.
