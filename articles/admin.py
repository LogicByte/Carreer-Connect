from django.contrib import admin

from .models import Article, ArticleCategory, ArticleTag, Bookmark, Tag


class ArticleTagInline(admin.TabularInline):
    model = ArticleTag
    extra = 0


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "status", "published_at")
    list_filter = ("status", "category")
    search_fields = ("title", "body", "author__email")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (ArticleTagInline,)


admin.site.register(ArticleCategory)
admin.site.register(Tag)
admin.site.register(Bookmark)
