from django.conf import settings
from django.core.management.base import BaseCommand
from openpyxl import load_workbook
from planner.models import RateRow, Activity, PricingConfig
from planner.activities_seed import ACTIVITIES
from planner.seasons import parse_ranges, label_of


class Command(BaseCommand):
    help = "Load the B2B rate sheet, the TANAPA/NCAA activities and default pricing settings."

    def add_arguments(self, p):
        p.add_argument("--reset-activities", action="store_true", help="Overwrite activity prices you edited in admin")

    def handle(self, *a, **o):
        ws = load_workbook(settings.RATE_FILE, read_only=True, data_only=True)["Rates"]
        RateRow.objects.all().delete()
        rows, flagged, unusable = [], 0, 0
        for i, r in enumerate(ws.iter_rows(values_only=True)):
            if i == 0 or r[8] is None:
                continue
            sup, prop, loc, val, season, occ, meal, basis, rate, page, review = (list(r) + [None] * 11)[:11]
            is_flag = bool(review)
            readable = bool(parse_ranges(str(season))) or label_of(str(season)) != "other" or "contracted" in str(season)
            active = (not is_flag) and readable
            flagged += is_flag
            unusable += (not is_flag) and not readable
            rows.append(RateRow(supplier=sup, property=prop, location=loc, validity=val or "", season=str(season), occupancy=str(occ),
                                meal=str(meal), basis=str(basis), rate=rate, source_page=page, flagged=is_flag, active=active))
        RateRow.objects.bulk_create(rows)
        self.stdout.write(f"Rates: {len(rows)} rows loaded, {flagged} flagged rows hidden, {unusable} unreadable-season rows hidden.")
        for n, t in enumerate(ACTIVITIES):
            key, name, auth, reg, unit, kind, an, cn, ar, cr, ae, ce, minage, note = t
            vals = dict(name=name, authority=auth, region=reg, unit=unit, kind=kind, adult_nonres=an, child_nonres=cn, adult_res=ar,
                        child_res=cr, adult_ea_tzs=ae, child_ea_tzs=ce, min_age=minage, note=note, sort=n)
            if o["reset_activities"]:
                Activity.objects.update_or_create(key=key, defaults=vals)
            else:
                Activity.objects.get_or_create(key=key, defaults=vals)
        PricingConfig.get()
        self.stdout.write(f"Activities: {Activity.objects.count()} available. Pricing settings ready (edit them in /admin).")
