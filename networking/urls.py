from django.urls import path

from . import views

app_name = "networking"

urlpatterns = [
    path("", views.feed_view, name="feed"),
    path("posts/create/", views.post_create_view, name="post_create"),
    path("posts/<int:post_id>/delete/", views.post_delete_view, name="post_delete"),
    path("posts/<int:post_id>/like/", views.like_view, name="like"),
    path("posts/<int:post_id>/comment/", views.comment_view, name="comment"),
    path("users/<int:user_id>/follow/", views.follow_view, name="follow"),
]
