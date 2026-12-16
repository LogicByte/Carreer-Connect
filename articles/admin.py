from django.contrib import admin
from django.db.models import Count

from .models import Article, ArticleCategory, ArticleComment, ArticleTag, Bookmark, Tag


class ArticleTagInline(admin.TabularInline):
    model = ArticleTag
    extra = 0


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "author",
        "category",
        "status",
        "comment_count",
        "published_at",
    )
    list_filter = ("status", "category")
    search_fields = ("title", "body", "author__email")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (ArticleTagInline,)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _comment_count=Count("comments")
        )

    @admin.display(description="Comments", ordering="_comment_count")
    def comment_count(self, obj):
        return obj._comment_count


admin.site.register(ArticleCategory)
admin.site.register(Tag)
admin.site.register(Bookmark)


@admin.register(ArticleComment)
class ArticleCommentAdmin(admin.ModelAdmin):
    list_display = ("article", "author", "created_at")
    list_filter = ("created_at",)
    search_fields = ("article__title", "author__email", "body")
    readonly_fields = ("created_at",)
