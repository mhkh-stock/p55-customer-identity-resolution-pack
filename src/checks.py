"""Verification suite for P55 (SAMPLE).

Recomputes headline numbers a second way from the raw CSVs and
outputs, unit-tests normalisation/similarity/scoring on variant and
edge inputs (empty fields, shared family phone, shared email, name
transliteration), and verifies the SQLite DB, workbook formulas,
charts, PDF and README numbers.
"""
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from matching import (address_sim, jaro, jaro_winkler, levenshtein,
                      name_sim, norm_email, norm_name, norm_phone, prepare,
                      score_pair)

ROOT = Path(__file__).resolve().parent.parent
OUT, RAW = ROOT / "outputs", ROOT / "data" / "raw"
DB = ROOT / "data" / "processed" / "shalimar_home_store_SAMPLE.db"
RESULTS = []


def ok(name, condition, detail=""):
    RESULTS.append((name, bool(condition), detail))


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def run_checks():
    RESULTS.clear()
    s = json.loads((OUT / "identity_summary_SAMPLE.json").read_text())
    golden = read_csv(OUT / "golden_records_SAMPLE.csv")
    pairs = read_csv(OUT / "match_pairs_SAMPLE.csv")
    review = read_csv(OUT / "review_queue_SAMPLE.csv")
    orders = read_csv(RAW / "orders_SAMPLE.csv")
    truth_rows = read_csv(RAW / "ground_truth_SAMPLE.csv")
    truth = {r["source_record_id"]: r["true_customer_id"] for r in truth_rows}
    source = []
    for slug in ("pos", "online", "loyalty"):
        source += read_csv(RAW / f"{slug}_customers_SAMPLE.csv")
    by_id = {r["source_record_id"]: r for r in source}

    # ---- normalisation unit cases ------------------------------------
    phone_cases = [
        ("0300-1234567", "+923001234567"), ("+92 300 1234567", "+923001234567"),
        ("923001234567", "+923001234567"), ("0300 1234567", "+923001234567"),
        ("+92-300-1234567", "+923001234567"), ("03001234567", "+923001234567"),
        ("00923001234567", "+923001234567"), ("", ""), (None, ""),
        ("12345", ""), ("021-34567890", ""), ("0300-123", ""),
        ("+1 555 123 4567", ""), (" 0321-7654321 ", "+923217654321"),
    ]
    for raw, expected in phone_cases:
        ok(f"norm_phone {raw!r}", norm_phone(raw) == expected)
    email_cases = [("  Ali.Khan@Gmail.COM ", "ali.khan@gmail.com"),
                   ("", ""), (None, ""), ("not-an-email", ""),
                   ("a@b", ""), ("x@y.co", "x@y.co")]
    for raw, expected in email_cases:
        ok(f"norm_email {raw!r}", norm_email(raw) == expected)
    name_cases = [("Mohammad Ahmad", "muhammad ahmed"),
                  ("M. AHMAD", "muhammad ahmed"),
                  ("Fatimah Zahra", "fatima zahra"),
                  ("Dr. Yusuf Hussain", "yusuf hussain"),
                  ("", ""), ("Aisha Bibi", "ayesha bibi"),
                  ("Umar Farooq", "omar farooq")]
    for raw, expected in name_cases:
        ok(f"norm_name {raw!r}", norm_name(raw) == expected)

    # ---- similarity primitives ---------------------------------------
    ok("levenshtein identical", levenshtein("khan", "khan") == 0)
    ok("levenshtein one sub", levenshtein("khan", "kham") == 1)
    ok("levenshtein empty", levenshtein("", "abc") == 3)
    ok("levenshtein kitten/sitting", levenshtein("kitten", "sitting") == 3)
    ok("jaro identical", jaro("fatima", "fatima") == 1.0)
    ok("jaro empty", jaro("", "fatima") == 0.0)
    ok("jaro_winkler prefix bonus",
       jaro_winkler("muhammad", "muhamad") > jaro("muhammad", "muhamad"))
    ok("name_sim transliteration high",
       name_sim(norm_name("Mohammad Ahmad"), norm_name("Muhammad Ahmed")) > 0.95)
    ok("name_sim dropped middle high",
       name_sim("ali raza khan", "ali khan") > 0.8)
    ok("name_sim different people low",
       name_sim("fatima zahra", "usman ghani") < 0.6)
    ok("name_sim empty", name_sim("", "ali khan") == 0.0)
    ok("address_sim identical",
       address_sim("house 5 street 2 gulberg", "house 5 street 2 gulberg") == 1.0)
    ok("address_sim disjoint",
       address_sim("house 5 gulberg", "clifton karachi") == 0.0)

    # ---- scoring tiers + trap guards (variant inputs) -----------------
    def rec(name, phone="", email="", city="Lahore", address=""):
        return prepare(dict(full_name=name, phone=phone, email=email,
                            city=city, address=address))
    same = score_pair(rec("Muhammad Ahmed", "0300-1234567"),
                      rec("Mohammad Ahmad", "+92 300 1234567"))
    ok("same person phone+name variant auto", same["tier"] == "auto")
    trap = score_pair(rec("Fatima Zahra", "0300-1234567"),
                      rec("Usman Ghani", "+92 300 1234567"))
    ok("shared family phone NOT auto", trap["tier"] == "review"
       and trap["trap"] == "shared_phone_name_conflict")
    trap2 = score_pair(rec("Fatima Zahra", "", "family@gmail.com"),
                       rec("Usman Ghani", "", "FAMILY@gmail.com"))
    ok("shared email NOT auto", trap2["tier"] == "review"
       and trap2["trap"] == "shared_email_name_conflict")
    email_only = score_pair(rec("Ayesha Khan", "", "ayesha@gmail.com"),
                            rec("Aisha Khan", "0321-9999999", "AYESHA@gmail.com"))
    ok("email+name variant auto (changed phone)", email_only["tier"] == "auto")
    weak = score_pair(rec("Ali Khan", "", "", "Lahore", "House 5, Street 2, Gulberg"),
                      rec("Ali Khan", "", "", "Lahore", "H# 5, St 2, Gulberg"))
    ok("name+city+address only -> review, not auto", weak["tier"] == "review")
    stranger = score_pair(rec("Ali Khan", "0300-1111111", "ali1@gmail.com"),
                          rec("Ali Khan", "0321-2222222", "ali2@gmail.com",
                              city="Karachi"))
    ok("same name different contact/city not auto", stranger["tier"] != "auto")
    empty = score_pair(rec("", city=""), rec("", city=""))
    ok("empty records no_match", empty["tier"] == "no_match" and empty["score"] == 0)
    ok("score capped at 100",
       score_pair(rec("Ali Khan", "0300-1234567", "a@gmail.com",
                      address="House 5, Street 2, Gulberg"),
                  rec("Ali Khan", "0300-1234567", "a@gmail.com",
                      address="House 5, Street 2, Gulberg"))["score"] == 100)

    # ---- headline numbers recomputed independently --------------------
    ok("source records count", len(source) == s["source_records"])
    ok("true customers count", len(set(truth.values())) == s["true_customers"])
    ok("truth covers every source record",
       set(truth) == set(by_id) and len(truth) == len(source))
    for system in ("POS", "ONLINE", "LOYALTY"):
        ok(f"per-system count {system}",
           sum(1 for r in source if r["source_system"] == system)
           == s["per_system"][system])
    ok("golden count", len(golden) == s["golden_records"])
    ok("golden ids unique", len({g["golden_id"] for g in golden}) == len(golden))
    lineage = [rid for g in golden for rid in g["source_record_ids"].split(";")]
    ok("lineage covers each record exactly once",
       sorted(lineage) == sorted(by_id))
    ok("record_count sums to source records",
       sum(int(g["record_count"]) for g in golden) == len(source))
    for g in golden[::97]:  # deterministic spot sample
        ok(f"{g['golden_id']} lineage size = record_count",
           len(g["source_record_ids"].split(";")) == int(g["record_count"]))
    dist = Counter(int(g["record_count"]) for g in golden)
    ok("cluster size distribution",
       {str(k): v for k, v in sorted(dist.items())}
       == s["cluster_size_distribution"])
    for size, count in sorted(dist.items()):
        ok(f"clusters of size {size}", count == s["cluster_size_distribution"][str(size)])
    ok("singleton golden", dist[1] == s["singleton_golden"])
    ok("multi-system golden",
       sum(1 for g in golden if ";" in g["source_systems"])
       == s["multi_system_golden"])
    ok("no cluster larger than 6", max(dist) <= 6)

    auto = [(p["record_a"], p["record_b"]) for p in pairs if p["tier"] == "auto"]
    ok("auto pairs in CSV", len(auto) == s["auto_pairs"])
    ok("review queue CSV size", len(review) == s["review_queue"])
    ok("pairs CSV = auto + review shown",
       len(pairs) == s["auto_pairs"] + s["review_pairs_all"])
    ok("candidate pairs add up",
       s["auto_pairs"] + s["review_pairs_all"] + s["no_match_pairs"]
       == s["candidate_pairs"])
    ok("blocking cuts comparisons >99%",
       s["candidate_pairs"] < 0.01 * s["all_possible_pairs"])
    ok("all auto scores >= threshold",
       all(float(p["score"]) >= s["auto_threshold"] for p in pairs
           if p["tier"] == "auto"))
    ok("no trap pair auto-merged in CSV",
       all(not p["trap"] for p in pairs if p["tier"] == "auto"))
    ok("review scores in band or trap",
       all(float(p["score"]) >= s["review_threshold"] or p["trap"]
           for p in review))

    true_groups = defaultdict(list)
    for rid, tid in truth.items():
        true_groups[tid].append(rid)
    true_pairs = {(a, b) for ids in true_groups.values()
                  for i, a in enumerate(sorted(ids)) for b in sorted(ids)[i + 1:]}
    ok("true duplicate pairs", len(true_pairs) == s["true_duplicate_pairs"])
    tp = sum(1 for a, b in auto if truth[a] == truth[b])
    fp = len(auto) - tp
    fn = len(true_pairs) - tp
    ok("TP recomputed", tp == s["auto_tp"])
    ok("FP recomputed", fp == s["auto_fp"])
    ok("FN recomputed", fn == s["auto_fn"])
    ok("precision recomputed",
       abs(round(100 * tp / (tp + fp), 2) - s["precision_pct"]) < 0.01)
    ok("recall recomputed",
       abs(round(100 * tp / (tp + fn), 2) - s["recall_pct"]) < 0.01)
    prec, rec_ = tp / (tp + fp), tp / (tp + fn)
    ok("F1 recomputed",
       abs(round(200 * prec * rec_ / (prec + rec_), 2) - s["f1_pct"]) < 0.01)
    ok("zero shared-phone trap false merges", s["trap_false_auto_merges"] == 0)
    review_true = sum(1 for p in review if truth[p["record_a"]] == truth[p["record_b"]])
    ok("review queue true duplicates", review_true == s["review_queue_true_duplicates"])
    ok("review queue holds real recall", review_true > 100)
    cluster_of = {rid: g["golden_id"] for g in golden
                  for rid in g["source_record_ids"].split(";")}
    ok("review pairs are cross-cluster",
       all(cluster_of[p["record_a"]] != cluster_of[p["record_b"]] for p in review))
    ok("auto pairs are same-cluster",
       all(cluster_of[a] == cluster_of[b] for a, b in auto))

    # ---- revenue / repeat-buyer impact --------------------------------
    completed = [o for o in orders if o["status"] == "completed"]
    ok("orders count", len(orders) == s["orders"])
    ok("completed orders", len(completed) == s["completed_orders"])
    total_rev = round(sum(float(o["amount_pkr"]) for o in completed), 2)
    ok("total revenue recomputed", abs(total_rev - s["total_revenue_pkr"]) < 0.01)
    golden_rev = round(sum(float(g["revenue_pkr"]) for g in golden), 2)
    ok("golden revenue reconciles", abs(golden_rev - total_rev) < 0.01)
    ok("golden completed orders reconcile",
       sum(int(g["completed_orders"]) for g in golden) == len(completed))
    rec_orders = Counter(o["source_record_id"] for o in completed)
    before_repeat = sum(1 for c in rec_orders.values() if c >= 2)
    ok("repeat buyers before", before_repeat == s["repeat_buyers_before"])
    ok("repeat rate before",
       abs(round(100 * before_repeat / len(rec_orders), 2)
           - s["repeat_buyer_rate_before_pct"]) < 0.01)
    after_repeat = sum(1 for g in golden if int(g["completed_orders"]) >= 2)
    after_with = sum(1 for g in golden if int(g["completed_orders"]) > 0)
    ok("repeat buyers after", after_repeat == s["repeat_buyers_after"])
    ok("repeat rate after",
       abs(round(100 * after_repeat / after_with, 2)
           - s["repeat_buyer_rate_after_pct"]) < 0.01)
    ok("repeat rate rises after dedup",
       s["repeat_buyer_rate_after_pct"] > s["repeat_buyer_rate_before_pct"])
    ok("revenue/customer before",
       abs(round(total_rev / len(source), 2)
           - s["revenue_per_customer_before_pkr"]) < 0.01)
    ok("revenue/customer after",
       abs(round(total_rev / len(golden), 2)
           - s["revenue_per_customer_after_pkr"]) < 0.01)
    ok("customer inflation before",
       abs(round(100 * (len(source) / s["true_customers"] - 1), 2)
           - s["customer_count_inflation_pct"]) < 0.01)
    ok("golden vs truth",
       abs(round(100 * (len(golden) / s["true_customers"] - 1), 2)
           - s["customer_count_vs_truth_pct"]) < 0.01)
    ok("duplicate rate before",
       abs(round(100 * (1 - s["true_customers"] / len(source)), 2)
           - s["duplicate_rate_before_pct"]) < 0.01)
    # per-golden revenue spot recompute (deterministic sample)
    rev_by_record = defaultdict(float)
    for o in completed:
        rev_by_record[o["source_record_id"]] += float(o["amount_pkr"])
    for g in golden[::61]:
        expect = round(sum(rev_by_record[rid]
                           for rid in g["source_record_ids"].split(";")), 2)
        ok(f"{g['golden_id']} revenue recomputed",
           abs(expect - float(g["revenue_pkr"])) < 0.01)
    for city in sorted({g["city"] for g in golden}):
        ok(f"golden city present: {city}",
           sum(1 for g in golden if g["city"] == city) > 0)
    ok("golden phones normalised or blank",
       all(g["phone"] == "" or g["phone"].startswith("+92") for g in golden))
    ok("golden emails normalised or blank",
       all(g["email"] == "" or g["email"] == g["email"].lower().strip()
           for g in golden))

    # ---- SQLite ---------------------------------------------------------
    con = sqlite3.connect(DB)
    tables = {r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("source_records", "orders", "match_pairs", "clusters",
              "golden_records", "review_queue"):
        ok(f"DB table {t}", t in tables)
    ok("DB source_records", con.execute(
        "SELECT COUNT(*) FROM source_records").fetchone()[0] == len(source))
    ok("DB golden_records", con.execute(
        "SELECT COUNT(*) FROM golden_records").fetchone()[0] == len(golden))
    ok("DB clusters cover records", con.execute(
        "SELECT COUNT(*) FROM clusters").fetchone()[0] == len(source))
    ok("DB review_queue", con.execute(
        "SELECT COUNT(*) FROM review_queue").fetchone()[0] == len(review))
    ok("DB match_pairs = candidates", con.execute(
        "SELECT COUNT(*) FROM match_pairs").fetchone()[0] == s["candidate_pairs"])
    db_rev = con.execute(
        "SELECT ROUND(SUM(revenue_pkr),2) FROM golden_records").fetchone()[0]
    ok("DB golden revenue reconciles", abs(db_rev - total_rev) < 0.01)
    ok("DB auto tier count", con.execute(
        "SELECT COUNT(*) FROM match_pairs WHERE tier='auto'").fetchone()[0]
        == s["auto_pairs"])
    ok("SQL files executed", s["sql_queries_executed"] == 10)
    con.close()

    # ---- workbook -------------------------------------------------------
    from openpyxl import load_workbook
    wb = load_workbook(OUT / "identity_resolution_workbook_SAMPLE.xlsx")
    ok("workbook sheets", wb.sheetnames == ["Summary", "Golden", "Match Pairs",
                                            "Review Queue", "Source Records",
                                            "Method & Rules"])
    ok("workbook Golden rows", wb["Golden"].max_row == len(golden) + 1)
    ok("workbook Match Pairs rows", wb["Match Pairs"].max_row == len(pairs) + 1)
    ok("workbook Review rows", wb["Review Queue"].max_row == len(review) + 1)
    ok("workbook Source rows", wb["Source Records"].max_row == len(source) + 1)
    formulas = [c.value for row in wb["Summary"].iter_rows()
                for c in row if isinstance(c.value, str)
                and c.value.startswith("=")]
    ok("workbook has >=12 live formulas", len(formulas) >= 12)
    ok("workbook precision formula present",
       any("/(B" in f and "+" in f for f in formulas))
    ok("workbook COUNTIF auto formula present",
       any('COUNTIF' in f and '"auto"' in f for f in formulas))
    ok("workbook revenue SUM formula present",
       any("SUM(Golden!M" in f for f in formulas))

    # ---- files, charts, PDF, README --------------------------------------
    for name in ("golden_records_SAMPLE.csv", "match_pairs_SAMPLE.csv",
                 "review_queue_SAMPLE.csv", "identity_summary_SAMPLE.json",
                 "identity_resolution_workbook_SAMPLE.xlsx",
                 "identity_resolution_report_SAMPLE.pdf",
                 "customer_count_before_after.png", "match_tiers.png",
                 "match_quality.png", "cluster_sizes.png"):
        p = OUT / name
        ok(f"output exists {name}", p.exists() and p.stat().st_size > 1000)
    pdf = (OUT / "identity_resolution_report_SAMPLE.pdf").read_bytes()
    ok("PDF header", pdf.startswith(b"%PDF"))
    ok("PDF multi-page", pdf.count(b"/Type /Page") >= 3)
    for name in ("README.md", "DOCUMENTATION.md", "PACKAGE-NOTE.md", "LICENSE",
                 "requirements.txt", ".gitignore", "data/README.md",
                 "docs/data_dictionary.md", "docs/method.md",
                 "sql/00_schema.sql", "sql/01_matching_analysis.sql",
                 "sql/02_customer_mart.sql"):
        ok(f"repo file {name}", (ROOT / name).exists())
    licence = (ROOT / "LICENSE").read_text()
    ok("LICENSE is proprietary", "All Rights Reserved" in licence
       and "Muhammad Hashir" in licence)
    readme = (ROOT / "README.md").read_text()
    for needle in (f"{s['source_records']:,}", f"{s['golden_records']:,}",
                   f"{s['precision_pct']:.2f}%", f"{s['recall_pct']:.2f}%",
                   f"{s['review_queue']:,}", "SAMPLE", "Shalimar Home Store"):
        ok(f"README contains {needle}", needle in readme)
    pkg = (ROOT / "PACKAGE-NOTE.md").read_text()
    for needle in ("$20", "$65", "$140"):
        ok(f"PACKAGE-NOTE contains {needle}", needle in pkg)
    ok("recorded check count matches suite size",
       "verification_checks" not in s
       or s["verification_checks"] == len(RESULTS) + 1)
    passed = sum(1 for _, c, _ in RESULTS if c)
    failures = [f"{n} {d}".strip() for n, c, d in RESULTS if not c]
    return passed, len(RESULTS), failures


if __name__ == "__main__":
    passed, total, failures = run_checks()
    print(f"checks: {passed}/{total}")
    for f in failures:
        print("FAIL:", f)
    raise SystemExit(1 if failures else 0)
