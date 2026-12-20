"""Build the multi-page PDF report for P55 (SAMPLE) with reportlab."""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
NAVY = colors.HexColor("#1F3864")
TEAL = colors.HexColor("#1A7F64")


def build():
    s = json.loads((OUT / "identity_summary_SAMPLE.json").read_text())
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=NAVY, fontSize=22)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=NAVY)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10.5,
                          leading=15)
    small = ParagraphStyle("small", parent=body, fontSize=9, textColor=colors.grey)

    def table(rows, widths):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B9C4D6")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#EEF2F8")]),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 12 * mm,
                          "P55 Customer Identity Resolution — SAMPLE data, "
                          "fictional business, not real client work")
        canvas.drawRightString(195 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    story = [
        Paragraph("One True Customer Record", h1),
        Paragraph("Customer Identity Resolution &amp; Golden Record Pack — "
                  "Shalimar Home Store SAMPLE", h2),
        Paragraph(
            "<b>Honesty note.</b> Shalimar Home Store is a fictional Pakistani "
            "retail business and every record here is synthetic (seed 55), "
            "generated with duplicates and corruptions planted on purpose: "
            "name spelling and transliteration variants, phone format "
            "variants (+92 / 0 prefix, dashes, spaces), email typos and case, "
            "missing fields, address variants, changed phone numbers, and "
            "40 pairs of different people sharing one family phone. A "
            "ground-truth mapping exists only because the data was invented; "
            "the matching pipeline never reads it — it is used afterwards, "
            "once, to score precision and recall honestly. Fuzzy matching "
            "(Levenshtein, Jaro-Winkler, token similarity) is implemented "
            "from scratch in the Python standard library; no external "
            "identity service was used. This is a sample delivery, never "
            "claimed as real client work.", body),
        Spacer(1, 4 * mm),
        table([
            ["Measure", "Before", "After auto-match", "Truth / note"],
            ["Customer count", f"{s['customer_count_before']:,}",
             f"{s['customer_count_after']:,}",
             f"{s['true_customers']:,} true customers"],
            ["Count inflation vs truth",
             f"+{s['customer_count_inflation_pct']:.2f}%",
             f"+{s['customer_count_vs_truth_pct']:.2f}%",
             "rest sits in the review queue"],
            ["Duplicate share of records",
             f"{s['duplicate_rate_before_pct']:.2f}%",
             f"{s['duplicate_rate_removed_pct']:.2f} pts removed",
             "extra copies / source records"],
            ["Repeat-buyer rate",
             f"{s['repeat_buyer_rate_before_pct']:.2f}%",
             f"{s['repeat_buyer_rate_after_pct']:.2f}%",
             ">=2 completed orders"],
            ["Revenue per customer (PKR)",
             f"{s['revenue_per_customer_before_pkr']:,.2f}",
             f"{s['revenue_per_customer_after_pkr']:,.2f}",
             "completed orders only"],
        ], [52 * mm, 34 * mm, 40 * mm, 52 * mm]),
        Spacer(1, 3 * mm),
        Paragraph(
            f"The store thought it had {s['customer_count_before']:,} "
            f"customers across POS ({s['per_system']['POS']:,}), the online "
            f"store ({s['per_system']['ONLINE']:,}) and loyalty/CRM "
            f"({s['per_system']['LOYALTY']:,}). It really has "
            f"{s['true_customers']:,}. Auto-matching alone collapses the "
            f"records to {s['golden_records']:,} golden records — still "
            f"{s['customer_count_vs_truth_pct']:.2f}% above truth, because "
            f"{s['review_queue']:,} uncertain pairs are deliberately held "
            f"for a human instead of being merged on a guess. That is the "
            f"right trade: a wrong merge corrupts two customers' history; "
            f"a queued pair costs one manual check.", body),
        Image(str(OUT / "customer_count_before_after.png"),
              width=150 * mm, height=86 * mm),
        PageBreak(),
        Paragraph("Match quality, measured — not asserted", h2),
        Paragraph(
            f"Blocking compared {s['candidate_pairs']:,} candidate pairs out "
            f"of {s['all_possible_pairs']:,} possible pairs "
            f"({100 * s['candidate_pairs'] / s['all_possible_pairs']:.2f}%), "
            f"so the fuzzy scoring only runs where a match is plausible. "
            f"Of those, {s['auto_pairs']:,} pairs auto-matched, "
            f"{s['review_queue']:,} unresolved pairs went to the review "
            f"queue and {s['no_match_pairs']:,} were rejected. Against the "
            f"synthetic ground truth ({s['true_duplicate_pairs']:,} true "
            f"duplicate pairs), auto-matching scored precision "
            f"{s['precision_pct']:.2f}% (TP {s['auto_tp']:,}, FP "
            f"{s['auto_fp']}), recall {s['recall_pct']:.2f}% (FN "
            f"{s['auto_fn']}) and F1 {s['f1_pct']:.2f}%. At cluster level "
            f"(transitivity included) precision is "
            f"{s['cluster_precision_pct']:.2f}% and recall "
            f"{s['cluster_recall_pct']:.2f}%. The review queue contains "
            f"{s['review_queue_true_duplicates']} true duplicate pairs — "
            f"confirming those by hand is where the remaining recall lives. "
            f"Zero shared-family-phone traps were auto-merged: an exact "
            f"phone or email with name similarity below 0.85 is forced to "
            f"review, never merged on the contact field alone "
            f"({s['trap_pairs_flagged']} such pairs were flagged).", body),
        Image(str(OUT / "match_quality.png"), width=150 * mm, height=86 * mm),
        Image(str(OUT / "match_tiers.png"), width=150 * mm, height=86 * mm),
        PageBreak(),
        Paragraph("How the matching works", h2),
        table([
            ["Step", "Rule"],
            ["Normalise", "Phone -> +92XXXXXXXXXX (03xx/92xx/+92xx unified); "
                          "email trim+lowercase; name tokens canonicalised "
                          "(Mohammad/Mohd->Muhammad, Ahmad->Ahmed, "
                          "Fatimah->Fatima); honorifics dropped"],
            ["Blocking", "Compare only pairs sharing phone, phone last-7, "
                         "email, email local part, surname+city, or "
                         "first+surname"],
            ["Score", "Phone exact 45 + email exact 40 + name similarity "
                      "x35 + same city 5 + address similarity x10 (cap 100)"],
            ["Tiers", f"Auto >= {s['auto_threshold']}; review "
                      f"{s['review_threshold']}–{s['auto_threshold'] - 1} or "
                      "trap guard; below = no-match"],
            ["Trap guard", "Exact phone/email but name similarity < 0.85 "
                           "-> review (shared family phone / shared inbox)"],
            ["Clustering", "Connected components over auto-match edges only"],
        ], [32 * mm, 146 * mm]),
        Spacer(1, 3 * mm),
        Paragraph("Survivorship — which value wins in the golden record", h2),
        table([
            ["Field", "Rule"],
            ["Name", "Most complete form (most tokens, then longest); "
                     "title-case display preferred"],
            ["Phone / email", "Most recently updated non-empty value; "
                              "tie-break ONLINE > LOYALTY > POS"],
            ["City", "Most frequent value across the cluster"],
            ["Address", "Longest address, then most recently updated"],
            ["Lineage", "Every golden record lists its source systems and "
                        "source record IDs, first/last seen, completed "
                        "orders and revenue"],
        ], [32 * mm, 146 * mm]),
        Spacer(1, 3 * mm),
        Paragraph(
            f"{s['multi_system_golden']:,} of the {s['golden_records']:,} "
            f"golden records span more than one source system — those are "
            f"the customers the business was counting two or three times. "
            f"{s['singleton_golden']:,} golden records are singletons: some "
            f"are genuinely one-system customers, the rest are duplicates "
            f"whose evidence was too weak to auto-merge and which the "
            f"review queue exists to settle.", body),
        Image(str(OUT / "cluster_sizes.png"), width=150 * mm, height=86 * mm),
        PageBreak(),
        Paragraph("What this changes for the business", h2),
        Paragraph(
            f"Repeat-buyer rate was understated at "
            f"{s['repeat_buyer_rate_before_pct']:.2f}% because one loyal "
            f"customer's orders were scattered across duplicate records; at "
            f"golden grain it is {s['repeat_buyer_rate_after_pct']:.2f}% "
            f"({s['repeat_buyers_after']:,} of {s['golden_with_orders']:,} "
            f"golden records with orders). Revenue per customer roughly "
            f"doubles on paper — PKR "
            f"{s['revenue_per_customer_before_pkr']:,.2f} per source record "
            f"vs PKR {s['revenue_per_customer_after_pkr']:,.2f} per golden "
            f"record — not because revenue changed (PKR "
            f"{s['total_revenue_pkr']:,.2f} completed, reconciled exactly "
            f"in the workbook and SQLite) but because the denominator was "
            f"wrong. Marketing lists, loyalty points, credit decisions and "
            f"churn analysis built on the raw records inherit that error.", body),
        Paragraph("Limitations, stated plainly", h2),
        Paragraph(
            "1) Synthetic data is cleaner than real data: real extracts add "
            "free-text junk, shared shop numbers, staff test accounts and "
            "CNIC-level identifiers this pack does not model. "
            "2) Precision/recall are measurable here only because truth was "
            "planted; on client data the same pipeline ships with a sampled "
            "manual audit instead. 3) Thresholds (auto 70, review 46, trap "
            "guard 0.85) are tuned to this corruption profile and must be "
            "re-calibrated per client. 4) Changed-phone customers with no "
            "email are the hardest case and mostly land in review — that is "
            "honest, not a bug. 5) No external identity service, CNIC "
            "verification or address geocoding was used.", body),
        Paragraph("Deliverables &amp; rerun", h2),
        Paragraph(
            "Golden records CSV, scored match pairs CSV, review queue CSV, "
            "summary JSON, 4 charts, formatted Excel workbook with live "
            "formulas, this PDF, SQLite database (source_records, "
            "match_pairs, clusters, golden_records, review_queue) and the "
            "full rerunnable pipeline: <font face='Courier'>python "
            "src/run_all.py</font> regenerates everything from scratch and "
            f"runs the verification suite"
            + (f" ({s['verification_checks']} checks, all passing)"
               if "verification_checks" in s else "")
            + ".", body),
        Spacer(1, 4 * mm),
        Paragraph("Prepared as a SAMPLE portfolio delivery. Shalimar Home "
                  "Store is fictional; no real customer data was used.",
                  small),
    ]
    path = OUT / "identity_resolution_report_SAMPLE.pdf"
    SimpleDocTemplate(str(path), pagesize=A4,
                      leftMargin=15 * mm, rightMargin=15 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm,
                      title="P55 Customer Identity Resolution (SAMPLE)",
                      author="Muhammad Hashir").build(story, onFirstPage=footer,
                                                      onLaterPages=footer)
    return path


if __name__ == "__main__":
    print(build().name)
