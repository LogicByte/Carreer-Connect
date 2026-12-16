from django.contrib.auth import get_user_model
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from articles.models import Article, Bookmark
from networking.models import Follow, Post

from .forms import (
    CustomUserCreationForm,
    EmailAuthenticationForm,
    UserEmailForm,
    UserProfileForm,
)
from .models import User, UserProfile


def register_view(request):
    if request.user.is_authenticated:
        return redirect("/")

    form = CustomUserCreationForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request, "Your CareerConnect account is ready. You can now sign in."
        )
        return redirect("accounts:login")

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("/")

    form = EmailAuthenticationForm(
        request,
        data=request.POST if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if user.account_status != User.AccountStatus.ACTIVE:
            form.add_error(
                None,
                "This account is currently unavailable. Please contact support.",
            )
        else:
            auth_login(request, user)
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("/")

    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": request.POST.get("next") or request.GET.get("next", "")},
    )


def profile_view(request, username):
    profile_user = get_object_or_404(User, email__iexact=username)
    profile, _ = UserProfile.objects.get_or_create(user=profile_user)
    followers_count = Follow.objects.filter(followed=profile_user).count()
    following_count = Follow.objects.filter(follower=profile_user).count()
    saved_articles_count = 0
    if request.user.is_authenticated and request.user.pk == profile_user.pk:
        saved_articles_count = Bookmark.objects.filter(
            user=profile_user,
            article__status=Article.Status.PUBLISHED,
        ).count()

    posts = (
        Post.objects.filter(
            author=profile_user,
            status=Post.Status.ACTIVE,
            visibility=Post.Visibility.PUBLIC,
        )
        .select_related("author")
        .annotate(
            like_count=Count("like", distinct=True),
            comment_count=Count("comment", distinct=True),
        )
        .prefetch_related("images")
        .order_by("-created_at", "-pk")[:10]
    )
    articles = Article.objects.filter(author=profile_user)
    if request.user != profile_user:
        articles = articles.filter(status=Article.Status.PUBLISHED)
    articles = (
        articles.select_related("category")
        .prefetch_related("tags")
        .order_by("-published_at", "-pk")
    )
    return render(
        request,
        "accounts/profile.html",
        {
            "profile_user": profile_user,
            "profile": profile,
            "posts": posts,
            "followers_count": followers_count,
            "following_count": following_count,
            "saved_articles_count": saved_articles_count,
            "articles": articles,
        },
    )


@login_required
@transaction.atomic
def edit_profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    email_form = UserEmailForm(
        request.POST if request.method == "POST" else None,
        instance=request.user,
    )
    profile_form = UserProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=profile,
    )

    if request.method == "POST" and email_form.is_valid() and profile_form.is_valid():
        email_form.save()
        profile_form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("accounts:profile", username=request.user.email)

    if request.method == "POST":
        messages.error(request, "Please correct the errors below and try again.")

    return render(
        request,
        "accounts/edit_profile.html",
        {
            "email_form": email_form,
            "profile_form": profile_form,
        },
    )
