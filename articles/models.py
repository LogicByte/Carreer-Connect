from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class ArticleQuerySet(models.QuerySet):
    def visible_to(self, user):
        published = Q(status=Article.Status.PUBLISHED)
        if getattr(user, "is_authenticated", False):
            return self.filter(published | Q(author_id=user.pk))
        return self.filter(published)


class ArticleManager(models.Manager.from_queryset(ArticleQuerySet)):
    pass


class ArticleCategory(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True)

    class Meta:
        ordering = ("name", "pk")
        verbose_name_plural = "article categories"

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        ordering = ("name", "pk")

    def __str__(self):
        return self.name


class Article(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        UNPUBLISHED = "UNPUBLISHED", "Unpublished"
        REMOVED = "REMOVED", "Removed"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="articles",
    )
    title = models.CharField(max_length=240)
    slug = models.SlugField(max_length=260, unique=True)
    body = models.TextField()
    excerpt = models.TextField(max_length=500, blank=True)
    cover_image = models.ImageField(
        upload_to="articles/covers/%Y/%m/",
        blank=True,
    )
    category = models.ForeignKey(
        ArticleCategory,
        on_delete=models.PROTECT,
        related_name="articles",
    )
    tags = models.ManyToManyField(
        Tag,
        through="ArticleTag",
        related_name="articles",
        blank=True,
    )
    status = models.CharField(
        max_length=11,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    published_at = models.DateTimeField(null=True, blank=True)

    objects = ArticleManager()

    class Meta:
        ordering = ("-published_at", "-pk")
        indexes = [
            models.Index(fields=("status", "published_at")),
        ]

    def __str__(self):
        return self.title


class ArticleTag(models.Model):
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name="article_tags",
    )
    tag = models.ForeignKey(
        Tag,
        on_delete=models.CASCADE,
        related_name="article_tags",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("article", "tag"),
                name="articles_article_tag_uniq",
            ),
        ]
        ordering = ("tag__name", "pk")

    def clean(self):
        if (
            self.article_id
            and not self.pk
            and ArticleTag.objects.filter(article_id=self.article_id).count() >= 5
        ):
            raise ValidationError(
                {"article": "An article can have no more than five tags."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.article}: {self.tag}"


class Bookmark(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="article_bookmarks",
    )
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name="bookmarks",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "article"),
                name="articles_bookmark_user_article_uniq",
            ),
        ]
        ordering = ("-pk",)

    def __str__(self):
        return f"{self.user} bookmarked {self.article}"
