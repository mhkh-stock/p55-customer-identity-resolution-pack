"""Normalisation, blocking, scoring and clustering for P55 (SAMPLE).

Fuzzy matching is implemented from scratch in stdlib (Levenshtein +
Jaro-Winkler + token similarity) -- no external identity service,
no extra packages. Ground truth is never read here.
"""
import re
import unicodedata
from collections import defaultdict

NAME_CANON = {"mohammad": "muhammad", "muhamad": "muhammad", "mohd": "muhammad",
              "m": "muhammad", "ahmad": "ahmed", "fatimah": "fatima",
              "husain": "hussain", "hussein": "hussain", "yousuf": "yusuf",
              "yousaf": "yusuf", "umar": "omar", "aisha": "ayesha",
              "zaynab": "zainab", "ibraheem": "ibrahim", "khaled": "khalid",
              "choudhry": "chaudhry", "chaudary": "chaudhry",
              "shaikh": "sheikh", "quraishi": "qureshi", "siddiqi": "siddiqui"}
HONORIFICS = {"mr", "mrs", "miss", "dr", "haji", "ch", "syed", "pir"}
AUTO_THRESHOLD = 70
REVIEW_THRESHOLD = 46


def norm_phone(raw):
    """Pakistani mobile -> +92XXXXXXXXXX, or '' if unusable."""
    if not raw:
        return ""
    d = re.sub(r"\D", "", str(raw))
    if d.startswith("0092"):
        d = d[4:]
    elif d.startswith("92") and len(d) == 12:
        d = d[2:]
    elif d.startswith("0") and len(d) == 11:
        d = d[1:]
    if len(d) == 10 and d.startswith("3"):
        return "+92" + d
    return ""


def norm_email(raw):
    if not raw:
        return ""
    e = str(raw).strip().lower()
    return e if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e) else ""


def norm_name(raw):
    if not raw:
        return ""
    s = unicodedata.normalize("NFKD", str(raw)).encode("ascii", "ignore").decode()
    tokens = re.findall(r"[a-z]+", s.lower())
    tokens = [NAME_CANON.get(t, t) for t in tokens if t not in HONORIFICS]
    return " ".join(tokens)


def norm_text(raw):
    if not raw:
        return ""
    s = unicodedata.normalize("NFKD", str(raw)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    s = re.sub(r"\b(st|street)\b", "street", s)
    s = re.sub(r"\b(h|house)\b", "house", s)
    return " ".join(s.split())


def levenshtein(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def lev_ratio(a, b):
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return 1 - levenshtein(a, b) / max(len(a), len(b))


def jaro(a, b):
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    match_dist = max(len(a), len(b)) // 2 - 1
    a_flags = [False] * len(a)
    b_flags = [False] * len(b)
    matches = 0
    for i, ca in enumerate(a):
        lo, hi = max(0, i - match_dist), min(len(b), i + match_dist + 1)
        for j in range(lo, hi):
            if not b_flags[j] and b[j] == ca:
                a_flags[i] = b_flags[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    transpositions = 0
    j = 0
    for i in range(len(a)):
        if a_flags[i]:
            while not b_flags[j]:
                j += 1
            if a[i] != b[j]:
                transpositions += 1
            j += 1
    return (matches / len(a) + matches / len(b) +
            (matches - transpositions / 2) / matches) / 3


def jaro_winkler(a, b, prefix_weight=0.1):
    j = jaro(a, b)
    prefix = 0
    for ca, cb in zip(a, b):
        if ca == cb and prefix < 4:
            prefix += 1
        else:
            break
    return j + prefix * prefix_weight * (1 - j)


def token_sim(a, b):
    """Best-alignment token similarity: handles dropped middle names."""
    ta, tb = a.split(), b.split()
    if not ta or not tb:
        return 0.0
    def best(tokens, others):
        return sum(max(jaro_winkler(t, o) for o in others) for t in tokens) / len(tokens)
    return (best(ta, tb) + best(tb, ta)) / 2


def name_sim(a_norm, b_norm):
    if not a_norm or not b_norm:
        return 0.0
    return round(max(token_sim(a_norm, b_norm),
                     jaro_winkler(a_norm.replace(" ", ""),
                                  b_norm.replace(" ", ""))), 4)


def address_sim(a_norm, b_norm):
    ta, tb = set(a_norm.split()), set(b_norm.split())
    if not ta or not tb:
        return 0.0
    return round(len(ta & tb) / len(ta | tb), 4)


def prepare(rec):
    """Attach normalised fields used by blocking/scoring."""
    rec = dict(rec)
    rec["phone_norm"] = norm_phone(rec.get("phone", ""))
    rec["email_norm"] = norm_email(rec.get("email", ""))
    rec["name_norm"] = norm_name(rec.get("full_name", ""))
    rec["city_norm"] = norm_text(rec.get("city", ""))
    rec["address_norm"] = norm_text(rec.get("address", ""))
    return rec


def blocking_keys(rec):
    keys = []
    if rec["phone_norm"]:
        keys.append(("phone", rec["phone_norm"]))
        keys.append(("phone7", rec["phone_norm"][-7:]))
    if rec["email_norm"]:
        keys.append(("email", rec["email_norm"]))
        keys.append(("email_local", rec["email_norm"].split("@")[0]))
    tokens = rec["name_norm"].split()
    if tokens:
        keys.append(("surname_city", tokens[-1] + "|" + rec["city_norm"]))
        keys.append(("first_surname", tokens[0] + "|" + tokens[-1]))
    return keys


def candidate_pairs(records):
    """Blocking: only pairs sharing a key are ever compared."""
    blocks = defaultdict(list)
    for i, rec in enumerate(records):
        for key in blocking_keys(rec):
            blocks[key].append(i)
    pairs = set()
    for members in blocks.values():
        if len(members) > 60:        # runaway block guard
            continue
        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                pairs.add((members[x], members[y]))
    return sorted(pairs), len(blocks)


def score_pair(a, b):
    """Weighted score 0-100 with explicit trap guards.

    phone exact 45 - email exact 40 - name up to 35 - city 5 -
    address up to 10 (capped at 100). A shared family phone (or shared
    email) with strongly different names is forced to REVIEW, never
    auto-merged on the contact field alone.
    """
    phone_exact = bool(a["phone_norm"]) and a["phone_norm"] == b["phone_norm"]
    email_exact = bool(a["email_norm"]) and a["email_norm"] == b["email_norm"]
    ns = name_sim(a["name_norm"], b["name_norm"])
    city_same = bool(a["city_norm"]) and a["city_norm"] == b["city_norm"]
    ads = address_sim(a["address_norm"], b["address_norm"])
    score = ((45 if phone_exact else 0) + (40 if email_exact else 0)
             + 35 * ns + (5 if city_same else 0) + 10 * ads)
    score = round(min(100.0, score), 2)
    reasons = []
    if phone_exact:
        reasons.append("phone_exact")
    if email_exact:
        reasons.append("email_exact")
    if ns >= 0.85:
        reasons.append("name_strong")
    elif ns >= 0.65:
        reasons.append("name_partial")
    if city_same:
        reasons.append("city_same")
    if ads >= 0.5:
        reasons.append("address_strong")
    trap = ""
    if phone_exact and not email_exact and ns < 0.85:
        trap = "shared_phone_name_conflict"
    elif email_exact and not phone_exact and ns < 0.85:
        trap = "shared_email_name_conflict"
    if trap:
        tier = "review"
        reasons.append(trap)
    elif score >= AUTO_THRESHOLD:
        tier = "auto"
    elif score >= REVIEW_THRESHOLD:
        tier = "review"
    else:
        tier = "no_match"
    return dict(score=score, tier=tier, phone_exact=phone_exact,
                email_exact=email_exact, name_sim=ns, city_same=city_same,
                address_sim=ads, reasons=";".join(reasons), trap=trap)


class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)
