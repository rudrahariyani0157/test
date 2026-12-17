from django.contrib import admin
from .models import RateRow, Activity, PricingConfig, TripRequest


@admin.register(RateRow)
class RateRowAdmin(admin.ModelAdmin):
    list_display = ("property", "location", "season", "occupancy", "meal", "basis", "rate", "flagged", "active")
    list_filter = ("active", "flagged", "meal", "location", "supplier")
    search_fields = ("property", "season")
    list_editable = ("active",)


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("name", "authority", "region", "unit", "adult_nonres", "child_nonres", "active")
    list_filter = ("authority", "region", "active")
    list_editable = ("active",)


@admin.register(PricingConfig)
class PricingConfigAdmin(admin.ModelAdmin):
    pass


@admin.register(TripRequest)
class TripRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "created", "name", "email", "phone", "start_date", "days", "travellers", "budget", "total")
    search_fields = ("name", "email", "phone")
    readonly_fields = ("payload", "quote", "itinerary")
