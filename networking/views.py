from pathlib import Path

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from PIL import Image, UnidentifiedImageError

from .forms import CommentForm, PostForm
from .models import Comment, Follow, Like, Post, PostImage

MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_IMAGES_PER_POST = 4
ALLOWED_IMAGE_EXTENSIONS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
}


def _validate_images(images):
    if len(images) > MAX_IMAGES_PER_POST:
        return "You can attach up to four images to a post."

    for uploaded_image in images:
        if uploaded_image.size > MAX_IMAGE_SIZE:
            return "Each image must be 5 MB or smaller."

        expected_format = ALLOWED_IMAGE_EXTENSIONS.get(
            Path(uploaded_image.name).suffix.lower()
        )
        if expected_format is None:
            return "Only JPEG, PNG, and WebP images are allowed."

        try:
            with Image.open(uploaded_image) as image:
                actual_format = image.format
                image.verify()
        except (
            Image.DecompressionBombError,
            OSError,
            UnidentifiedImageError,
            ValueError,
        ):
            return "One of the uploaded files is not a valid image."
        finally:
            uploaded_image.seek(0)

        if actual_format != expected_format:
            return "The image file extension does not match its contents."

    return None


@login_required
def feed_view(request):
    following_ids = list(
        Follow.objects.filter(follower=request.user).values_list(
            "followed_id", flat=True
        )
    )
    posts = (
        Post.objects.visible_to(request.user)
        .filter(
            Q(author_id=request.user.pk)
            | Q(
                author_id__in=following_ids,
                visibility=Post.Visibility.PUBLIC,
            )
        )
        .select_related("author")
        .annotate(
            like_count=Count("like", distinct=True),
            comment_count=Count("comment", distinct=True),
            liked_by_user=Exists(
                Like.objects.filter(post_id=OuterRef("pk"), user=request.user)
            ),
        )
        .prefetch_related(
            "images",
            Prefetch(
                "comment_set",
                queryset=Comment.objects.select_related("author")
                .order_by("-created_at", "-pk")[:3],
                to_attr="recent_comments",
            ),
        )
        .order_by("-created_at", "-pk")
    )
    page_obj = Paginator(posts, 20).get_page(request.GET.get("page"))

    User = get_user_model()
    excluded_user_ids = [request.user.pk, *following_ids]
    people_to_follow = (
        User.objects.filter(is_active=True)
        .exclude(pk__in=excluded_user_ids)
        .order_by("?")[:3]
    )

    return render(
        request,
        "networking/feed.html",
        {
            "page_obj": page_obj,
            "comment_form": CommentForm(),
            "people_to_follow": people_to_follow,
        },
    )


@login_required
def post_create_view(request):
    form = PostForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST":
        uploaded_images = request.FILES.getlist("images")
        image_error = _validate_images(uploaded_images)
        if image_error:
            form.add_error(None, image_error)

        if form.is_valid():
            if not form.cleaned_data["body"].strip() and not uploaded_images:
                form.add_error("body", "Write a post or attach at least one image.")
            else:
                with transaction.atomic():
                    post = form.save(commit=False)
                    post.author = request.user
                    post.save()
                    for order, uploaded_image in enumerate(uploaded_images):
                        PostImage.objects.create(
                            post=post,
                            image=uploaded_image,
                            order=order,
                        )
                messages.success(request, "Your post has been published.")
                return redirect("networking:feed")

        messages.error(request, "Please correct the errors below and try again.")

    return render(request, "networking/post_create.html", {"form": form})


@require_POST
@login_required
def post_delete_view(request, post_id):
    deleted_count = Post.objects.filter(
        pk=post_id,
        author=request.user,
        status=Post.Status.ACTIVE,
    ).update(status=Post.Status.DELETED)
    if not deleted_count:
        get_object_or_404(Post, pk=post_id, author=request.user)
        messages.info(request, "This post has already been deleted.")
    else:
        messages.success(request, "Your post has been deleted.")
    return redirect("accounts:profile", username=request.user.email)


@require_POST
@login_required
def like_view(request, post_id):
    post = get_object_or_404(Post.objects.visible_to(request.user), pk=post_id)
    like, created = Like.objects.get_or_create(user=request.user, post=post)
    if request.headers.get("Accept") == "application/json":
        if not created:
            like.delete()
        return JsonResponse(
            {
                "liked": created,
                "like_count": Like.objects.filter(post=post).count(),
            }
        )

    if created:
        messages.success(request, "Post liked.")
    else:
        like.delete()
        messages.success(request, "Like removed.")
    return redirect("networking:feed")


@require_POST
@login_required
def comment_view(request, post_id):
    post = get_object_or_404(Post.objects.visible_to(request.user), pk=post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
        messages.success(request, "Your comment has been added.")
    else:
        messages.error(request, "Enter a comment of 1,000 characters or fewer.")
    return redirect("networking:feed")


@require_POST
@login_required
def follow_view(request, user_id):
    User = get_user_model()
    followed = get_object_or_404(User, pk=user_id)
    if followed.pk == request.user.pk:
        messages.error(request, "You cannot follow your own account.")
        return redirect("networking:feed")

    follow, created = Follow.objects.get_or_create(
        follower=request.user,
        followed=followed,
    )
    if created:
        messages.success(request, f"You are now following {followed}.")
    else:
        follow.delete()
        messages.success(request, f"You unfollowed {followed}.")
    return redirect("networking:feed")
