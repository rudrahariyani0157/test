"""Pricing engine: finds matching stays, prices park fees / activities / logistics and checks the budget."""
import datetime
import math
from collections import defaultdict

from .models import RateRow, Activity, PricingConfig
from .seasons import pick_row, year_ok, season_name

ALIAS = {"single": ["Single"], "double": ["Double", "Double/Twin", "PPS", "Sharing"], "triple": ["Triple", "Triple PPS"],
         "family": ["Family", "Family Suite", "Family 4", "Quad", "Family 5"]}
CAP = {"single": 1, "double": 2, "triple": 3, "family": 4}
ROOM_LABEL = {"single": "Single", "double": "Double/Twin", "triple": "Triple", "family": "Family"}
SEG_LABEL = {"serengeti": "Serengeti / Ndutu", "karatu": "Karatu / Ngorongoro", "dar": "Dar es Salaam"}
SERENGETI_WORDS = ("serengeti", "seronera", "makoma", "kogatende", "ndutu")
KARATU_WORDS = ("karatu", "ngorongoro")
MEALS = ("any", "BB", "HB", "FB", "All Inclusive")


def r2(x):
    return round(float(x) + 1e-9, 2)


def region_of(location):
    loc = location.lower()
    if any(w in loc for w in SERENGETI_WORDS): return "serengeti"
    if any(w in loc for w in KARATU_WORDS): return "karatu"
    return None


# ---------------------------------------------------------------- input
def make_plan(nights):
    d = 1 if nights >= 4 else 0
    k = 1 if nights >= 3 else 0
    s = nights - k - d
    plan, off = [], 0
    for key, n in (("serengeti", s), ("karatu", k), ("dar", d)):
        if n > 0:
            plan.append({"key": key, "label": SEG_LABEL[key], "nights": n, "offset": off})
            off += n
    return plan


def parse_state(d):
    errs = []
    try:
        start = datetime.date.fromisoformat(str(d.get("start_date", "")))
    except ValueError:
        start = None
        errs.append("Choose a start date.")
    def num(k, default=0):
        try: return float(d.get(k) or default)
        except (TypeError, ValueError): return default
    days = int(num("days"))
    if not 2 <= days <= 21: errs.append("Trip length must be between 2 and 21 days.")
    adults = int(num("adults"))
    if adults < 1: errs.append("At least one adult (16+) is needed.")
    kids = []
    for a in d.get("children") or []:
        try: kids.append(max(0, min(15, int(a))))
        except (TypeError, ValueError): pass
    rooms = {k: max(0, int((d.get("rooms") or {}).get(k) or 0)) for k in CAP}
    T = adults + len(kids)
    ages = [30] * adults + kids
    R = sum(rooms.values())
    if R == 0: errs.append("Add at least one room.")
    if R > T: errs.append(f"{R} rooms for {T} travellers: reduce the rooms.")
    if sum(rooms[k] * CAP[k] for k in CAP) < T: errs.append("The rooms do not have space for everyone.")
    nat = d.get("nationality") if d.get("nationality") in ("non_ea", "resident", "ea") else "non_ea"
    meal = d.get("meal") if d.get("meal") in MEALS else "any"
    acts = {}
    for k, v in (d.get("activities") or {}).items():
        try:
            if int(v) > 0: acts[k] = min(int(v), 20)
        except (TypeError, ValueError): pass
    nights = max(days - 1, 0)
    st = dict(start=start, days=days, nights=nights, adults=adults, kids=kids, ages=ages, T=T, rooms=rooms, nationality=nat,
              meal=meal, budget=num("budget"), room_budget=num("room_budget"), selection=d.get("selection") or {}, activities=acts,
              plan=make_plan(nights), origin=(d.get("origin") or "your home city").strip()[:60],
              name=(d.get("name") or "").strip()[:120], email=(d.get("email") or "").strip()[:160], phone=(d.get("phone") or "").strip()[:60])
    return st, errs


def occupants(st):
    rooms = [t for t in ("double", "triple", "family", "single") for _ in range(st["rooms"][t])]
    occ = [1] * len(rooms)
    left = st["T"] - len(rooms)
    for i, t in enumerate(rooms):
        add = min(left, CAP[t] - 1)
        occ[i] += add
        left -= add
    return [{"type": t, "occ": o} for t, o in zip(rooms, occ)]


# ---------------------------------------------------------------- stays
def _groups():
    g, meta = defaultdict(list), {}
    for r in RateRow.objects.filter(active=True):
        g[(r.property, r.meal, r.occupancy)].append(r)
        meta[r.property] = (r.location, r.supplier)
    return g, meta


def _price_property(groups, prop, meal, rooms, dates, room_budget):
    total, labels, warn, lines = 0.0, [], set(), {}
    for d in dates:
        for room in rooms:
            row = None
            for alias in ALIAS[room["type"]]:
                row = pick_row(groups.get((prop, meal, alias), []), d)
                if row: break
            if not row: return None
            cost = float(row.rate) * (room["occ"] if "person" in row.basis.lower() else 1)
            if room_budget and cost > room_budget + 1e-9: return None
            total += cost
            labels.append(row.season)
            if not year_ok(row.validity, d.year): warn.add(f"Rate validity is {row.validity}")
            lines[room["type"]] = f"{row.occupancy}: ${float(row.rate):,.2f} {row.basis.lower()}"
    return {"total": total, "season": labels[0] if labels else "", "warn": sorted(warn), "rates": list(lines.values())}


def find_options(st):
    groups, meta = _groups()
    rooms = occupants(st)
    combos = sorted({(p, m) for (p, m, _) in groups})
    out = {}
    for seg in st["plan"]:
        if seg["key"] == "dar": continue
        dates = [st["start"] + datetime.timedelta(days=seg["offset"] + i) for i in range(seg["nights"])]
        opts = []
        for prop, meal in combos:
            loc, sup = meta[prop]
            if region_of(loc) != seg["key"]: continue
            if st["meal"] != "any" and meal != st["meal"]: continue
            p = _price_property(groups, prop, meal, rooms, dates, st["room_budget"])
            if not p: continue
            opts.append({"id": f"{prop}|{meal}", "property": prop, "location": loc, "supplier": sup, "meal": meal,
                         "total": r2(p["total"]), "per_night": r2(p["total"] / seg["nights"]), "per_person": r2(p["total"] / st["T"]),
                         "season": p["season"], "rates": p["rates"], "warn": p["warn"]})
        opts.sort(key=lambda o: o["total"])
        out[seg["key"]] = opts
    return out


# ---------------------------------------------------------------- tariffs
def _tzs(cfg, v): return float(v) / float(cfg.tzs_per_usd)


def tanapa_person(age, nat, d, cfg):
    if age < 5: return 0.0
    adult = age >= 16
    low = (d.month == 3 and d.day >= 15) or d.month == 4 or (d.month == 5 and d.day <= 15)
    if nat == "ea": return _tzs(cfg, 10000 if adult else 2000)
    if nat == "resident": return (30 if low else 35) if adult else 10
    return (60 if low else 70) if adult else 20


def ncaa_person(age, nat, cfg):
    if age < 5: return 0.0
    adult = age >= 16
    if nat == "ea": return _tzs(cfg, 11800 if adult else 2360)
    if nat == "resident": return 35.40 if adult else 11.80
    return 70.80 if adult else 23.60


def _act_price(a, nat, child, cfg):
    if nat == "ea":
        v = a.child_ea_tzs if child else a.adult_ea_tzs
        if v is None and child: v = a.adult_ea_tzs
        if v is not None: return _tzs(cfg, v)
    if nat == "resident":
        v = a.child_res if child else a.adult_res
        if v is None and child: v = a.adult_res
        if v is not None: return float(v)
    v = a.child_nonres if child else a.adult_nonres
    return float(v if v is not None else a.adult_nonres)


def activity_cost(a, st, cfg, veh, times=1):
    nat, ages = st["nationality"], st["ages"]
    adults = sum(1 for x in ages if x >= 16 and x >= a.min_age)
    kids = sum(1 for x in ages if 5 <= x < 16 and x >= a.min_age)
    if a.unit == "pp":
        base = adults * _act_price(a, nat, False, cfg) + kids * _act_price(a, nat, True, cfg)
        detail = f"{adults + kids} guests eligible"
    elif a.unit == "pv":
        base = veh * _act_price(a, nat, False, cfg)
        detail = f"{veh} vehicle(s)"
    else:
        base = _act_price(a, nat, False, cfg)
        detail = "per group"
    if a.kind == "crater":
        entry = sum(ncaa_person(x, nat, cfg) for x in ages)
        base += entry + veh * _tzs(cfg, cfg.ncaa_vehicle_tzs)
        detail += " + NCAA entry and vehicle permit"
    return base * times, detail + (f" x {times}" if times > 1 else "")


# ---------------------------------------------------------------- quote
def build_quote(st, options=None):
    cfg = PricingConfig.get()
    T, veh, N = st["T"], math.ceil(st["T"] / cfg.pax_per_vehicle), st["nights"]
    options = options if options is not None else find_options(st)
    lines, warns, chosen = [], [], {}
    def add(cat, label, amount, detail="", key=None):
        lines.append({"cat": cat, "label": label, "amount": r2(amount), "detail": detail, "key": key})

    tanapa_nights, ncaa_nights, missing = [], [], []
    for seg in st["plan"]:
        if seg["key"] == "dar":
            add("stay", f"{cfg.dar_hotel_name}, {seg['nights']} night(s), half board", float(cfg.dar_hotel_pp_night) * T * seg["nights"],
                f"{T} guests x ${float(cfg.dar_hotel_pp_night):,.0f} (placeholder rate)")
            chosen["dar"] = {"property": cfg.dar_hotel_name, "meal": "HB", "location": "Dar es Salaam"}
            continue
        sel = st["selection"].get(seg["key"])
        opt = next((o for o in options.get(seg["key"], []) if o["id"] == sel), None)
        chosen[seg["key"]] = opt
        if opt:
            add("stay", f"{opt['property']}, {seg['nights']} night(s), {opt['meal']}", opt["total"], "; ".join(opt["rates"]))
            warns += [f"{opt['property']}: {w}." for w in opt["warn"]]
        else:
            missing.append(seg["label"])
        loc = (opt["location"] if opt else ("Serengeti" if seg["key"] == "serengeti" else "Karatu")).lower()
        for i in range(seg["nights"]):
            d = st["start"] + datetime.timedelta(days=seg["offset"] + i)
            if seg["key"] == "serengeti" and "ndutu" in loc: ncaa_nights.append(d)
            elif seg["key"] == "serengeti": tanapa_nights.append(d)
            elif "ngorongoro" in loc: ncaa_nights.append(d)

    tan_base = 0.0
    if tanapa_nights:
        fee = sum(tanapa_person(a, st["nationality"], d, cfg) for d in tanapa_nights for a in st["ages"])
        add("parks", "TANAPA Serengeti conservation fees", fee, f"{len(tanapa_nights)} night(s) x {T} guests, season-based")
        vf = float(cfg.tanapa_vehicle_usd) * veh * len(tanapa_nights)
        add("parks", "TANAPA vehicle entry", vf, f"{veh} vehicle(s) x {len(tanapa_nights)} day(s)")
        tan_base += fee + vf
    if ncaa_nights:
        fee = sum(ncaa_person(a, st["nationality"], cfg) for _ in ncaa_nights for a in st["ages"])
        add("parks", "NCAA entry permits (Ndutu / Ngorongoro)", fee, f"{len(ncaa_nights)} night(s) x {T} guests, VAT included")
        add("parks", "NCAA vehicle permit", _tzs(cfg, cfg.ncaa_vehicle_tzs) * veh * len(ncaa_nights), f"{veh} vehicle(s) x {len(ncaa_nights)} day(s)")

    acts = {a.key: a for a in Activity.objects.filter(active=True)}
    for k, times in st["activities"].items():
        a = acts.get(k)
        if not a: continue
        amt, det = activity_cost(a, st, cfg, veh, times)
        add("activities", a.name, amt, det, key=k)
        if a.region == "ngorongoro" and not any(x["key"] == "karatu" for x in st["plan"]):
            warns.append(f"{a.name}: a trip this short has no night in Karatu/Ngorongoro, so this activity is not on the route. Add days or remove it.")
        if a.authority == "TANAPA": tan_base += amt
    if tan_base:
        add("parks", f"VAT {float(cfg.tanapa_vat_pct):g}% on TANAPA fees", tan_base * float(cfg.tanapa_vat_pct) / 100, "TANAPA tariff is VAT-exclusive")

    s_n = next((s["nights"] for s in st["plan"] if s["key"] == "serengeti"), 0)
    has_dar = any(s["key"] == "dar" for s in st["plan"])
    vdays = N - (1 if has_dar else 0) + 1
    add("transport", f"4x4 Land Cruiser with driver-guide, {veh} vehicle(s)", float(cfg.vehicle_per_day_usd) * veh * vdays, f"{vdays} day(s) (placeholder rate)")
    add("transport", "Airport transfers", float(cfg.transfers_per_group), "Placeholder")
    if s_n: add("flights", "Flight Dar es Salaam to Serengeti/Ndutu", float(cfg.flight_dar_serengeti_pp) * T, f"{T} guests (placeholder fare)")
    if has_dar: add("flights", "Flight Arusha to Dar es Salaam", float(cfg.flight_arusha_dar_pp) * T, f"{T} guests (placeholder fare)")
    if st["nationality"] != "ea": add("other", "Tanzania visa", float(cfg.visa_pp) * T, f"{T} guests")
    add("other", "Mandatory travel insurance", float(cfg.insurance_pp) * T, f"{T} guests (placeholder)")

    sub = sum(l["amount"] for l in lines)
    margin = sub * float(cfg.margin_pct) / 100
    total = sub + margin
    cats = defaultdict(float)
    for l in lines: cats[l["cat"]] += l["amount"]
    if margin: cats["margin"] = margin
    b = st["budget"]
    s0 = st["start"]
    if s0 and s0.year not in (2026, 2027): warns.append("The rate sheet covers 2026-2027; rates for this year may differ.")
    cost_each = {}
    for k, a in acts.items():
        amt, _ = activity_cost(a, st, cfg, veh, 1)
        cost_each[k] = r2(amt)
    return {"lines": lines, "cats": {k: r2(v) for k, v in cats.items()}, "subtotal": r2(sub), "margin": r2(margin), "total": r2(total),
            "per_person": r2(total / T), "budget": b, "remaining": r2(b - total) if b else None, "over": bool(b and total > b + 0.005),
            "complete": not missing, "missing": missing, "warnings": warns, "activity_costs": cost_each, "vehicles": veh,
            "tips": r2(float(cfg.tips_pp_day) * T * st["days"]), "chosen": chosen, "season": season_name(st["start"]) if st["start"] else ""}


def fit_budget(st):
    options = find_options(st)
    sel = {k: v[0]["id"] for k, v in options.items() if v}
    st = dict(st, selection=sel, activities=dict(st["activities"]))
    q = build_quote(st, options)
    removed = []
    while st["budget"] and q["over"] and st["activities"]:
        worst = max((l for l in q["lines"] if l["cat"] == "activities"), key=lambda l: l["amount"], default=None)
        if not worst: break
        st["activities"].pop(worst["key"], None)
        removed.append(worst["label"])
        q = build_quote(st, options)
    return {"selection": sel, "activities": st["activities"], "removed": removed, "quote": q}
