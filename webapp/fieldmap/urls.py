from django.urls import path

from . import views

urlpatterns = [
    path("", views.map_view, name="map"),
    path("unlabelled/", views.unlabelled_view, name="unlabelled"),
    path("overview/", views.overview_view, name="overview"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("about/", views.about_view, name="about"),
    path("method/", views.method_view, name="method"),
    path("api/runs/", views.runs_api, name="runs"),
    path("api/<slug:run_id>/chips.geojson", views.chips_geojson, name="chips-geojson"),
    path("api/<slug:run_id>/chips/<str:file_id>/", views.chip_detail, name="chip-detail"),
    path("api/<slug:run_id>/chips/<str:file_id>/<str:layer_name>", views.chip_layer, name="chip-layer"),
]
