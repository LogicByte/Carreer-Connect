from django.urls import path

from . import views

app_name = "recruitment"

urlpatterns = [
    path("", views.job_list_view, name="job_list"),
    path("c/create/", views.company_create_view, name="company_create"),
    path(
        "c/<slug:slug>/jobs/",
        views.employer_job_list_view,
        name="employer_job_list",
    ),
    path(
        "c/<slug:slug>/applications/<int:pk>/",
        views.application_detail_view,
        name="application_detail",
    ),
    path("<int:job_id>/", views.job_detail_view, name="job_detail"),
    path("<int:job_id>/apply/", views.apply_view, name="apply"),
]
