# P55 — Package Note (Fiverr-ready)

**Gig title:** I will deduplicate your customer records and build one golden record per customer — POS, online store and CRM matched, review queue included

**What the client gets:** their customer extracts from every system
(POS, online store, loyalty/CRM, spreadsheets) normalised and
matched into one golden record per real customer, with full lineage
back to every source record. Matching is evidence-scored (phone,
email, name similarity, city, address), not a blind "remove
duplicates": safe pairs merge automatically, uncertain pairs land in
a review queue with reasons and a suggested action instead of being
merged on a guess, and shared family phones / shared inboxes are
explicitly guarded so two different people are never merged on a
contact field alone. Plus a formatted Excel workbook with live
formulas, a PDF report showing the corrected customer count,
repeat-buyer rate and revenue per customer, charts, CSVs, a SQLite
database, and a rerunnable pipeline they can re-run as new records
arrive.

**Honest note (in the repo, stated plainly):** this is a sample
delivery on synthetic data — Shalimar Home Store, a fictional
Pakistani retailer, 1,200 true customers emitted as 3,014 messy
records across three systems with duplicates planted on purpose
(name transliteration variants, phone format variants, email typos,
missing fields, changed numbers, 40 shared-family-phone traps). The
skill and method are real, the business is not. The sample proves
the method works: 3,014 records -> 1,450 golden records, auto-match
precision 100.00% / recall 80.03% / F1 88.91% measured against the
planted ground truth, 371-pair review queue holding 184 true
duplicates, zero trap merges, repeat-buyer rate corrected
59.60% -> 81.04%, revenue per customer PKR 11,816.78 -> 24,562.60,
headline numbers recomputed independently, and a 210-check
verification suite including empty-field, shared-phone and
same-name-stranger variants.

## Tiers (Hashir's band)

| Tier | Price | Delivery | Includes |
|---|---|---|---|
| Basic | $20 | 2 days | Deduplicate up to 5,000 records from up to 2 systems: golden records CSV, match pairs with reasons, review queue, summary of corrected customer count |
| Standard | $65 | 4 days | Everything in Basic, up to 20,000 records / 3 systems + Excel live-formula workbook, PDF report + charts, repeat-buyer and revenue-per-customer impact, survivorship rules documented |
| Premium | $140 | 6 days | Everything in Standard + rerunnable matching pipeline fitted to their systems, SQLite customer mart, threshold calibration on a hand-labelled sample, review-queue workflow, and 1 revision round |

**What's NOT included:** buying or enriching data from external
identity services; CNIC/government ID verification; merging records
the evidence cannot support (those stay in the review queue for the
client to confirm); writing back into the client's live POS/CRM
(deliverable is files + pipeline, import is theirs or quoted
separately); production credentials handling — work runs on extracts
the client shares.

**Delivery time note:** counts from the day the client shares their
customer extracts (CSV/Excel/database export) and confirms which
systems and fields are in scope — not from order placement. If
fields differ wildly between systems, agreeing the field mapping is
step one and is part of the work.

**Proof this service works:** this repo's SAMPLE — 3,014 records
from 3 systems collapsed to 1,450 golden records (truth 1,200),
100.00% auto-match precision with 80.03% recall and the remainder
queued for humans rather than guessed, 0 of 40 shared-family-phone
traps merged, blocking comparing only 14,751 of 4,540,591 possible
pairs, repeat-buyer and revenue-per-customer corrections quantified,
revenue reconciled exactly across CSV/workbook/SQLite, and a 210-check
check verification suite. I review my own packs against messy
variant inputs before delivery; the bugs that review found here are
fixed and regression-checked, not hidden.
