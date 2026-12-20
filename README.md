# P55 — Customer Identity Resolution & Golden Record Pack: one true customer record

**Client (SAMPLE):** Shalimar Home Store SAMPLE — fictional Pakistani
home-goods retailer · **Data:** 3,014 customer records across POS,
online store and loyalty/CRM + 5,443 orders (SQLite + raw CSVs) ·
**Status: SAMPLE delivery on DEMO data**
**Tools:** Python (stdlib fuzzy matching, written from scratch) ·
SQLite · Excel live formulas · reportlab · matplotlib
**Deliverable:** normalisation + blocking + scored matching pipeline,
golden records with lineage, review queue, `outputs/identity_resolution_workbook_SAMPLE.xlsx`,
`outputs/identity_resolution_report_SAMPLE.pdf`, 4 charts, CSVs,
summary JSON, rerunnable pipeline

> ⚠️ **What this is and is not.** Shalimar Home Store is fictional and
> the data is synthetic (seed 55): 1,200 true customers were invented
> first, then emitted as 3,014 messy source records with duplicates
> and corruptions planted on purpose — name spelling/transliteration
> variants (Mohammad/Muhammad, Ahmad/Ahmed), phone format variants
> (+92 / 0 prefix, dashes, spaces), email typos and case, missing
> fields, address variants, changed phone numbers, and 40 pairs of
> *different* people sharing one family phone. A ground-truth mapping
> exists only because the data was invented; the matching pipeline
> never reads it — it is used afterwards, once, to score precision
> and recall honestly. Fuzzy matching (Levenshtein, Jaro-Winkler,
> token similarity) is implemented from scratch in the standard
> library; no external identity service was used. This is never
> claimed as real client work.

I built this pack the way I would deliver it to a paying client:
every headline number is recomputed a second way in the verification
suite (`src/checks.py`, 210 checks), which also attacks the matcher
with variant inputs — empty fields, a shared family phone, a shared
email inbox, same-name strangers — because that is what real
customer data looks like.

## Business question it answers

> "POS says one number of customers, the online store says another,
> loyalty says a third. How many customers do we actually have, and
> which records are the same person?"

Answer: normalise every contact field, compare only plausible pairs
(blocking), score each pair on phone/email/name/city/address
evidence, auto-merge only the safe ones, queue the uncertain ones
for a human, and build one golden record per person with full
lineage. In this SAMPLE: **3,014 source records collapse to 1,450
golden records** (truth: 1,200 true customers), with **371 pairs
held in a review queue** instead of being merged on a guess.

## Findings (computed from the SAMPLE data)

- **The customer count was inflated 151.17%.** 3,014 records for
  1,200 true customers means 60.19% of all records are extra copies
  of someone already in the system. Auto-matching removes 51.89
  points of that; the rest is honestly queued for review, leaving
  the golden count 20.83% above truth until a human clears the queue.
- **Auto-matching is conservative on purpose.** 2,140 pairs
  auto-matched at **100.00% precision** and **80.03% recall**
  (F1 88.91%) against the synthetic ground truth (2,674 true
  duplicate pairs; TP 2,140, FP 0, FN 534). At cluster level,
  precision 100.00%, recall 83.88%. A wrong merge corrupts two
  customers' history; a queued pair costs one manual check.
- **The review queue is where the remaining recall lives.** 371
  unresolved pairs, of which 184 are true duplicates (known only
  from synthetic truth). Changed-phone customers with no email are
  the hardest case and mostly land here — honest, not a bug.
- **Shared family phones do not auto-merge.** An exact phone (or
  email) with name similarity below 0.85 is forced to review, never
  merged on the contact field alone. 190 such conflict pairs were
  flagged; **zero** of the 40 planted shared-phone traps were
  auto-merged.
- **Blocking makes it fast and auditable.** Only 14,751 candidate
  pairs were compared out of 4,540,591 possible pairs (0.32%) —
  pairs must share a phone, email, surname+city or similar key
  before fuzzy scoring ever runs.
- **Repeat-buyer rate was understated by ~21 points.** One loyal
  customer's orders scattered across duplicate records reads as
  several one-time buyers: 59.60% repeat rate at source-record
  grain vs 81.04% at golden grain (1,077 of 1,329 golden records
  with completed orders).
- **Revenue per customer was half the truth.** PKR 11,816.78 per
  source record vs PKR 24,562.60 per golden record. Revenue itself
  never changed — PKR 35,615,764.75 completed orders, reconciled
  exactly across CSV, workbook formulas and SQLite — the
  denominator was wrong.
- **Most golden records span systems.** 954 of 1,450 golden records
  combine records from more than one source system; 491 are
  singletons (genuinely one-system customers plus duplicates whose
  evidence was too weak to auto-merge).

## How it works

1. **Normalise** — phone to `+92XXXXXXXXXX` (03xx/92xx/+92xx
   unified), email trim+lowercase, name tokens canonicalised
   (Mohammad/Mohd→Muhammad, Ahmad→Ahmed, Fatimah→Fatima),
   honorifics dropped.
2. **Block** — compare only pairs sharing phone, phone last-7,
   email, email local part, surname+city, or first+surname.
3. **Score** — phone exact 45 + email exact 40 + name similarity
   ×35 + same city 5 + address similarity ×10 (cap 100).
4. **Tier** — auto-match ≥ 70, review 46–69 or trap guard,
   below = no-match. Trap guard: exact phone/email with name
   similarity < 0.85 → review.
5. **Cluster** — connected components over auto-match edges only.
6. **Survive** — name: most complete form; phone/email: most
   recently updated non-empty (tie-break ONLINE > LOYALTY > POS);
   city: most frequent; address: longest, then most recent. Every
   golden record carries source lineage, first/last seen, completed
   orders and revenue.

## Outputs

| File | What |
|---|---|
| `outputs/golden_records_SAMPLE.csv` | 1,450 golden records with lineage |
| `outputs/match_pairs_SAMPLE.csv` | scored auto + review pairs with reasons |
| `outputs/review_queue_SAMPLE.csv` | 371 pairs for human confirmation |
| `outputs/identity_summary_SAMPLE.json` | every headline number |
| `outputs/identity_resolution_workbook_SAMPLE.xlsx` | Summary (live formulas) + Golden + Match Pairs + Review Queue + Source Records + Method & Rules |
| `outputs/identity_resolution_report_SAMPLE.pdf` | multi-page client report |
| `outputs/*.png` | 4 charts: count before/after, match tiers, match quality, cluster sizes |
| `data/processed/shalimar_home_store_SAMPLE.db` | SQLite: source_records, orders, match_pairs, clusters, golden_records, review_queue (rebuildable, not shipped to Git) |

## Rerun

```bash
pip install -r requirements.txt
python src/run_all.py   # regenerate -> match -> outputs -> checks
```

One command rebuilds everything from scratch (deterministic, seed
55) and runs the full verification suite. See `DOCUMENTATION.md`
for the file map, `docs/method.md` for matching rules and honesty
notes, and `docs/data_dictionary.md` for every field.

## Limitations

Synthetic data is cleaner than real extracts (no free-text junk,
staff test accounts or CNIC identifiers modelled); precision/recall
are measurable here only because truth was planted — on client data
the same pipeline ships with a sampled manual audit. Thresholds
(auto 70, review 46, trap guard 0.85) are tuned to this corruption
profile and must be re-calibrated per client. No external identity
service, CNIC verification or geocoding was used.
