from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from articles.models import Article, ArticleCategory
from networking.models import Follow

from .models import UserProfile


@override_settings(ALLOWED_HOSTS=["localhost"])
class UserProfileTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="member@example.test",
            password="test-password",
            first_name="Casey",
            last_name="Taylor",
        )

    def test_new_user_automatically_gets_profile(self):
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())

    def test_public_profile_shows_public_posts_only(self):
        from networking.models import Post

        public_post = Post.objects.create(author=self.user, body="Public update")
        Post.objects.create(
            author=self.user,
            body="Private update",
            visibility=Post.Visibility.PRIVATE,
        )

        response = self.client.get(
            reverse("accounts:profile", kwargs={"username": self.user.email}),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public update")
        self.assertNotContains(response, "Private update")
        self.assertEqual(
            [post.pk for post in response.context["posts"]],
            [public_post.pk],
        )

    def test_profile_shows_follow_stats_and_public_articles_to_visitors(self):
        user_model = get_user_model()
        follower = user_model.objects.create_user(
            email="follower@example.test",
            password="test-password",
        )
        followed = user_model.objects.create_user(
            email="followed@example.test",
            password="test-password",
        )
        Follow.objects.create(follower=follower, followed=self.user)
        Follow.objects.create(follower=self.user, followed=followed)

        category = ArticleCategory.objects.create(
            name="Career Advice",
            slug="career-advice-profile-test",
        )
        published_article = Article.objects.create(
            author=self.user,
            category=category,
            title="A published article",
            slug="published-profile-test",
            body="Published article content.",
            status=Article.Status.PUBLISHED,
        )
        Article.objects.create(
            author=self.user,
            category=category,
            title="A private draft",
            slug="draft-profile-test",
            body="Draft article content.",
            status=Article.Status.DRAFT,
        )
        profile_url = reverse(
            "accounts:profile",
            kwargs={"username": self.user.email},
        )

        visitor_response = self.client.get(profile_url, HTTP_HOST="localhost")

        self.assertEqual(visitor_response.status_code, 200)
        self.assertEqual(visitor_response.context["followers_count"], 1)
        self.assertEqual(visitor_response.context["following_count"], 1)
        self.assertEqual(
            list(visitor_response.context["articles"]),
            [published_article],
        )
        self.assertContains(visitor_response, "A published article")
        self.assertNotContains(visitor_response, "A private draft")

        self.client.force_login(self.user)
        owner_response = self.client.get(profile_url, HTTP_HOST="localhost")

        self.assertEqual(
            {article.status for article in owner_response.context["articles"]},
            {Article.Status.PUBLISHED, Article.Status.DRAFT},
        )
        self.assertContains(owner_response, "Draft")

    def test_profile_edit_updates_email_and_profile_fields(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:edit_profile"),
            {
                "email": "casey@example.test",
                "display_name": "Casey T.",
                "headline": "Software Engineer",
                "bio": "Building useful things.",
            },
            HTTP_HOST="localhost",
        )

        self.assertRedirects(
            response,
            reverse(
                "accounts:profile",
                kwargs={"username": "casey@example.test"},
            ),
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.email, "casey@example.test")
        self.assertEqual(self.user.profile.display_name, "Casey T.")
        self.assertEqual(self.user.profile.headline, "Software Engineer")
        self.assertEqual(self.user.profile.bio, "Building useful things.")

    def test_staff_admin_can_manage_users_and_comments(self):
        staff = get_user_model().objects.create_superuser(
            email="admin@example.test",
            password="test-password",
        )
        self.client.force_login(staff)
        for route_name in (
            "admin:accounts_user_changelist",
            "admin:accounts_user_add",
            "admin:articles_articlecomment_changelist",
            "admin:networking_comment_changelist",
        ):
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name), HTTP_HOST="localhost")
                self.assertEqual(response.status_code, 200)

    def test_logout_requires_post_and_logs_out(self):
        self.client.force_login(self.user)
        get_response = self.client.get(
            reverse("accounts:logout"),
            HTTP_HOST="localhost",
        )
        self.assertEqual(get_response.status_code, 405)

        post_response = self.client.post(
            reverse("accounts:logout"),
            HTTP_HOST="localhost",
        )
        self.assertRedirects(
            post_response,
            reverse("accounts:login"),
            fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", self.client.session)
