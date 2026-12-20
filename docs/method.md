# Method — P55 Customer Identity Resolution (SAMPLE)

## Honesty first

Shalimar Home Store is fictional; all data is synthetic (seed 55).
1,200 true customers were invented, then emitted as 3,014 source
records with duplicates/corruptions planted. The ground-truth
mapping (`data/raw/ground_truth_SAMPLE.csv`) exists only because
the data was invented. **Matching logic never reads it** — tiers are
fixed first, then truth is opened once to score precision/recall.
On real client data there is no truth file; quality is estimated
from a hand-labelled sample and the review queue. Fuzzy matching is
implemented from scratch in stdlib (Levenshtein, Jaro-Winkler,
token similarity); no external identity service was used.

## Pipeline

1. **Generate/load** — POS (1,014), ONLINE (997), LOYALTY (1,003)
   extracts; 5,443 orders attached to source records.
2. **Normalise** (`src/matching.py`)
   - Phone: strip punctuation; `03xx`, `92xx`, `+92xx`, `0092xx`
     all become `+92XXXXXXXXXX`; anything not a 10-digit mobile
     starting with 3 becomes blank (landlines are not identity).
   - Email: trim + lowercase; invalid shape becomes blank.
   - Name: lowercase tokens, transliteration canonicalisation
     (Mohammad/Muhamad/Mohd→Muhammad, Ahmad→Ahmed, Fatimah→Fatima,
     Husain→Hussain, Yousuf→Yusuf, Umar→Omar, Aisha→Ayesha, …),
     honorifics (Dr, Haji, Syed, …) dropped.
   - City/address: lowercase, punctuation stripped, St/Street and
     H/House unified.
3. **Block** — candidate pairs must share at least one key: exact
   phone, phone last-7, exact email, email local part, surname+city,
   or first+surname. Blocks over 60 members are skipped (runaway
   guard). Result: 14,751 candidate pairs of 4,540,591 possible
   (0.32%).
4. **Score** each candidate pair 0–100:
   phone exact 45 + email exact 40 + name similarity ×35 +
   same city 5 + address token similarity ×10, capped at 100.
   Name similarity = max(token best-alignment Jaro-Winkler,
   whole-name Jaro-Winkler), so dropped middle names still score
   high.
5. **Tier** — auto-match ≥ 70; review 46–69; no-match < 46.
   **Trap guards override the score:** exact phone with name
   similarity < 0.85 (shared family phone), or exact email with
   name similarity < 0.85 (shared inbox), is forced to review —
   never auto-merged on a contact field alone.
6. **Cluster** — connected components (union-find) over auto-match
   edges only. Review pairs never merge anything by themselves.
7. **Survivorship** — one golden record per cluster:
   - Name: most complete form (most tokens, then token consensus across systems, then
     most frequent); title-case display preferred.
   - Phone/email: most recently updated non-empty value;
     tie-break source priority ONLINE > LOYALTY > POS.
   - City: most frequent. Address: longest, then most recent.
   - Lineage: source systems, source record IDs, first/last seen,
     completed orders and revenue are carried on every golden row.
8. **Review queue** — review-tier pairs whose records are not
   already in one cluster (371), each with score, reasons and a
   suggested action. A human confirms; confirmed pairs merge in the
   next run.

## Scoring the matcher (synthetic truth only)

True duplicate pairs: 2,674. Auto pairs: 2,140 (TP 2,140, FP 0,
FN 534) → precision 100.00%, recall 80.03%, F1 88.91%. Cluster-level
(transitivity included): precision 100.00%, recall 83.88%. The
review queue holds 184 true duplicate pairs. Zero of the 40 planted
shared-phone traps auto-merged; 190 name-conflict pairs were flagged
to review. These numbers describe this corruption profile, not a
guarantee on real data.

## Business impact definitions

- Customer-count inflation = source records / true customers − 1
  (151.17% before; golden/truth − 1 = 20.83% after auto-match).
- Duplicate rate = 1 − true customers / source records (60.19%);
  removed by auto-match = 1 − golden / source records (51.89 pts).
- Repeat-buyer rate = share of customers with ≥2 **completed**
  orders, at source-record grain before (59.60%) and golden grain
  after (81.04%).
- Revenue per customer = completed revenue (PKR 35,615,764.75) /
  customer count at each grain (PKR 11,816.78 → PKR 24,562.60).
  Cancelled/refunded orders never count as revenue.

## Limitations

Thresholds are tuned to this synthetic corruption profile and must
be re-calibrated per client on a hand-labelled sample. Changed-phone
customers with no email mostly land in review. No CNIC, geocoding or
external identity data is used. Synthetic names/cities are Pakistani
retail-flavoured but invented; no real person is represented.
