"""Season handling for the rate sheet. Season text is kept exactly as supplied; it is interpreted here at look-up time."""
import re
from functools import lru_cache

MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
D = r"\s*[–—-]\s*"
P_A = re.compile(rf"^(\d{{1,2}})\s*([A-Za-z]{{3,}}){D}(\d{{1,2}})\s*([A-Za-z]{{3,}})")   # 15 Dec–31 Mar
P_B = re.compile(rf"^(\d{{1,2}}){D}(\d{{1,2}})\s*([A-Za-z]{{3,}})")                       # 15–31 Dec
P_C = re.compile(rf"^([A-Za-z]{{3,}})\s*(\d{{1,2}}){D}(\d{{1,2}})$")                       # Dec 21–31
P_D = re.compile(rf"^([A-Za-z]{{3,}}){D}([A-Za-z]{{3,}})$")                                # Jan–Mar
P_E = re.compile(r"^([A-Za-z]{3,})$")                                                      # Nov


def _m(s):
    return MON.get(s[:3].lower())


@lru_cache(maxsize=None)
def parse_ranges(season):
    """Return a tuple of ((m1,d1),(m2,d2)) ranges, or () when the text only holds a label (High, Low, ...)."""
    mt = re.search(r"\(([^)]*)\)", season)
    body = mt.group(1) if mt else season
    out = []
    for chunk in re.split(r"[;,]", body):
        c = chunk.strip()
        if m := P_A.match(c):
            a, b = _m(m[2]), _m(m[4])
            if a and b: out.append(((a, int(m[1])), (b, int(m[3]))))
        elif m := P_B.match(c):
            b = _m(m[3])
            if b: out.append(((b, int(m[1])), (b, int(m[2]))))
        elif m := P_C.match(c):
            a = _m(m[1])
            if a: out.append(((a, int(m[2])), (a, int(m[3]))))
        elif m := P_D.match(c):
            a, b = _m(m[1]), _m(m[2])
            if a and b: out.append(((a, 1), (b, 31)))
        elif m := P_E.match(c):
            a = _m(m[1])
            if a: out.append(((a, 1), (a, 31)))
    return tuple(out)


def label_of(season):
    w = season.strip().split(" ")[0].lower()
    return w if w in ("peak", "high", "mid", "shoulder", "low") else "other"


# For rows that carry only a label (e.g. "High"), these are the labels tried for each month, in order.
PREFS = {1: ["high", "peak"], 2: ["high", "peak"], 3: ["shoulder", "mid", "high"], 4: ["low"], 5: ["low"],
         6: ["shoulder", "mid", "high"], 7: ["peak", "high"], 8: ["peak", "high"], 9: ["shoulder", "mid", "high"],
         10: ["shoulder", "mid", "high"], 11: ["low"], 12: ["high", "peak"]}


def _in(v, a, b):
    return (a <= v <= b) if a <= b else (v >= a or v <= b)


def pick_row(rows, d):
    """Choose the rate row that applies on date d. Rows with explicit dates win over plain labels."""
    v = (d.month, d.day)
    for r in rows:
        rg = parse_ranges(r.season)
        if rg and any(_in(v, a, b) for a, b in rg):
            return r
    plain = {}
    for r in rows:
        if not parse_ranges(r.season):
            plain.setdefault(label_of(r.season), r)
    for lab in PREFS[d.month]:
        if lab in plain:
            return plain[lab]
    return plain.get("other")


def year_ok(validity, year):
    ys = [int(y) for y in re.findall(r"20\d\d", validity or "")]
    return True if not ys else min(ys) <= year <= max(ys)


def season_name(d):
    m = d.month
    if m in (1, 2, 3): return "Calving season (Jan–Mar)"
    if m in (4, 5): return "Green season (Apr–May)"
    if m in (6, 7, 8, 9, 10): return "Dry season (Jun–Oct)"
    return "Short rains (Nov–Dec)"
