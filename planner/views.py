import json
from django.conf import settings
from django.http import JsonResponse, HttpResponse, Http404
from django.shortcuts import render, get_object_or_404
from django.template.loader import render_to_string
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from .engine import parse_state, find_options, build_quote, fit_budget, SEG_LABEL
from .itinerary import build_itinerary
from .models import Activity, TripRequest
from .pdfgen import make_pdf


def _body(request):
    try: return json.loads(request.body or "{}")
    except ValueError: return {}


@ensure_csrf_cookie
def index(request):
    groups = {"Serengeti National Park (TANAPA)": [], "Ngorongoro Conservation Area (NCAA)": []}
    for a in Activity.objects.filter(active=True):
        groups["Serengeti National Park (TANAPA)" if a.authority == "TANAPA" else "Ngorongoro Conservation Area (NCAA)"].append(a)
    return render(request, "planner/index.html", {"brand": settings.BRAND_NAME, "groups": groups})


@require_POST
def api_stays(request):
    st, errs = parse_state(_body(request))
    if errs: return JsonResponse({"errors": errs}, status=400)
    opts = find_options(st)
    plan = [dict(p, options=opts.get(p["key"], [])) for p in st["plan"]]
    return JsonResponse({"plan": plan, "travellers": st["T"]})


@require_POST
def api_quote(request):
    st, errs = parse_state(_body(request))
    if errs: return JsonResponse({"errors": errs}, status=400)
    return JsonResponse(build_quote(st))


@require_POST
def api_fit(request):
    st, errs = parse_state(_body(request))
    if errs: return JsonResponse({"errors": errs}, status=400)
    if not st["budget"]: return JsonResponse({"errors": ["Enter a total trip budget first."]}, status=400)
    return JsonResponse(fit_budget(st))


@require_POST
def api_generate(request):
    data = _body(request)
    st, errs = parse_state(data)
    if errs: return JsonResponse({"errors": errs}, status=400)
    q = build_quote(st)
    if not q["complete"]:
        return JsonResponse({"errors": ["Choose a property for: " + ", ".join(q["missing"]) + "."]}, status=400)
    it = build_itinerary(st, q)
    trip = TripRequest.objects.create(name=st["name"], email=st["email"], phone=st["phone"], start_date=st["start"], days=st["days"], travellers=st["T"],
                                      budget=st["budget"], total=q["total"], payload=data, quote=q, itinerary=it)
    html = render_to_string("planner/_itinerary.html", {"it": it, "trip": trip, "q": q, "staff": request.user.is_staff}, request=request)
    return JsonResponse({"id": trip.pk, "html": html, "pdf": f"/itinerary/{trip.pk}/pdf/", "page": f"/itinerary/{trip.pk}/"})


def itinerary_page(request, pk):
    trip = get_object_or_404(TripRequest, pk=pk)
    return render(request, "planner/itinerary_page.html", {"it": trip.itinerary, "trip": trip, "q": trip.quote, "staff": request.user.is_staff, "brand": settings.BRAND_NAME})


def itinerary_pdf(request, pk):
    trip = get_object_or_404(TripRequest, pk=pk)
    op = trip.quote if request.user.is_staff and request.GET.get("view") == "operator" else None
    pdf = make_pdf(trip.itinerary, settings.BRAND_NAME, op)
    r = HttpResponse(pdf, content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="itinerary-{pk}.pdf"'
    return r
