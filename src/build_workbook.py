"""Build the formatted Excel workbook for P55 (SAMPLE).

Summary sheet carries live formulas over the data sheets and over
the TP/FP/FN inputs, so the client can audit every headline number.
"""
import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
OUT, RAW = ROOT / "outputs", ROOT / "data" / "raw"
NAVY, TEAL, LIGHT = "1F3864", "1A7F64", "DCE6F1"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


def style_header(ws, ncols, row=1):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
    ws.freeze_panes = ws.cell(row=row + 1, column=1).coordinate
    ws.auto_filter.ref = f"A{row}:{get_column_letter(ncols)}{row}"


def add_sheet(wb, title, rows, widths, number_formats=None):
    ws = wb.create_sheet(title)
    for r in rows:
        ws.append(r)
    style_header(ws, len(rows[0]))
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    if number_formats:
        for col, fmt in number_formats.items():
            for row in range(2, len(rows) + 1):
                ws.cell(row=row, column=col).number_format = fmt
    return ws


def build():
    s = json.loads((OUT / "identity_summary_SAMPLE.json").read_text())
    golden = read_csv(OUT / "golden_records_SAMPLE.csv")
    pairs = read_csv(OUT / "match_pairs_SAMPLE.csv")
    review = read_csv(OUT / "review_queue_SAMPLE.csv")
    source = []
    for slug in ("pos", "online", "loyalty"):
        rows = read_csv(RAW / f"{slug}_customers_SAMPLE.csv")
        source = rows if not source else source + rows[1:]
    # numeric coercion for formula-friendly sheets
    for r in golden[1:]:
        r[6] = int(r[6]); r[11] = int(r[11]); r[12] = float(r[12])
    for r in pairs[1:]:
        r[2] = float(r[2]); r[6] = float(r[6]); r[8] = float(r[8])
    for r in review[1:]:
        r[2] = float(r[2])

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.sheet_properties.tabColor = TEAL
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 58
    title = ws["A1"]
    title.value = "P55 — Customer Identity Resolution & Golden Record Pack (SAMPLE)"
    title.font = Font(bold=True, size=14, color=NAVY)
    ws["A2"] = ("Shalimar Home Store SAMPLE (fictional) — synthetic data, "
                "seed 55. Yellow cells are inputs; white cells are live formulas.")
    ws["A2"].font = Font(italic=True, size=10)

    inputs = [
        ("True customers (synthetic ground truth)", s["true_customers"]),
        ("Source records (POS + online + loyalty)", s["source_records"]),
        ("Auto-match true positives (TP)", s["auto_tp"]),
        ("Auto-match false positives (FP)", s["auto_fp"]),
        ("Missed duplicate pairs (FN)", s["auto_fn"]),
        ("Total completed revenue (PKR)", s["total_revenue_pkr"]),
    ]
    row = 4
    ws.cell(row=row, column=1, value="Inputs").font = Font(bold=True, color="FFFFFF")
    ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=NAVY)
    input_rows = {}
    for label, value in inputs:
        row += 1
        ws.cell(row=row, column=1, value=label)
        c = ws.cell(row=row, column=2, value=value)
        c.fill = PatternFill("solid", fgColor="FFF2CC")
        c.number_format = '#,##0.00' if isinstance(value, float) else '#,##0'
        input_rows[label] = row
    tp = input_rows["Auto-match true positives (TP)"]
    fp = input_rows["Auto-match false positives (FP)"]
    fn = input_rows["Missed duplicate pairs (FN)"]
    truth_r = input_rows["True customers (synthetic ground truth)"]
    src_r = input_rows["Source records (POS + online + loyalty)"]
    rev_r = input_rows["Total completed revenue (PKR)"]
    g_last = len(golden)
    p_last = len(pairs)

    row += 2
    ws.cell(row=row, column=1, value="Headline results (live formulas)").font = \
        Font(bold=True, color="FFFFFF")
    ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=TEAL)
    formulas = [
        ("Golden records (count of Golden sheet)",
         f"=COUNTA(Golden!A2:A{g_last})", '#,##0'),
        ("Customer-count inflation before dedup",
         f"=B{src_r}/B{truth_r}-1", '0.00%'),
        ("Golden count vs true customers",
         f"=COUNTA(Golden!A2:A{g_last})/B{truth_r}-1", '0.00%'),
        ("Auto-match precision  TP/(TP+FP)",
         f"=IF(B{tp}+B{fp}=0,0,B{tp}/(B{tp}+B{fp}))", '0.00%'),
        ("Auto-match recall  TP/(TP+FN)",
         f"=IF(B{tp}+B{fn}=0,0,B{tp}/(B{tp}+B{fn}))", '0.00%'),
        ("Auto-match F1", None, '0.00%'),  # filled below (needs rows above)
        ("Auto-match pairs (Match Pairs sheet)",
         f'=COUNTIF(\'Match Pairs\'!D2:D{p_last},"auto")', '#,##0'),
        ("Review queue pairs (Review Queue sheet)",
         f"=COUNTA('Review Queue'!A2:A{len(review)})", '#,##0'),
        ("Golden revenue check (SUM of Golden sheet, PKR)",
         f"=SUM(Golden!M2:M{g_last})", '#,##0.00'),
        ("Revenue reconciles to input? (0 = yes)",
         f"=ROUND(SUM(Golden!M2:M{g_last})-B{rev_r},2)", '#,##0.00'),
        ("Revenue per source record before (PKR)",
         f"=B{rev_r}/B{src_r}", '#,##0.00'),
        ("Revenue per golden record after (PKR)",
         f"=B{rev_r}/COUNTA(Golden!A2:A{g_last})", '#,##0.00'),
        ("Repeat-buyer rate after dedup",
         f'=COUNTIF(Golden!L2:L{g_last},">=2")/COUNTIF(Golden!L2:L{g_last},">0")',
         '0.00%'),
        ("Singleton golden records",
         f"=COUNTIF(Golden!G2:G{g_last},1)", '#,##0'),
        ("Multi-system golden records",
         f'=COUNTIF(Golden!H2:H{g_last},"*;*")', '#,##0'),
    ]
    formula_rows = {}
    for label, formula, fmt in formulas:
        row += 1
        ws.cell(row=row, column=1, value=label)
        formula_rows[label] = row
        if formula:
            c = ws.cell(row=row, column=2, value=formula)
            c.number_format = fmt
    pr = formula_rows["Auto-match precision  TP/(TP+FP)"]
    rc = formula_rows["Auto-match recall  TP/(TP+FN)"]
    f1_row = formula_rows["Auto-match F1"]
    c = ws.cell(row=f1_row, column=2,
                value=f"=IF(B{pr}+B{rc}=0,0,2*B{pr}*B{rc}/(B{pr}+B{rc}))")
    c.number_format = '0.00%'
    notes = [
        "Ground truth exists only because the data is synthetic; matching never reads it.",
        "Auto = score >= 70 with trap guards; review = 46-69 or shared-contact name conflict.",
        "Revenue = completed orders only. Golden revenue must reconcile to the input total.",
        "Review queue still holds true duplicates a human must confirm — by design, not failure.",
    ]
    row += 2
    for note in notes:
        ws.cell(row=row, column=1, value="• " + note).font = Font(size=10)
        row += 1

    add_sheet(wb, "Golden", golden,
              [11, 26, 16, 30, 14, 34, 11, 20, 34, 12, 12, 13, 15],
              {13: '#,##0.00'})
    add_sheet(wb, "Match Pairs", pairs,
              [14, 14, 9, 10, 11, 11, 10, 10, 11, 44, 30],
              {3: '0.00', 7: '0.0000', 9: '0.0000'})
    add_sheet(wb, "Review Queue", review, [14, 14, 9, 48, 52], {3: '0.00'})
    add_sheet(wb, "Source Records", source,
              [15, 13, 16, 26, 18, 30, 14, 34, 12, 12])
    method = wb.create_sheet("Method & Rules")
    method.column_dimensions["A"].width = 30
    method.column_dimensions["B"].width = 110
    rows = [
        ("Step", "Rule (SAMPLE pack — see docs/method.md for full text)"),
        ("Normalise phone", "Strip punctuation; 03xx / 92xx / +92xx -> +92XXXXXXXXXX; unusable -> blank"),
        ("Normalise email", "Trim + lowercase; invalid shape -> blank"),
        ("Normalise name", "Lowercase tokens; Mohammad/Mohd->Muhammad, Ahmad->Ahmed, Fatimah->Fatima, etc.; honorifics dropped"),
        ("Blocking", "Pairs compared only if they share phone, phone last-7, email, email local part, surname+city, or first+surname"),
        ("Score", "Phone exact 45 + email exact 40 + name similarity x35 + same city 5 + address similarity x10, capped at 100"),
        ("Auto-match", "Score >= 70 AND no trap guard triggered"),
        ("Trap guard", "Exact phone (or email) with name similarity < 0.85 -> review, never auto (shared family phone)"),
        ("Review", "Score 46-69, or trap guard; human confirms before merging"),
        ("Clustering", "Connected components over auto-match edges only"),
        ("Survivorship: name", "Most complete name form; title-case display preferred"),
        ("Survivorship: phone/email", "Most recently updated non-empty; tie-break ONLINE > LOYALTY > POS"),
        ("Survivorship: city/address", "City = most frequent; address = longest, then most recent"),
        ("Honesty", "SAMPLE synthetic data; ground truth used only for scoring; fuzzy matching written from scratch (stdlib)"),
    ]
    for r in rows:
        method.append(list(r))
    style_header(method, 2)
    for row_cells in method.iter_rows(min_row=2):
        row_cells[1].alignment = Alignment(wrap_text=True, vertical="top")
        method.row_dimensions[row_cells[0].row].height = 30
    for title in ("Golden", "Match Pairs", "Review Queue", "Source Records"):
        wb[title].sheet_properties.tabColor = NAVY
    path = OUT / "identity_resolution_workbook_SAMPLE.xlsx"
    wb.save(path)
    return path


if __name__ == "__main__":
    print(build().name)
