"""P55 pipeline: normalise -> block -> score -> cluster -> golden.

Loads the SAMPLE extracts, runs matching (ground truth is read ONLY
at the scoring step, after tiers are fixed), applies documented
survivorship rules, loads SQLite via sql/00_schema.sql, runs the
analysis SQL, and writes outputs/ CSVs, summary JSON and charts.
"""
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from matching import (AUTO_THRESHOLD, REVIEW_THRESHOLD, UnionFind,
                      candidate_pairs, prepare, score_pair)

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT, SQL = ROOT / "data" / "raw", ROOT / "outputs", ROOT / "sql"
DB = ROOT / "data" / "processed" / "shalimar_home_store_SAMPLE.db"
SOURCE_PRIORITY = {"ONLINE": 3, "LOYALTY": 2, "POS": 1}  # survivorship tiebreak


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_records():
    records = []
    for slug in ("pos", "online", "loyalty"):
        records += read_csv(RAW / f"{slug}_customers_SAMPLE.csv")
    records.sort(key=lambda r: r["source_record_id"])
    return [prepare(r) for r in records]


def survive(members):
    """Survivorship: name = most complete (then most frequent);
    phone/email = most recently updated non-empty (source priority
    breaks ties); city = most frequent; address = longest recent."""
    def recent(field, norm_field):
        cands = [m for m in members if m[norm_field]]
        if not cands:
            return ""
        best = max(cands, key=lambda m: (m["updated_at"],
                                         SOURCE_PRIORITY[m["source_system"]]))
        return best[norm_field] if field in ("phone", "email") else best[field]

    names = Counter(m["name_norm"] for m in members if m["name_norm"])
    # Most complete first, then token consensus across the cluster
    # (a one-off typo variant must not beat the spelling the other
    # systems agree on token by token).
    token_freq = Counter(t for m in members for t in m["name_norm"].split())
    best_name_norm = max(
        names, key=lambda n: (len(n.split()), names[n],
                              sum(token_freq[t] for t in n.split())))
    display = Counter(m["full_name"] for m in members
                      if m["name_norm"] == best_name_norm)
    full_name = max(display, key=lambda s: (display[s], s.istitle()))
    cities = Counter(m["city"] for m in members if m["city"])
    addresses = [m for m in members if m["address"]]
    address = ""
    if addresses:
        address = max(addresses,
                      key=lambda m: (len(m["address"]), m["updated_at"]))["address"]
    return dict(full_name=full_name, phone=recent("phone", "phone_norm"),
                email=recent("email", "email_norm"),
                city=cities.most_common(1)[0][0] if cities else "",
                address=address)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    DB.parent.mkdir(parents=True, exist_ok=True)
    records = load_records()
    orders = read_csv(RAW / "orders_SAMPLE.csv")
    n = len(records)
    by_id = {r["source_record_id"]: r for r in records}
    index = {r["source_record_id"]: i for i, r in enumerate(records)}

    pairs_idx, n_blocks = candidate_pairs(records)
    pairs = []
    uf = UnionFind(n)
    for a, b in pairs_idx:
        s = score_pair(records[a], records[b])
        pairs.append(dict(record_a=records[a]["source_record_id"],
                          record_b=records[b]["source_record_id"], **s))
        if s["tier"] == "auto":
            uf.union(a, b)

    clusters = defaultdict(list)
    for i, rec in enumerate(records):
        clusters[uf.find(i)].append(rec)
    cluster_list = sorted(clusters.values(),
                          key=lambda ms: min(m["source_record_id"] for m in ms))
    cluster_of = {}
    golden = []
    orders_by_record = defaultdict(list)
    for o in orders:
        if o["status"] == "completed":
            orders_by_record[o["source_record_id"]].append(o)
    for k, members in enumerate(cluster_list, 1):
        gid = f"G{k:04d}"
        for m in members:
            cluster_of[m["source_record_id"]] = gid
        surv = survive(members)
        member_orders = [o for m in members
                         for o in orders_by_record[m["source_record_id"]]]
        golden.append(dict(
            golden_id=gid, **surv, record_count=len(members),
            source_systems=";".join(sorted({m["source_system"] for m in members})),
            source_record_ids=";".join(sorted(m["source_record_id"] for m in members)),
            first_seen=min(m["created_at"] for m in members),
            last_seen=max(m["updated_at"] for m in members),
            completed_orders=len(member_orders),
            revenue_pkr=round(sum(float(o["amount_pkr"]) for o in member_orders), 2)))

    # Review queue = review-tier pairs not already in one cluster.
    review = [p for p in pairs if p["tier"] == "review"
              and cluster_of[p["record_a"]] != cluster_of[p["record_b"]]]
    for p in review:
        p["suggested_action"] = ("call/verify: shared contact, names differ"
                                 if p["trap"] else
                                 "manual check: likely duplicate, weak contact evidence")

    # ---- scoring vs ground truth (first and only truth read) --------
    truth = {r["source_record_id"]: r["true_customer_id"]
             for r in read_csv(RAW / "ground_truth_SAMPLE.csv")}
    trap_ids = {r["source_record_id"] for r in read_csv(RAW / "ground_truth_SAMPLE.csv")
                if r["shared_phone_trap"] == "yes"}
    true_groups = defaultdict(list)
    for rid, tid in truth.items():
        true_groups[tid].append(rid)
    true_pairs = {(a, b) for ids in true_groups.values()
                  for i, a in enumerate(sorted(ids)) for b in sorted(ids)[i + 1:]}
    auto_pairs = {(p["record_a"], p["record_b"]) for p in pairs if p["tier"] == "auto"}
    tp = len(auto_pairs & true_pairs)
    fp = len(auto_pairs - true_pairs)
    fn = len(true_pairs - auto_pairs)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    # Cluster-level pairwise quality (transitivity included).
    cluster_pairs = set()
    for g in golden:
        ids = g["source_record_ids"].split(";")
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                cluster_pairs.add((a, b))
    c_tp = len(cluster_pairs & true_pairs)
    c_prec = c_tp / len(cluster_pairs) if cluster_pairs else 0
    c_rec = c_tp / len(true_pairs) if true_pairs else 0
    review_true = sum(1 for p in review
                      if truth[p["record_a"]] == truth[p["record_b"]])
    trap_auto = sum(1 for p in pairs if p["tier"] == "auto"
                    and p["record_a"] in trap_ids and p["record_b"] in trap_ids
                    and truth[p["record_a"]] != truth[p["record_b"]])

    # ---- business impact --------------------------------------------
    completed = [o for o in orders if o["status"] == "completed"]
    total_revenue = round(sum(float(o["amount_pkr"]) for o in completed), 2)
    rec_orders = Counter(o["source_record_id"] for o in completed)
    before_customers = n
    after_customers = len(golden)
    before_repeat = sum(1 for c in rec_orders.values() if c >= 2)
    before_with = len(rec_orders)
    after_repeat = sum(1 for g in golden if g["completed_orders"] >= 2)
    after_with = sum(1 for g in golden if g["completed_orders"] > 0)
    dup_before = round(100 * (1 - len(true_groups) / n), 2)   # true dup share
    dup_after = round(100 * (1 - after_customers / n), 2)     # removed by auto
    summary = dict(
        business="Shalimar Home Store SAMPLE (fictional)",
        seed=55, true_customers=len(true_groups), source_records=n,
        per_system=dict(Counter(r["source_system"] for r in records)),
        orders=len(orders), completed_orders=len(completed),
        total_revenue_pkr=total_revenue,
        blocking_keys=n_blocks, candidate_pairs=len(pairs),
        all_possible_pairs=n * (n - 1) // 2,
        auto_pairs=len(auto_pairs), review_pairs_all=sum(
            1 for p in pairs if p["tier"] == "review"),
        review_queue=len(review), review_queue_true_duplicates=review_true,
        no_match_pairs=sum(1 for p in pairs if p["tier"] == "no_match"),
        trap_pairs_flagged=sum(1 for p in pairs if p["trap"]),
        trap_false_auto_merges=trap_auto,
        golden_records=after_customers,
        singleton_golden=sum(1 for g in golden if g["record_count"] == 1),
        multi_system_golden=sum(1 for g in golden if ";" in g["source_systems"]),
        cluster_size_distribution=dict(sorted(Counter(
            g["record_count"] for g in golden).items())),
        true_duplicate_pairs=len(true_pairs),
        auto_tp=tp, auto_fp=fp, auto_fn=fn,
        precision_pct=round(100 * precision, 2),
        recall_pct=round(100 * recall, 2), f1_pct=round(100 * f1, 2),
        cluster_precision_pct=round(100 * c_prec, 2),
        cluster_recall_pct=round(100 * c_rec, 2),
        duplicate_rate_before_pct=dup_before,
        duplicate_rate_removed_pct=dup_after,
        customer_count_before=before_customers,
        customer_count_after=after_customers,
        customer_count_inflation_pct=round(100 * (before_customers / len(true_groups) - 1), 2),
        customer_count_vs_truth_pct=round(100 * (after_customers / len(true_groups) - 1), 2),
        repeat_buyer_rate_before_pct=round(100 * before_repeat / before_with, 2),
        repeat_buyer_rate_after_pct=round(100 * after_repeat / after_with, 2),
        repeat_buyers_before=before_repeat, repeat_buyers_after=after_repeat,
        records_with_orders=before_with, golden_with_orders=after_with,
        revenue_per_customer_before_pkr=round(total_revenue / before_customers, 2),
        revenue_per_customer_after_pkr=round(total_revenue / after_customers, 2),
        auto_threshold=AUTO_THRESHOLD, review_threshold=REVIEW_THRESHOLD,
    )

    # ---- SQLite ------------------------------------------------------
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.executescript((SQL / "00_schema.sql").read_text())
    con.executemany(
        "INSERT INTO source_records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(r["source_record_id"], r["source_system"], r["source_customer_id"],
          r["full_name"], r["phone"], r["email"], r["city"], r["address"],
          r["created_at"], r["updated_at"], r["phone_norm"], r["email_norm"],
          r["name_norm"], r["city_norm"], r["address_norm"]) for r in records])
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)",
                    [(o["order_id"], o["source_record_id"], o["source_system"],
                      o["order_date"], o["status"], float(o["amount_pkr"]))
                     for o in orders])
    pair_rows = []
    for k, p in enumerate(sorted(pairs, key=lambda p: (p["record_a"], p["record_b"])), 1):
        p["pair_id"] = k
        pair_rows.append((k, p["record_a"], p["record_b"], p["score"], p["tier"],
                          int(p["phone_exact"]), int(p["email_exact"]),
                          p["name_sim"], int(p["city_same"]), p["address_sim"],
                          p["reasons"], p["trap"]))
    con.executemany("INSERT INTO match_pairs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", pair_rows)
    con.executemany("INSERT INTO clusters VALUES (?,?)",
                    [(rid, cluster_of[rid]) for rid in sorted(cluster_of)])
    con.executemany("INSERT INTO golden_records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(g["golden_id"], g["full_name"], g["phone"], g["email"],
                      g["city"], g["address"], g["record_count"],
                      g["source_systems"], g["source_record_ids"],
                      g["first_seen"], g["last_seen"], g["completed_orders"],
                      g["revenue_pkr"]) for g in golden])
    con.executemany("INSERT INTO review_queue VALUES (?,?,?,?,?,?)",
                    [(p["pair_id"], p["record_a"], p["record_b"], p["score"],
                      p["reasons"], p["suggested_action"]) for p in review])
    con.commit()
    # Execute analysis SQL files; keep first-column results as evidence.
    sql_evidence = {}
    for fname in ("01_matching_analysis.sql", "02_customer_mart.sql"):
        text = (SQL / fname).read_text()
        import re as _re
        queries = [q.strip() for q in _re.split(r";\s*\n", text)
                   if "SELECT" in q.upper()]
        sql_evidence[fname] = [con.execute(q).fetchall() for q in queries]
    con.close()
    summary["sql_queries_executed"] = sum(len(v) for v in sql_evidence.values())

    # ---- output CSVs ---------------------------------------------------
    def write_csv(name, rows, fields):
        with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    write_csv("golden_records_SAMPLE.csv", golden,
              ["golden_id", "full_name", "phone", "email", "city", "address",
               "record_count", "source_systems", "source_record_ids",
               "first_seen", "last_seen", "completed_orders", "revenue_pkr"])
    shown = [p for p in pairs if p["tier"] in ("auto", "review")]
    shown.sort(key=lambda p: (-p["score"], p["record_a"]))
    write_csv("match_pairs_SAMPLE.csv", shown,
              ["record_a", "record_b", "score", "tier", "phone_exact",
               "email_exact", "name_sim", "city_same", "address_sim",
               "reasons", "trap"])
    write_csv("review_queue_SAMPLE.csv",
              sorted(review, key=lambda p: -p["score"]),
              ["record_a", "record_b", "score", "reasons", "suggested_action"])
    (OUT / "identity_summary_SAMPLE.json").write_text(
        json.dumps(summary, indent=2) + "\n")

    _charts(summary, golden)
    return summary, dict(records=records, pairs=pairs, golden=golden,
                         review=review, orders=orders)


def _charts(s, golden):
    plt.rcParams.update({"font.size": 10, "axes.titlesize": 12})
    # 1 customer count before/after/truth
    fig, ax = plt.subplots(figsize=(7, 4))
    labels = ["Source records\n(before)", "Golden records\n(after auto)", "True customers\n(synthetic truth)"]
    vals = [s["customer_count_before"], s["customer_count_after"], s["true_customers"]]
    ax.bar(labels, vals, color=["#b03a2e", "#1a7f64", "#2e5f8a"])
    for i, v in enumerate(vals):
        ax.text(i, v + 40, f"{v:,}", ha="center", fontweight="bold")
    ax.set_title("Customer count: inflated records vs one true record (SAMPLE)")
    ax.set_ylabel("customers / records"); ax.set_ylim(0, max(vals) * 1.15)
    fig.tight_layout(); fig.savefig(OUT / "customer_count_before_after.png", dpi=150); plt.close(fig)
    # 2 match tiers
    fig, ax = plt.subplots(figsize=(7, 4))
    tiers = ["Auto-match", "Review queue\n(unresolved)", "No-match\n(candidate pairs)"]
    vals = [s["auto_pairs"], s["review_queue"], s["no_match_pairs"]]
    ax.barh(tiers, vals, color=["#1a7f64", "#d4a017", "#8a8d93"])
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, f"{v:,}", va="center", fontweight="bold")
    ax.set_title("Candidate pairs by decision tier (SAMPLE)")
    ax.set_xlabel("pairs"); fig.tight_layout()
    fig.savefig(OUT / "match_tiers.png", dpi=150); plt.close(fig)
    # 3 precision/recall/F1
    fig, ax = plt.subplots(figsize=(7, 4))
    metrics = ["Precision", "Recall", "F1"]
    vals = [s["precision_pct"], s["recall_pct"], s["f1_pct"]]
    ax.bar(metrics, vals, color=["#2e5f8a", "#7d4f9e", "#1a7f64"])
    for i, v in enumerate(vals):
        ax.text(i, v + 1.5, f"{v:.2f}%", ha="center", fontweight="bold")
    ax.set_ylim(0, 112); ax.set_ylabel("%")
    ax.set_title("Auto-match quality vs synthetic ground truth (SAMPLE)")
    fig.tight_layout(); fig.savefig(OUT / "match_quality.png", dpi=150); plt.close(fig)
    # 4 cluster sizes
    fig, ax = plt.subplots(figsize=(7, 4))
    dist = Counter(g["record_count"] for g in golden)
    xs = sorted(dist)
    ax.bar([str(x) for x in xs], [dist[x] for x in xs], color="#2e5f8a")
    for x in xs:
        ax.text(str(x), dist[x] + 12, f"{dist[x]:,}", ha="center", fontweight="bold")
    ax.set_xlabel("source records per golden record"); ax.set_ylabel("golden records")
    ax.set_title("Golden-record cluster sizes (SAMPLE)")
    fig.tight_layout(); fig.savefig(OUT / "cluster_sizes.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    print(json.dumps(build()[0], indent=2))
