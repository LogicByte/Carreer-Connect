from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .forms import ArticleCommentForm, ArticleForm
from .models import Article, ArticleCategory, ArticleTag, Bookmark


def home_view(request):
    featured_articles = (
        Article.objects.filter(status=Article.Status.PUBLISHED)
        .annotate(comment_count=Count("comments"))
        .filter(comment_count__gt=2)
        .select_related("author", "category")
        .order_by("-comment_count", "-published_at", "-pk")[:6]
    )
    return render(
        request,
        "home.html",
        {"featured_articles": featured_articles},
    )


def article_list_view(request):
    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    articles = (
        Article.objects.filter(status=Article.Status.PUBLISHED)
        .select_related("author", "category")
        .prefetch_related("tags")
        .order_by("-published_at", "-pk")
    )
    if query:
        articles = (
            articles.filter(
                Q(title__icontains=query)
                | Q(excerpt__icontains=query)
                | Q(body__icontains=query)
                | Q(tags__name__icontains=query)
            )
            .distinct()
        )
    if category_slug:
        articles = articles.filter(category__slug=category_slug)
    page_obj = Paginator(articles, 9).get_page(request.GET.get("page"))
    return render(
        request,
        "articles/article_list.html",
        {
            "page_obj": page_obj,
            "query": query,
            "category_slug": category_slug,
            "categories": ArticleCategory.objects.order_by("name"),
        },
    )


@login_required
def bookmark_list_view(request):
    bookmarks = (
        Bookmark.objects.filter(
            user=request.user,
            article__status=Article.Status.PUBLISHED,
        )
        .select_related("article", "article__author", "article__category")
        .prefetch_related("article__tags")
    )
    page_obj = Paginator(bookmarks, 9).get_page(request.GET.get("page"))
    return render(request, "articles/bookmark_list.html", {"page_obj": page_obj})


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
    comments = article.comments.select_related("author")[:100]
    comment_count = article.comments.count()
    return render(
        request,
        "articles/article_detail.html",
        {
            "article": article,
            "is_bookmarked": is_bookmarked,
            "comments": comments,
            "comment_count": comment_count,
            "comment_form": ArticleCommentForm(),
        },
    )


@login_required
@transaction.atomic
def article_create_view(request):
    form = ArticleForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        article = form.save(commit=False)
        article.category = form.resolve_category()
        article.author = request.user
        if article.status == Article.Status.PUBLISHED:
            article.published_at = timezone.now()
        base = slugify(article.title) or 'article'
        suffix = 1
        while True:
            article.slug = base if suffix == 1 else f"{base}-{suffix}"
            try:
                with transaction.atomic():
                    article.save()
                break
            except IntegrityError:
                if not Article.objects.filter(slug=article.slug).exists():
                    raise
                suffix += 1
        for tag in form.resolve_tags():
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
    queryset = Article.objects.filter(author=request.user, status__in=(Article.Status.DRAFT, Article.Status.PUBLISHED, Article.Status.UNPUBLISHED))
    if request.method == 'POST':
        queryset = queryset.select_for_update()
    article = get_object_or_404(queryset, slug=slug)
    form = ArticleForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=article,
    )
    if request.method == 'POST' and str(article.version) != request.POST.get('version'):
        form.add_error(
            None,
            "This article changed while you were editing it. Reload and try again.",
        )
        return render(
            request,
            "articles/article_form.html",
            {
                "form": form,
                "article": article,
                "edit_version": request.POST.get("version", ""),
            },
            status=409,
        )
    if article.status == Article.Status.UNPUBLISHED:
        form.fields["status"].choices = [
            *form.fields["status"].choices,
            (Article.Status.UNPUBLISHED, Article.Status.UNPUBLISHED.label),
        ]
    if request.method == "POST" and form.is_valid():
        article = form.save(commit=False)
        article.category = form.resolve_category()
        if article.status == Article.Status.PUBLISHED:
            if article.published_at is None:
                article.published_at = timezone.now()
        else:
            article.published_at = None
        article.save()

        selected_tags = form.resolve_tags()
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
        {"form": form, "article": article, "edit_version": article.version},
    )


@require_POST
@login_required
@transaction.atomic
def article_delete_view(request, slug):
    article = get_object_or_404(
        Article.objects.select_for_update().filter(author=request.user),
        slug=slug,
    )
    expected_version = request.POST.get("version", "")
    if str(article.version) != expected_version:
        messages.error(
            request,
            "This article changed before it could be deleted. Reload the page and try again.",
        )
        return redirect("articles:article_detail", slug=article.slug)

    cover_image_name = article.cover_image.name
    deleted_count, _ = Article.objects.filter(
        pk=article.pk,
        author=request.user,
        version=article.version,
    ).delete()
    if not deleted_count:
        messages.error(
            request,
            "This article changed before it could be deleted. Reload the page and try again.",
        )
        return redirect("articles:article_detail", slug=article.slug)

    if cover_image_name:
        storage = article.cover_image.storage
        transaction.on_commit(lambda: storage.delete(cover_image_name))

    messages.success(request, "Your article has been deleted.")
    return redirect("accounts:profile", username=request.user.email)


@require_POST
@login_required
def article_comment_view(request, slug):
    article = get_object_or_404(
        Article,
        slug=slug,
        status=Article.Status.PUBLISHED,
    )
    form = ArticleCommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.article = article
        comment.author = request.user
        comment.save()
        messages.success(request, "Your comment has been added.")
    else:
        messages.error(request, "Enter a comment of 1,000 characters or fewer.")
    return redirect("articles:article_detail", slug=article.slug)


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
