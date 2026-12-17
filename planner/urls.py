from django.urls import path
from . import views
urlpatterns = [
    path("", views.index, name="index"),
    path("api/stays/", views.api_stays),
    path("api/quote/", views.api_quote),
    path("api/fit/", views.api_fit),
    path("api/generate/", views.api_generate),
    path("itinerary/<int:pk>/", views.itinerary_page, name="itinerary"),
    path("itinerary/<int:pk>/pdf/", views.itinerary_pdf, name="itinerary_pdf"),
]
