from django.urls import path

from . import views

app_name = "recruitment"

urlpatterns = [
    path("", views.job_list_view, name="job_list"),
    path("companies/", views.company_directory_view, name="company_directory"),
    path(
        "companies/<slug:slug>/request/",
        views.company_membership_request_view,
        name="company_membership_request",
    ),
    path("c/create/", views.company_create_view, name="company_create"),
    path(
        "c/<slug:slug>/members/<int:membership_id>/",
        views.company_membership_action_view,
        name="company_membership_action",
    ),
    path(
        "c/<slug:slug>/jobs/create/",
        views.job_create_view,
        name="job_create",
    ),
    path(
        "c/<slug:slug>/jobs/",
        views.employer_job_list_view,
        name="employer_job_list",
    ),
    path(
        "c/<slug:slug>/jobs/<int:job_id>/edit/",
        views.job_edit_view,
        name="job_edit",
    ),
    path(
        "c/<slug:slug>/jobs/<int:job_id>/close/",
        views.job_close_view,
        name="job_close",
    ),
    path(
        "c/<slug:slug>/applications/<int:pk>/",
        views.application_detail_view,
        name="application_detail",
    ),
    path("<int:job_id>/", views.job_detail_view, name="job_detail"),
    path("<int:job_id>/apply/", views.apply_view, name="apply"),
]
