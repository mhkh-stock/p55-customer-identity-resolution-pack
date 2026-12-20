"""Generate SAMPLE source extracts for P55 (seed 55, deterministic).

Shalimar Home Store SAMPLE is fictional. 1,200 true customers are
invented first, then emitted as ~3,000 messy records across POS,
online store and loyalty/CRM with planted duplicates and corruptions.
The ground-truth mapping is written ONLY so match quality can be
scored honestly; matching logic never reads it (see docs/method.md).
In a real client job this file would not exist.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SEED = 55
TRUE_CUSTOMERS = 1200

FIRST_M = ["Muhammad", "Ahmed", "Ali", "Hassan", "Usman", "Bilal", "Hamza",
           "Omar", "Yusuf", "Ibrahim", "Khalid", "Tariq", "Imran", "Shahid",
           "Rashid", "Nasir", "Arslan", "Danish", "Faisal", "Waqas", "Adnan",
           "Salman", "Zubair", "Adeel", "Kamran", "Naveed", "Sajid", "Asif",
           "Junaid", "Talha"]
FIRST_F = ["Fatima", "Ayesha", "Maryam", "Zainab", "Hira", "Mahnoor", "Iqra",
           "Amna", "Sana", "Rabia", "Nadia", "Shazia", "Farah", "Mehwish",
           "Anum", "Kiran", "Sidra", "Areeba", "Noor Fatima", "Hafsa",
           "Laiba", "Eman", "Alisha", "Momina", "Rimsha", "Aiza", "Zoya",
           "Maham", "Aiman", "Sehar"]
LAST = ["Khan", "Malik", "Ahmed", "Ali", "Hussain", "Shah", "Butt", "Chaudhry",
        "Raza", "Iqbal", "Akhtar", "Mahmood", "Aslam", "Qureshi", "Sheikh",
        "Mirza", "Baig", "Dar", "Gill", "Cheema", "Warraich", "Awan", "Bhatti",
        "Mughal", "Ansari", "Siddiqui", "Farooqi", "Hashmi", "Kazmi", "Rizvi",
        "Javed", "Anwar", "Saeed", "Latif", "Aziz", "Hanif", "Sharif", "Nawaz",
        "Pervez", "Saleem", "Younis", "Ghani", "Rafiq", "Sattar", "Wahid",
        "Zaman", "Ashraf", "Bashir", "Nazir", "Qadir", "Sultan", "Tahir",
        "Waheed", "Zafar", "Abbas", "Haider", "Jaffar", "Mehdi", "Naqvi",
        "Rizwan", "Sarwar"]
CITIES = [("Lahore", 30), ("Karachi", 26), ("Islamabad", 12), ("Rawalpindi", 8),
          ("Faisalabad", 7), ("Multan", 5), ("Peshawar", 5), ("Gujranwala", 4),
          ("Sialkot", 3)]
AREAS = ["Model Town", "DHA Phase 5", "Johar Town", "Gulberg", "Cantt",
         "Bahria Town", "Wapda Town", "Valencia", "Samanabad", "Clifton",
         "North Nazimabad", "Gulshan-e-Iqbal", "F-10", "G-11", "Satellite Town",
         "People's Colony", "Hayatabad", "University Town"]
NAME_VARIANTS = {"Muhammad": ["Mohammad", "Muhamad", "Mohd", "M."],
                 "Ahmed": ["Ahmad"], "Fatima": ["Fatimah"],
                 "Hussain": ["Husain", "Hussein"], "Yusuf": ["Yousuf", "Yousaf"],
                 "Omar": ["Umar"], "Ayesha": ["Aisha"], "Zainab": ["Zaynab"],
                 "Ibrahim": ["Ibraheem"], "Khalid": ["Khaled"],
                 "Chaudhry": ["Choudhry", "Chaudary"], "Sheikh": ["Shaikh"],
                 "Qureshi": ["Quraishi"], "Siddiqui": ["Siddiqi"]}


def _phone(rng, used):
    while True:
        p = "03" + rng.choice(["00", "01", "02", "03", "04", "05", "21", "22",
                               "33", "42", "45"]) + "".join(
            rng.choice("0123456789") for _ in range(7))
        if p not in used:
            used.add(p)
            return p


def _fmt_phone(rng, p):
    """Same number, many costumes: 0300-1234567 / +92 300 ... / plain."""
    nat = p[1:]                      # 3001234567
    style = rng.random()
    if style < 0.30:
        return f"{p[:4]}-{p[4:]}"
    if style < 0.50:
        return f"+92 {nat[:3]} {nat[3:]}"
    if style < 0.62:
        return f"92{nat}"
    if style < 0.74:
        return f"{p[:4]} {p[4:]}"
    if style < 0.82:
        return f"+92-{nat[:3]}-{nat[3:]}"
    return p


def _typo(rng, word):
    if len(word) < 4:
        return word
    i = rng.randrange(1, len(word) - 1)
    kind = rng.random()
    if kind < 0.4:                   # swap neighbours
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    if kind < 0.7:                   # drop a letter
        return word[:i] + word[i + 1:]
    return word[:i] + word[i] + word[i:]   # double a letter


def _name_variant(rng, name):
    tokens = name.split()
    out = []
    for t in tokens:
        if t in NAME_VARIANTS and rng.random() < 0.55:
            out.append(rng.choice(NAME_VARIANTS[t]))
        elif rng.random() < 0.10:
            out.append(_typo(rng, t))
        else:
            out.append(t)
    if len(out) > 2 and rng.random() < 0.25:   # middle name dropped
        out = [out[0], out[-1]]
    s = " ".join(out)
    r = rng.random()
    if r < 0.12:
        s = s.upper()
    elif r < 0.20:
        s = s.lower()
    return s


def _email_variant(rng, email):
    if rng.random() < 0.14:          # typo in local part or domain
        local, dom = email.split("@")
        if rng.random() < 0.5:
            local = _typo(rng, local.replace(".", ""))
        else:
            dom = rng.choice(["gamil.com", "gmial.com", "yahooo.com",
                              "hotmial.com", "gmail.co"])
        email = f"{local}@{dom}"
    if rng.random() < 0.20:
        email = email.upper()
    if rng.random() < 0.08:
        email = " " + email + " "
    return email


def _address_variant(rng, addr):
    s = addr
    if rng.random() < 0.45:
        s = s.replace("House ", "H# ").replace("Street ", "St ")
    if rng.random() < 0.25:          # house number dropped
        parts = s.split(", ")
        s = ", ".join(parts[1:]) if len(parts) > 1 else s
    if rng.random() < 0.15:
        s = s.upper()
    return s


def generate():
    rng = random.Random(SEED)
    RAW.mkdir(parents=True, exist_ok=True)
    city_pool = [c for c, w in CITIES for _ in range(w)]
    used_phones, used_emails = set(), set()

    customers = []
    for i in range(1, TRUE_CUSTOMERS + 1):
        first = rng.choice(FIRST_M + FIRST_F)
        middle = rng.choice(["", "", "", "Ali", "Ahmad", "Hassan", "Raza",
                             "Bibi", "Fatima", "Noor", "Din"])
        last = rng.choice(LAST)
        name = " ".join(x for x in [first, middle, last] if x)
        phone = _phone(rng, used_phones)
        local = (first.split()[0] + "." + last).lower().replace("'", "")
        email = f"{local}{rng.randrange(1, 999)}@" + rng.choice(
            ["gmail.com"] * 6 + ["yahoo.com", "hotmail.com", "outlook.com"])
        while email in used_emails:
            email = f"{local}{rng.randrange(1000, 9999)}@gmail.com"
        used_emails.add(email)
        city = rng.choice(city_pool)
        addr = (f"House {rng.randrange(1, 400)}, Street {rng.randrange(1, 60)}, "
                f"{rng.choice(AREAS)}")
        customers.append(dict(true_id=f"T{i:04d}", name=name, phone=phone,
                              email=email, city=city, address=addr))

    # Planted trap: 40 pairs of DIFFERENT people sharing one family phone.
    trap_pairs = []
    idx = rng.sample(range(TRUE_CUSTOMERS), 80)
    for k in range(0, 80, 2):
        a, b = customers[idx[k]], customers[idx[k + 1]]
        b["phone"] = a["phone"]
        trap_pairs.append((a["true_id"], b["true_id"]))
    trap_ids = {t for pair in trap_pairs for t in pair}

    systems = [("POS", "pos"), ("ONLINE", "online"), ("LOYALTY", "loyalty")]
    records = {s: [] for s, _ in systems}
    truth = []
    counters = {s: 0 for s, _ in systems}

    def emit(cust, system):
        counters[system] += 1
        rid = f"{system}-{counters[system]:04d}"
        # phone: missing / changed / reformatted
        r = rng.random()
        if r < (0.10 if system != "ONLINE" else 0.05):
            phone = ""
        elif r < 0.18:               # changed number, old one gone
            phone = _fmt_phone(rng, _phone(rng, used_phones))
        else:
            phone = _fmt_phone(rng, cust["phone"])
        # email: POS often has none
        miss = {"POS": 0.55, "ONLINE": 0.04, "LOYALTY": 0.18}[system]
        email = "" if rng.random() < miss else _email_variant(rng, cust["email"])
        city = cust["city"] if rng.random() > 0.03 else rng.choice(city_pool)
        address = "" if rng.random() < 0.22 else _address_variant(rng, cust["address"])
        created = date(2023, 1, 1) + timedelta(days=rng.randrange(0, 900))
        updated = created + timedelta(days=rng.randrange(0, 400))
        if updated > date(2026, 6, 30):
            updated = date(2026, 6, 30)
        records[system].append(dict(
            source_record_id=rid, source_system=system,
            source_customer_id=f"{system[:3]}C{counters[system]:05d}",
            full_name=_name_variant(rng, cust["name"]), phone=phone,
            email=email, city=city, address=address,
            created_at=created.isoformat(), updated_at=updated.isoformat()))
        truth.append(dict(source_record_id=rid, true_customer_id=cust["true_id"],
                          shared_phone_trap="yes" if cust["true_id"] in trap_ids else "no"))

    for cust in customers:
        r = rng.random()
        n_systems = 1 if r < 0.15 else (2 if r < 0.50 else 3)
        for system, _ in rng.sample(systems, n_systems):
            emit(cust, system)
        if rng.random() < 0.15:      # duplicate inside the same system too
            emit(cust, rng.choice(systems)[0])

    # Orders hang off SOURCE records (that is the business pain).
    orders = []
    oid = 0
    all_records = [r for s, _ in systems for r in records[s]]
    for rec in all_records:
        n = rng.choices([0, 1, 2, 3, 4, 5, 6],
                        weights=[18, 30, 24, 14, 8, 4, 2])[0]
        for _ in range(n):
            oid += 1
            d = date(2025, 7, 1) + timedelta(days=rng.randrange(0, 365))
            amount = round(min(95000, max(450, rng.lognormvariate(8.6, 0.75))), 2)
            orders.append(dict(
                order_id=f"ORD-{oid:05d}", source_record_id=rec["source_record_id"],
                source_system=rec["source_system"], order_date=d.isoformat(),
                status=rng.choices(["completed", "cancelled", "refunded"],
                                   weights=[92, 5, 3])[0],
                amount_pkr=f"{amount:.2f}"))

    def write(name, rows, fields):
        with open(RAW / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    fields = ["source_record_id", "source_system", "source_customer_id",
              "full_name", "phone", "email", "city", "address",
              "created_at", "updated_at"]
    for system, slug in systems:
        write(f"{slug}_customers_SAMPLE.csv", records[system], fields)
    write("orders_SAMPLE.csv", orders,
          ["order_id", "source_record_id", "source_system", "order_date",
           "status", "amount_pkr"])
    write("ground_truth_SAMPLE.csv", truth,
          ["source_record_id", "true_customer_id", "shared_phone_trap"])
    return {"true_customers": TRUE_CUSTOMERS,
            "source_records": len(all_records),
            "orders": len(orders),
            "trap_pairs": len(trap_pairs),
            "per_system": {s: len(records[s]) for s, _ in systems}}


if __name__ == "__main__":
    print(generate())
