from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Article, ArticleCategory, ArticleTag, Bookmark, Tag


@override_settings(ALLOWED_HOSTS=["localhost"])
class ArticleTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="writer@example.test",
            password="test-password",
        )
        self.reader = get_user_model().objects.create_user(
            email="reader@example.test",
            password="test-password",
        )
        self.category = ArticleCategory.objects.create(
            name="Career advice",
            slug="career-advice",
        )

    def create_article(self, *, status=Article.Status.PUBLISHED, slug="sample"):
        return Article.objects.create(
            author=self.user,
            category=self.category,
            title="A useful article",
            slug=slug,
            body="A few helpful words.",
            status=status,
            published_at=timezone.now()
            if status == Article.Status.PUBLISHED
            else None,
        )

    def test_visible_to_only_shows_published_articles_to_other_users(self):
        published = self.create_article()
        draft = self.create_article(status=Article.Status.DRAFT, slug="draft")
        unpublished = self.create_article(
            status=Article.Status.UNPUBLISHED,
            slug="unpublished",
        )
        removed = self.create_article(
            status=Article.Status.REMOVED,
            slug="removed",
        )

        self.assertEqual(
            set(Article.objects.visible_to(self.reader)),
            {published},
        )
        self.assertEqual(
            set(Article.objects.visible_to(self.user)),
            {published, draft, unpublished, removed},
        )

    def test_article_creation_publishes_or_saves_draft_and_limits_tags(self):
        tags = [
            Tag.objects.create(name=f"Topic {index}", slug=f"topic-{index}")
            for index in range(6)
        ]
        self.client.force_login(self.user)
        create_url = reverse("articles:article_create")
        article_data = {
            "title": "Learning with purpose",
            "body": "A useful article body.",
            "category": self.category.pk,
            "status": Article.Status.PUBLISHED,
        }

        too_many_response = self.client.post(
            create_url,
            {**article_data, "tags": [tag.pk for tag in tags]},
            HTTP_HOST="localhost",
        )
        self.assertEqual(too_many_response.status_code, 200)
        self.assertFalse(Article.objects.filter(title=article_data["title"]).exists())

        response = self.client.post(
            create_url,
            {**article_data, "tags": [tag.pk for tag in tags[:5]]},
            HTTP_HOST="localhost",
        )
        article = Article.objects.get(title=article_data["title"])
        self.assertEqual(response.status_code, 302)
        self.assertEqual(article.status, Article.Status.PUBLISHED)
        self.assertIsNotNone(article.published_at)
        self.assertEqual(article.tags.count(), 5)
        self.assertEqual(ArticleTag.objects.filter(article=article).count(), 5)

    def test_author_can_edit_and_publish_a_draft(self):
        draft = self.create_article(status=Article.Status.DRAFT, slug="editable-draft")
        tag = Tag.objects.create(name="Writing", slug="writing")
        edit_url = reverse("articles:article_edit", kwargs={"slug": draft.slug})
        self.client.force_login(self.user)

        get_response = self.client.get(edit_url, HTTP_HOST="localhost")
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, "Edit article")

        response = self.client.post(
            edit_url,
            {
                "title": "A revised article",
                "excerpt": "A revised excerpt.",
                "body": "Updated article content.",
                "category": self.category.pk,
                "status": Article.Status.PUBLISHED,
                "tags": [tag.pk],
            },
            HTTP_HOST="localhost",
        )

        self.assertRedirects(
            response,
            reverse("articles:article_detail", kwargs={"slug": draft.slug}),
            fetch_redirect_response=False,
        )
        draft.refresh_from_db()
        self.assertEqual(draft.title, "A revised article")
        self.assertEqual(draft.body, "Updated article content.")
        self.assertEqual(draft.author, self.user)
        self.assertEqual(draft.slug, "editable-draft")
        self.assertEqual(draft.status, Article.Status.PUBLISHED)
        self.assertIsNotNone(draft.published_at)
        self.assertEqual(list(draft.tags.all()), [tag])

        owner_detail = self.client.get(
            reverse("articles:article_detail", kwargs={"slug": draft.slug}),
            HTTP_HOST="localhost",
        )
        self.assertContains(owner_detail, "Edit article")
        self.client.force_login(self.reader)
        reader_detail = self.client.get(
            reverse("articles:article_detail", kwargs={"slug": draft.slug}),
            HTTP_HOST="localhost",
        )
        self.assertNotContains(reader_detail, "Edit article")

    def test_author_can_edit_unpublished_article_without_republishing(self):
        article = self.create_article(
            status=Article.Status.UNPUBLISHED,
            slug="unpublished-article",
        )
        self.client.force_login(self.user)
        edit_url = reverse("articles:article_edit", kwargs={"slug": article.slug})

        get_response = self.client.get(edit_url, HTTP_HOST="localhost")
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, "Unpublished")

        response = self.client.post(
            edit_url,
            {
                "title": article.title,
                "excerpt": article.excerpt,
                "body": "Updated while remaining unpublished.",
                "category": self.category.pk,
                "status": Article.Status.UNPUBLISHED,
                "tags": [],
            },
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.UNPUBLISHED)
        self.assertIsNone(article.published_at)
        self.assertEqual(article.body, "Updated while remaining unpublished.")

    def test_only_the_author_can_edit_and_removed_articles_are_locked(self):
        article = self.create_article(status=Article.Status.DRAFT, slug="owned-draft")
        edit_url = reverse("articles:article_edit", kwargs={"slug": article.slug})

        self.assertEqual(
            self.client.get(edit_url, HTTP_HOST="localhost").status_code,
            302,
        )
        self.client.force_login(self.reader)
        self.assertEqual(
            self.client.get(edit_url, HTTP_HOST="localhost").status_code,
            404,
        )
        self.assertEqual(
            self.client.post(edit_url, {}, HTTP_HOST="localhost").status_code,
            404,
        )
        article.refresh_from_db()
        self.assertEqual(article.title, "A useful article")

        article.status = Article.Status.REMOVED
        article.save(update_fields=("status",))
        self.client.force_login(self.user)
        removed_edit_url = reverse(
            "articles:article_edit",
            kwargs={"slug": article.slug},
        )
        self.assertEqual(
            self.client.get(removed_edit_url, HTTP_HOST="localhost").status_code,
            404,
        )

    def test_detail_hides_unpublished_from_non_authors(self):
        draft = self.create_article(status=Article.Status.DRAFT, slug="private-draft")
        detail_url = reverse("articles:article_detail", kwargs={"slug": draft.slug})

        anonymous_response = self.client.get(detail_url, HTTP_HOST="localhost")
        self.assertEqual(anonymous_response.status_code, 404)

        self.client.force_login(self.user)
        author_response = self.client.get(detail_url, HTTP_HOST="localhost")
        self.assertEqual(author_response.status_code, 200)

    def test_bookmark_is_post_only_and_toggles(self):
        article = self.create_article()
        bookmark_url = reverse("articles:bookmark", kwargs={"slug": article.slug})
        self.client.force_login(self.reader)

        get_response = self.client.get(bookmark_url, HTTP_HOST="localhost")
        self.assertEqual(get_response.status_code, 405)

        first_response = self.client.post(bookmark_url, HTTP_HOST="localhost")
        self.assertEqual(first_response.status_code, 302)
        self.assertTrue(
            Bookmark.objects.filter(user=self.reader, article=article).exists()
        )

        second_response = self.client.post(bookmark_url, HTTP_HOST="localhost")
        self.assertEqual(second_response.status_code, 302)
        self.assertFalse(
            Bookmark.objects.filter(user=self.reader, article=article).exists()
        )
