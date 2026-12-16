from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Article, ArticleCategory, ArticleComment, ArticleTag, Bookmark, Tag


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
                "version": draft.version,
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
                "version": article.version,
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


    def test_home_and_article_list_support_featured_search_and_categories(self):
        featured = self.create_article(slug="featured")
        second_category = ArticleCategory.objects.create(name="Interviews", slug="interviews")
        other = Article.objects.create(
            author=self.reader,
            category=second_category,
            title="Interview lessons",
            slug="interview-lessons",
            body="Lessons from an interview.",
            status=Article.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        home = self.client.get(reverse("home"), HTTP_HOST="localhost")
        self.assertEqual(list(home.context["featured_articles"]), [])

        for index in range(2):
            ArticleComment.objects.create(
                article=featured,
                author=self.reader,
                body=f"Comment {index + 1}",
            )
        home = self.client.get(reverse("home"), HTTP_HOST="localhost")
        self.assertEqual(list(home.context["featured_articles"]), [])

        third_comment = ArticleComment.objects.create(
            article=featured,
            author=self.reader,
            body="Third comment",
        )
        home = self.client.get(reverse("home"), HTTP_HOST="localhost")
        self.assertEqual(list(home.context["featured_articles"]), [featured])
        third_comment.delete()
        home = self.client.get(reverse("home"), HTTP_HOST="localhost")
        self.assertEqual(list(home.context["featured_articles"]), [])

        for index in range(3):
            ArticleComment.objects.create(
                article=featured,
                author=self.reader,
                body=f"Search comment {index + 1}",
            )

        filtered = self.client.get(
            reverse("articles:article_list"),
            {"q": "useful", "category": self.category.slug},
            HTTP_HOST="localhost",
        )
        self.assertEqual(list(filtered.context["page_obj"].object_list), [featured])
        self.assertContains(filtered, "Search article titles")

        category_only = self.client.get(
            reverse("articles:article_list"),
            {"category": second_category.slug},
            HTTP_HOST="localhost",
        )
        self.assertEqual(list(category_only.context["page_obj"].object_list), [other])

    def test_article_search_matches_title_excerpt_body_and_tags_once(self):
        article = self.create_article(slug="search-fields")
        article.excerpt = "Mentorship tips for new developers."
        article.body = "Python programming skills grow with practice."
        article.save()
        tag = Tag.objects.create(name="Python community", slug="python-community")
        ArticleTag.objects.create(article=article, tag=tag)

        for query in ("useful", "mentorship", "programming", "community"):
            with self.subTest(query=query):
                response = self.client.get(
                    reverse("articles:article_list"),
                    {"q": query},
                    HTTP_HOST="localhost",
                )
                results = list(response.context["page_obj"].object_list)
                self.assertEqual(results, [article])

        duplicate_match = self.client.get(
            reverse("articles:article_list"),
            {"q": "Python"},
            HTTP_HOST="localhost",
        )
        self.assertEqual(
            list(duplicate_match.context["page_obj"].object_list),
            [article],
        )

    def test_signed_in_member_can_comment_on_published_article(self):
        article = self.create_article()
        url = reverse("articles:article_comment", kwargs={"slug": article.slug})
        anonymous = self.client.post(url, {"body": "A helpful comment."}, HTTP_HOST="localhost")
        self.assertEqual(anonymous.status_code, 302)
        self.assertFalse(ArticleComment.objects.exists())

        self.client.force_login(self.reader)
        response = self.client.post(url, {"body": "A helpful comment."}, HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 302)
        comment = ArticleComment.objects.get()
        self.assertEqual(comment.article, article)
        self.assertEqual(comment.author, self.reader)
        detail = self.client.get(
            reverse("articles:article_detail", kwargs={"slug": article.slug}),
            HTTP_HOST="localhost",
        )
        self.assertContains(detail, "A helpful comment.")

    def test_stale_article_edit_is_rejected(self):
        article = self.create_article(status=Article.Status.DRAFT, slug="stale-article")
        old_version = article.version
        article.body = "A newer edit."
        article.save()
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("articles:article_edit", kwargs={"slug": article.slug}),
            {
                "title": article.title,
                "excerpt": article.excerpt,
                "body": "An older edit.",
                "category": self.category.pk,
                "status": Article.Status.DRAFT,
                "tags": [],
                "version": old_version,
            },
            HTTP_HOST="localhost",
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn(f'value="{old_version}"', response.content.decode())
        article.refresh_from_db()
        self.assertEqual(article.body, "A newer edit.")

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


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locking")
@override_settings(ALLOWED_HOSTS=["localhost"])
class ArticleTagConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email="tag-writer@example.test",
            password="test-password",
        )
        category = ArticleCategory.objects.create(name="Concurrency", slug="concurrency")
        self.article = Article.objects.create(
            author=self.user,
            category=category,
            title="Concurrent tags",
            slug="concurrent-tags",
            body="Testing tag limits.",
            status=Article.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        tags = [
            Tag.objects.create(name=f"Existing {i}", slug=f"existing-{i}")
            for i in range(4)
        ]
        for tag in tags:
            ArticleTag.objects.create(article=self.article, tag=tag)
        self.competing_tags = [
            Tag.objects.create(name=f"Competing {i}", slug=f"competing-{i}")
            for i in range(2)
        ]

    def test_parallel_tag_adds_cannot_exceed_five(self):
        barrier = Barrier(2)

        def add_tag(tag):
            close_old_connections()
            barrier.wait(timeout=10)
            try:
                ArticleTag.objects.create(article_id=self.article.pk, tag=tag)
                return True
            except ValidationError:
                return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(add_tag, self.competing_tags))

        self.assertEqual(sum(results), 1)
        self.assertEqual(ArticleTag.objects.filter(article=self.article).count(), 5)
