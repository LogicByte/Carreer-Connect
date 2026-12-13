from django.urls import path

from . import views

app_name = "articles"

urlpatterns = [
    path("", views.article_list_view, name="article_list"),
    path("create/", views.article_create_view, name="article_create"),
    path("<slug:slug>/edit/", views.article_edit_view, name="article_edit"),
    path("<slug:slug>/", views.article_detail_view, name="article_detail"),
    path("<slug:slug>/bookmark/", views.bookmark_view, name="bookmark"),
]
