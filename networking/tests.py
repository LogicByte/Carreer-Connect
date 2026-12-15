from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from .models import Comment, Follow, Like, Post
from .views import _validate_images


@override_settings(ALLOWED_HOSTS=["localhost"])
class NetworkingTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email="member@example.test",
            password="test-password",
        )
        self.followed = user_model.objects.create_user(
            email="followed@example.test",
            password="test-password",
        )
        self.unfollowed = user_model.objects.create_user(
            email="unfollowed@example.test",
            password="test-password",
        )
        self.client.force_login(self.user)

    def test_visible_to_excludes_inactive_and_other_private_posts(self):
        public = Post.objects.create(author=self.followed, body="Public")
        other_private = Post.objects.create(
            author=self.followed,
            body="Private",
            visibility=Post.Visibility.PRIVATE,
        )
        own_private = Post.objects.create(
            author=self.user,
            body="Mine",
            visibility=Post.Visibility.PRIVATE,
        )
        removed = Post.objects.create(
            author=self.followed,
            body="Removed",
            status=Post.Status.REMOVED,
        )

        visible_ids = set(
            Post.objects.visible_to(self.user).values_list("pk", flat=True)
        )
        anonymous_ids = set(
            Post.objects.visible_to(AnonymousUser()).values_list("pk", flat=True)
        )

        self.assertEqual(visible_ids, {public.pk, own_private.pk})
        self.assertEqual(anonymous_ids, {public.pk})
        self.assertNotIn(other_private.pk, visible_ids)
        self.assertNotIn(removed.pk, visible_ids)

    def test_navigation_links_are_distinct_for_signed_in_and_signed_out_users(self):
        url = reverse("recruitment:job_list")

        signed_in_response = self.client.get(url, HTTP_HOST="localhost")
        self.assertContains(signed_in_response, 'href="/feed/">Explore</a>')
        self.assertContains(signed_in_response, 'href="/jobs/">Jobs</a>')
        self.assertContains(signed_in_response, 'href="/articles/">Articles</a>')
        self.assertContains(
            signed_in_response,
            'href="/jobs/companies/">For employers</a>',
        )
        self.assertContains(signed_in_response, ">Profile</a>")
        self.assertContains(signed_in_response, ">Logout</button>")
        self.assertNotContains(signed_in_response, "Go to dashboard")

        self.client.logout()
        signed_out_response = self.client.get(url, HTTP_HOST="localhost")
        self.assertContains(signed_out_response, ">Login</a>")
        self.assertContains(signed_out_response, ">Register</a>")
        self.assertNotContains(signed_out_response, ">Profile</a>")
        self.assertNotContains(signed_out_response, ">Logout</button>")
        self.assertNotContains(signed_out_response, "Go to dashboard")

    def test_feed_shows_own_posts_and_followed_public_posts_only(self):
        Follow.objects.create(follower=self.user, followed=self.followed)
        own_private = Post.objects.create(
            author=self.user,
            body="My private update",
            visibility=Post.Visibility.PRIVATE,
        )
        followed_public = Post.objects.create(author=self.followed, body="Public")
        Like.objects.create(user=self.unfollowed, post=followed_public)
        Like.objects.create(user=self.followed, post=followed_public)
        Comment.objects.create(
            author=self.user,
            post=followed_public,
            body="First comment",
        )
        Comment.objects.create(
            author=self.unfollowed,
            post=followed_public,
            body="Second comment",
        )
        Post.objects.create(
            author=self.followed,
            body="Private",
            visibility=Post.Visibility.PRIVATE,
        )
        Post.objects.create(author=self.unfollowed, body="Not followed")

        response = self.client.get(reverse("networking:feed"), HTTP_HOST="localhost")

        self.assertEqual(response.status_code, 200)
        feed_posts = list(response.context["page_obj"].object_list)
        post_ids = {post.pk for post in feed_posts}
        self.assertEqual(post_ids, {own_private.pk, followed_public.pk})
        followed_post = next(
            post for post in feed_posts if post.pk == followed_public.pk
        )
        self.assertEqual(followed_post.like_count, 2)
        self.assertEqual(followed_post.comment_count, 2)

    def test_feed_query_count_does_not_grow_per_post(self):
        Follow.objects.create(follower=self.user, followed=self.followed)
        Post.objects.create(author=self.followed, body="First")
        with CaptureQueriesContext(connection) as first_page_queries:
            self.client.get(reverse("networking:feed"), HTTP_HOST="localhost")

        for index in range(8):
            post = Post.objects.create(
                author=self.followed,
                body=f"Update {index}",
            )
            Comment.objects.create(
                author=self.user,
                post=post,
                body="A comment",
            )

        with CaptureQueriesContext(connection) as full_page_queries:
            self.client.get(reverse("networking:feed"), HTTP_HOST="localhost")

        self.assertEqual(len(first_page_queries), len(full_page_queries))

    def test_like_comment_follow_actions_toggle(self):
        post = Post.objects.create(author=self.followed, body="An update")

        self.client.post(
            reverse("networking:like", args=[post.pk]),
            HTTP_HOST="localhost",
        )
        self.assertTrue(Like.objects.filter(user=self.user, post=post).exists())
        self.client.post(
            reverse("networking:like", args=[post.pk]),
            HTTP_HOST="localhost",
        )
        self.assertFalse(Like.objects.filter(user=self.user, post=post).exists())

        self.client.post(
            reverse("networking:comment", args=[post.pk]),
            {"body": "A useful thought"},
            HTTP_HOST="localhost",
        )
        self.assertTrue(
            Comment.objects.filter(
                author=self.user,
                post=post,
                body="A useful thought",
            ).exists()
        )

        follow_url = reverse("networking:follow", args=[self.followed.pk])
        self.client.post(follow_url, HTTP_HOST="localhost")
        self.assertTrue(
            Follow.objects.filter(follower=self.user, followed=self.followed).exists()
        )
        self.client.post(follow_url, HTTP_HOST="localhost")
        self.assertFalse(
            Follow.objects.filter(follower=self.user, followed=self.followed).exists()
        )

    def test_like_json_toggles_state_and_returns_updated_count(self):
        post = Post.objects.create(author=self.followed, body="An update")
        Like.objects.create(user=self.followed, post=post)
        url = reverse("networking:like", args=[post.pk])

        liked_response = self.client.post(
            url,
            HTTP_ACCEPT="application/json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(liked_response.status_code, 200)
        self.assertEqual(liked_response.json(), {"liked": True, "like_count": 2})

        unliked_response = self.client.post(
            url,
            HTTP_ACCEPT="application/json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(unliked_response.status_code, 200)
        self.assertEqual(unliked_response.json(), {"liked": False, "like_count": 1})

    def test_like_regular_form_redirects_and_anonymous_user_is_required_to_log_in(self):
        post = Post.objects.create(author=self.followed, body="An update")
        url = reverse("networking:like", args=[post.pk])

        response = self.client.post(url, HTTP_HOST="localhost")
        self.assertRedirects(
            response,
            reverse("networking:feed"),
            fetch_redirect_response=False,
        )

        self.client.logout()
        anonymous_response = self.client.post(
            url,
            HTTP_ACCEPT="application/json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertIn(reverse("accounts:login"), anonymous_response.url)

    def test_feed_renders_current_like_state_accessibly(self):
        liked_post = Post.objects.create(author=self.user, body="Liked post")
        Like.objects.create(user=self.user, post=liked_post)
        Post.objects.create(author=self.user, body="Unliked post")

        response = self.client.get(reverse("networking:feed"), HTTP_HOST="localhost")

        self.assertContains(response, 'aria-label="Unlike post, 1 like"')
        self.assertContains(response, 'aria-pressed="true" data-like-button')
        self.assertContains(response, 'aria-label="Like post, 0 likes"')
        self.assertContains(response, 'aria-pressed="false" data-like-button')

    def test_follow_and_like_database_constraints(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Follow.objects.create(follower=self.user, followed=self.user)

        post = Post.objects.create(author=self.followed, body="An update")
        Like.objects.create(user=self.user, post=post)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(user=self.user, post=post)

        Like.objects.create(user=self.user, post=None)
        Like.objects.create(user=self.user, post=None)

    def test_post_creation_and_image_validation(self):
        response = self.client.post(
            reverse("networking:post_create"),
            {"body": "A new update", "visibility": Post.Visibility.PUBLIC},
            HTTP_HOST="localhost",
        )
        self.assertRedirects(
            response,
            reverse("networking:feed"),
            fetch_redirect_response=False,
        )
        self.assertTrue(
            Post.objects.filter(author=self.user, body="A new update").exists()
        )

        invalid_upload = SimpleUploadedFile(
            "not-an-image.jpg",
            b"not image data",
            content_type="image/jpeg",
        )
        self.assertIsNotNone(_validate_images([invalid_upload]))

        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="indigo").save(image_buffer, format="PNG")
        valid_upload = SimpleUploadedFile(
            "valid.png",
            image_buffer.getvalue(),
            content_type="image/png",
        )
        self.assertIsNone(_validate_images([valid_upload]))
