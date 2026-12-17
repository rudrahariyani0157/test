"""Turns a trip request + quote into a day-by-day itinerary in the style of the Nile Safaris proposals."""
from .models import Activity, PricingConfig
from .engine import make_plan

PHASES = [("DEC–JAN", "Herds move south", (12, 1)), ("JAN–MAR", "Calving on southern plains", (2, 3)),
          ("APR–MAY", "Herds begin moving north", (4, 5)), ("JUN–OCT", "Western & northern ranges", (6, 7, 8, 9, 10)),
          ("NOV", "Herds return south", (11,))]


def meals_text(meal, first=False, last=False):
    if last: return "Breakfast, subject to departure time"
    m = {"FB": "Breakfast, lunch and dinner", "HB": "Breakfast and dinner", "BB": "Breakfast",
         "All Inclusive": "All meals and selected drinks"}.get(meal, "As per plan")
    if first and meal in ("FB", "All Inclusive"): return "Lunch and dinner"
    return m


def build_itinerary(st, q):
    cfg = PricingConfig.get()
    N, D, plan = st["nights"], st["days"], st["plan"]
    seg = {p["key"]: p for p in plan}
    s, k = seg.get("serengeti", {}).get("nights", 0), seg.get("karatu", {}).get("nights", 0)
    has_dar = "dar" in seg
    ch = q["chosen"]
    month = st["start"].month
    calving = month in (1, 2, 3)

    def night_prop(i):  # i = 0-based night
        for p in plan:
            if p["offset"] <= i < p["offset"] + p["nights"]:
                o = ch.get(p["key"])
                return (o["property"], o["meal"], o["location"]) if o else (f"Accommodation in {p['label']} (to be selected)", "FB", p["label"])
        return None

    ndutu = any("ndutu" in (ch.get("serengeti") or {}).get("location", "").lower() for _ in [0]) or any(
        "ndutu" in (ch.get("serengeti") or {}).get("property", "").lower() for _ in [0])
    area = "Ndutu" if ndutu else "Serengeti"

    # place activities on days
    acts = {a.key: a for a in Activity.objects.filter(key__in=st["activities"].keys())}
    per_day = {j: [] for j in range(1, D + 1)}
    s_days = list(range(2, s + 1)) or [1]
    n_i = 0
    for key, times in st["activities"].items():
        a = acts.get(key)
        if not a: continue
        for t in range(times):
            if a.region == "serengeti":
                day = s_days[(n_i) % len(s_days)]
            elif a.region == "ngorongoro":
                day = s + 1 if k else D
            else:
                day = 2 if D > 2 else 1
            per_day[day].append(a.name)
            n_i += 1

    days = []
    for j in range(1, D + 1):
        stay = night_prop(j - 1) if j <= N else None
        pname, meal, loc = stay if stay else (None, None, None)
        extra = per_day[j]
        if j == 1:
            title = f"{st['origin']} – Dar es Salaam – {area}"
            body = (f"Arrive in Dar es Salaam from {st['origin']}. After immigration and baggage formalities, meet your representative and connect to your "
                    f"scheduled light-aircraft flight to the {area} area. On landing, meet your safari team and transfer to your camp, with a game drive en route "
                    f"if time allows. Settle in, enjoy sundowners and dinner at camp.")
        elif j <= s:
            if calving and area == "Ndutu":
                title = "Ndutu – the calving plains"
                body = ("A full day exploring the Ndutu plains and the southern Serengeti. Spend time with wildebeest mothers and newborn calves, zebra, gazelle and the "
                        "predators that follow the herds. Your driver-guide adapts the route to the latest sightings. A packed lunch is enjoyed in the field.")
            else:
                title = "Serengeti – full-day game drive"
                body = ("A full day of game viewing across the Serengeti plains, rivers and kopjes. Your driver-guide follows the best sightings of the day, from big cats "
                        "to the herds of the migration, with a packed lunch in the field.")
        elif k and j == s + 1:
            title = f"{area} – Ngorongoro Highlands – Karatu"
            body = (f"After breakfast, leave {area} by private 4x4 for the Ngorongoro highlands. The road climbs from open plains to the greener highlands, with game viewing "
                    "where permitted. Arrive at your lodge, check in and enjoy dinner and a restful night.")
        elif k and j <= s + k:
            title = "Ngorongoro – a day in the highlands"
            body = "A relaxed day around Ngorongoro and Karatu. Your guide will shape the day around your chosen activities."
        elif has_dar and j == N:
            title = "Karatu – Arusha – Dar es Salaam"
            body = ("After breakfast, transfer by road to Arusha Airport for your scheduled flight to Dar es Salaam. On arrival, meet your representative and transfer to "
                    f"{cfg.dar_hotel_name}. Check in and enjoy dinner at the hotel; the evening is at leisure.")
        elif j == D and has_dar:
            title = "Dar es Salaam – Departure"
            body = "After breakfast, check out and transfer to Julius Nyerere International Airport for your onward flight. Your safari concludes with memories of the Great Migration."
        elif j == D and k:
            title = "Karatu – Arusha – Departure"
            body = "After breakfast, check out and transfer by road to Arusha Airport or Kilimanjaro International Airport for your onward journey."
        else:
            title = f"{area} – Departure"
            body = f"After breakfast, a final game drive on the way to the {area} airstrip for your scheduled flight onward."
        if extra:
            body += " Included activity: " + "; ".join(extra) + "."
        if j == s + 1 and k and "ncaa-crater" in st["activities"]:
            body += " Your Ngorongoro Crater descent can be combined with this transfer day."
        days.append({"n": j, "title": title, "body": body,
                     "meals": meals_text(meal, first=(j == 1), last=(j == D)) if stay else meals_text("BB", last=True),
                     "overnight": f"{pname}" if pname else "Tour concludes"})
        if has_dar and j == N:
            days[-1]["meals"] = "Breakfast and dinner"

    incl = []
    for p in plan:
        o = ch.get(p["key"])
        if o: incl.append(f"{p['nights']} night(s) at {o['property']} ({o['location']}), meal plan {o['meal']}")
    incl += ["Park fees for the itinerary as costed (TANAPA / NCAA tariffs)", f"4x4 Land Cruiser with pop-up roof and driver-guide ({q['vehicles']} vehicle(s))",
             "Airport transfers as specified"]
    if "serengeti" in seg: incl.append("Scheduled flight Dar es Salaam to the Serengeti / Ndutu area")
    if has_dar: incl.append("Scheduled flight Arusha to Dar es Salaam")
    if st["nationality"] != "ea": incl.append("Tanzania visa")
    incl.append("Mandatory travel insurance")
    incl += [f"Activity: {a.name}" for a in acts.values()]
    excl = [f"Tips: USD {float(cfg.tips_pp_day):g} per person per day", "Alcoholic drinks and personal expenses", "International flights unless quoted separately",
            "Optional activities not listed above"]
    phase = next((p for p in PHASES if month in p[2]), None)
    return {"title": "Ndutu Calving Season Safari" if (calving and ndutu) else "Serengeti & Ngorongoro Safari", "days": days, "inclusions": incl, "exclusions": excl,
            "price_pp": q["per_person"], "total": q["total"], "travellers": st["T"], "duration": f"{N} Nights / {D} Days",
            "start": st["start"].strftime("%d %b %Y"), "season": q["season"], "route": " → ".join(p["label"] for p in plan),
            "phases": [{"when": w, "what": t, "now": (w == (phase[0] if phase else None))} for w, t, _ in PHASES],
            "calving_note": "Calving generally takes place from January to March, often peaking in February. Herd positions vary with rainfall, so sightings cannot be guaranteed on specific dates." if calving else
                            "The migration is a rainfall-led cycle. Wildlife sightings are natural events and cannot be guaranteed.",
            "notes": ["Flight timings and routing are subject to airline schedules and operational confirmation.",
                      "Park fees follow the TANAPA and NCAA tariffs supplied; nights inside NCAA (Ndutu / Ngorongoro) and TANAPA are charged once per night.",
                      "Accommodation rates are B2B partner rates and are subject to availability and written reconfirmation."] + q["warnings"],
            "name": st["name"], "guests": f"{st['adults']} adult(s)" + (f", {len(st['kids'])} child(ren)" if st["kids"] else "")}
