from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .forms import ArticleForm
from .models import Article, ArticleTag, Bookmark


def article_list_view(request):
    articles = (
        Article.objects.filter(status=Article.Status.PUBLISHED)
        .select_related("author", "category")
        .prefetch_related("tags")
        .order_by("-published_at", "-pk")
    )
    page_obj = Paginator(articles, 9).get_page(request.GET.get("page"))
    return render(request, "articles/article_list.html", {"page_obj": page_obj})


def article_detail_view(request, slug):
    article = get_object_or_404(
        Article.objects.visible_to(request.user)
        .select_related("author", "category")
        .prefetch_related("tags"),
        slug=slug,
    )
    is_bookmarked = (
        request.user.is_authenticated
        and Bookmark.objects.filter(user=request.user, article=article).exists()
    )
    return render(
        request,
        "articles/article_detail.html",
        {"article": article, "is_bookmarked": is_bookmarked},
    )


def _unique_article_slug(title):
    base_slug = slugify(title) or "article"
    slug = base_slug
    suffix = 2
    while Article.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    return slug


@login_required
@transaction.atomic
def article_create_view(request):
    form = ArticleForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        article = form.save(commit=False)
        article.author = request.user
        article.slug = _unique_article_slug(article.title)
        if article.status == Article.Status.PUBLISHED:
            article.published_at = timezone.now()
        article.save()
        for tag in form.cleaned_data["tags"]:
            ArticleTag.objects.create(article=article, tag=tag)

        messages.success(
            request,
            "Your article has been published."
            if article.status == Article.Status.PUBLISHED
            else "Your draft has been saved.",
        )
        return redirect("articles:article_detail", slug=article.slug)

    if request.method == "POST":
        messages.error(request, "Please correct the errors below and try again.")

    return render(request, "articles/article_form.html", {"form": form})


@login_required
@transaction.atomic
def article_edit_view(request, slug):
    article = get_object_or_404(
        Article.objects.filter(
            author=request.user,
            status__in=(
                Article.Status.DRAFT,
                Article.Status.PUBLISHED,
                Article.Status.UNPUBLISHED,
            ),
        ),
        slug=slug,
    )
    form = ArticleForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=article,
    )
    if article.status == Article.Status.UNPUBLISHED:
        form.fields["status"].choices = [
            *form.fields["status"].choices,
            (Article.Status.UNPUBLISHED, Article.Status.UNPUBLISHED.label),
        ]
    if request.method == "POST" and form.is_valid():
        article = form.save(commit=False)
        if article.status == Article.Status.PUBLISHED:
            if article.published_at is None:
                article.published_at = timezone.now()
        else:
            article.published_at = None
        article.save()

        selected_tags = form.cleaned_data["tags"]
        ArticleTag.objects.filter(article=article).exclude(
            tag__in=selected_tags
        ).delete()
        for tag in selected_tags:
            ArticleTag.objects.get_or_create(article=article, tag=tag)

        messages.success(
            request,
            "Your article has been updated."
            if article.status == Article.Status.PUBLISHED
            else "Your changes have been saved.",
        )
        return redirect("articles:article_detail", slug=article.slug)

    if request.method == "POST":
        messages.error(request, "Please correct the errors below and try again.")

    return render(
        request,
        "articles/article_form.html",
        {"form": form, "article": article},
    )


@require_POST
@login_required
def bookmark_view(request, slug):
    article = get_object_or_404(
        Article,
        slug=slug,
        status=Article.Status.PUBLISHED,
    )
    bookmark, created = Bookmark.objects.get_or_create(
        user=request.user,
        article=article,
    )
    if created:
        messages.success(request, "Article added to your bookmarks.")
    else:
        bookmark.delete()
        messages.success(request, "Article removed from your bookmarks.")
    return redirect("articles:article_detail", slug=article.slug)
