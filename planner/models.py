from decimal import Decimal
from django.db import models


class RateRow(models.Model):
    """One row of the B2B rate sheet, stored exactly as it appears in the Excel file."""
    supplier = models.CharField(max_length=120)
    property = models.CharField(max_length=160, db_index=True)
    location = models.CharField(max_length=120)
    validity = models.CharField(max_length=80, blank=True)
    season = models.CharField(max_length=120)
    occupancy = models.CharField(max_length=60)
    meal = models.CharField(max_length=30)
    basis = models.CharField(max_length=40)
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    source_page = models.IntegerField(null=True, blank=True)
    flagged = models.BooleanField(default=False, help_text="Excel marked this row 'check against original PDF'.")
    active = models.BooleanField(default=True, help_text="Untick to hide this row from the planner. Flagged rows start unticked.")

    def __str__(self):
        return f"{self.property} | {self.season} | {self.occupancy} | {self.meal} | ${self.rate}"


class Activity(models.Model):
    UNITS = [("pp", "per person"), ("pv", "per vehicle"), ("pg", "per group")]
    key = models.SlugField(unique=True)
    name = models.CharField(max_length=160)
    authority = models.CharField(max_length=10, choices=[("TANAPA", "TANAPA"), ("NCAA", "NCAA")])
    region = models.CharField(max_length=20, default="any", help_text="serengeti, ngorongoro or any")
    unit = models.CharField(max_length=2, choices=UNITS, default="pp")
    kind = models.CharField(max_length=10, default="standard", help_text="'crater' adds NCAA entry + vehicle permit")
    adult_nonres = models.DecimalField(max_digits=10, decimal_places=2, help_text="USD, non-EA citizens (age 16+)")
    child_nonres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    adult_res = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="USD, expatriates / TZ residents")
    child_res = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    adult_ea_tzs = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True, help_text="TZS, East African citizens")
    child_ea_tzs = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True)
    min_age = models.IntegerField(default=5)
    note = models.CharField(max_length=240, blank=True)
    active = models.BooleanField(default=True)
    sort = models.IntegerField(default=0)

    class Meta:
        ordering = ["authority", "sort", "name"]
        verbose_name_plural = "activities"

    def __str__(self):
        return f"{self.authority} - {self.name}"


class PricingConfig(models.Model):
    """Costs that are NOT in the uploaded tariffs / rate sheet. All defaults are PLACEHOLDERS."""
    tzs_per_usd = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("2600"), help_text="Exchange rate for TZS tariffs")
    pax_per_vehicle = models.IntegerField(default=6)
    vehicle_per_day_usd = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("280"), help_text="PLACEHOLDER: 4x4 Land Cruiser + driver-guide + fuel, per vehicle per day")
    flight_dar_serengeti_pp = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("340"), help_text="PLACEHOLDER: Dar es Salaam to Serengeti/Ndutu, per person")
    flight_arusha_dar_pp = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("190"), help_text="PLACEHOLDER: Arusha to Dar es Salaam, per person")
    dar_hotel_name = models.CharField(max_length=120, default="Crowne Plaza Dar es Salaam by IHG")
    dar_hotel_pp_night = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("95"), help_text="PLACEHOLDER: per person per night, sharing, half board")
    transfers_per_group = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("60"), help_text="PLACEHOLDER: airport transfers, whole trip")
    visa_pp = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("50"), help_text="Not charged to EA citizens")
    insurance_pp = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("20"), help_text="PLACEHOLDER: mandatory insurance per person")
    tips_pp_day = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("20"), help_text="Shown as an exclusion, as in your itineraries")
    tanapa_vehicle_usd = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("150"), help_text="TANAPA vehicle entry, tare 2001-3000kg, commercial/foreign, per vehicle per day")
    ncaa_vehicle_tzs = models.DecimalField(max_digits=12, decimal_places=0, default=Decimal("41300"), help_text="NCAA motor vehicle permit, tare 2001-3000kg, local registered, per vehicle per day")
    tanapa_vat_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18"), help_text="TANAPA tariffs are VAT-exclusive. NCAA figures already include VAT.")
    margin_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"), help_text="Your margin, added on top of all costs")

    class Meta:
        verbose_name = "pricing settings"
        verbose_name_plural = "pricing settings"

    @classmethod
    def get(cls):
        return cls.objects.get_or_create(pk=1)[0]

    def __str__(self):
        return "Pricing settings"


class TripRequest(models.Model):
    created = models.DateTimeField(auto_now_add=True)
    name = models.CharField(max_length=120, blank=True)
    email = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=60, blank=True)
    start_date = models.DateField(null=True)
    days = models.IntegerField(default=0)
    travellers = models.IntegerField(default=0)
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payload = models.JSONField(default=dict)
    quote = models.JSONField(default=dict)
    itinerary = models.JSONField(default=dict)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"#{self.pk} {self.name or 'Traveller'} - {self.days}D"
