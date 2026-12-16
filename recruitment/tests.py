from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, close_old_connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (
    ApplicationStatusHistory,
    Company,
    CompanyMembership,
    Job,
    JobApplication,
    Resume,
)


@override_settings(ALLOWED_HOSTS=["localhost"])
class RecruitmentTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.applicant = user_model.objects.create_user(
            email="applicant@example.test",
            password="test-password",
        )
        self.other_user = user_model.objects.create_user(
            email="other@example.test",
            password="test-password",
        )
        self.employer = user_model.objects.create_user(
            email="employer@example.test",
            password="test-password",
        )
        self.company = Company.objects.create(
            name="Example Company",
            slug="example-company",
        )
        self.job = Job.objects.create(
            company=self.company,
            title="Junior Developer",
            description="Build useful software.",
            location="Remote",
            status=Job.Status.OPEN,
            deadline=timezone.now() + timedelta(days=3),
        )
        self.resume = Resume.objects.create(
            owner=self.applicant,
            file="resumes/applicant.pdf",
            label="My resume",
            is_default=True,
        )
        self.client.force_login(self.applicant)

    def test_company_creation_creates_active_owner_membership(self):
        form_response = self.client.get(
            reverse("recruitment:company_create"),
            HTTP_HOST="localhost",
        )
        self.assertEqual(form_response.status_code, 200)

        response = self.client.post(
            reverse("recruitment:company_create"),
            {"name": "Example Company"},
            HTTP_HOST="localhost",
        )

        company = Company.objects.get(slug="example-company-2")
        membership = CompanyMembership.objects.get(company=company)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(membership.user, self.applicant)
        self.assertEqual(membership.role, CompanyMembership.Role.OWNER)
        self.assertEqual(membership.status, CompanyMembership.Status.ACTIVE)

    def test_employer_job_list_requires_active_company_membership(self):
        CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.OWNER,
        )
        self.client.force_login(self.employer)

        response = self.client.get(
            reverse(
                "recruitment:employer_job_list",
                kwargs={"slug": self.company.slug},
            ),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["jobs"][0].application_count, 0)

        self.client.force_login(self.other_user)
        denied_response = self.client.get(
            reverse(
                "recruitment:employer_job_list",
                kwargs={"slug": self.company.slug},
            ),
            HTTP_HOST="localhost",
        )
        self.assertEqual(denied_response.status_code, 404)

    def test_company_directory_request_and_owner_approval_flow(self):
        CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.OWNER,
        )
        directory_response = self.client.get(
            reverse("recruitment:company_directory"),
            HTTP_HOST="localhost",
        )
        self.assertEqual(directory_response.status_code, 200)
        self.assertContains(directory_response, "Request to join")

        request_response = self.client.post(
            reverse(
                "recruitment:company_membership_request",
                kwargs={"slug": self.company.slug},
            ),
            HTTP_HOST="localhost",
        )
        membership = CompanyMembership.objects.get(
            company=self.company,
            user=self.applicant,
        )
        self.assertEqual(request_response.status_code, 302)
        self.assertEqual(membership.status, CompanyMembership.Status.PENDING)
        self.assertEqual(
            self.client.get(
                reverse(
                    "recruitment:employer_job_list",
                    kwargs={"slug": self.company.slug},
                ),
                HTTP_HOST="localhost",
            ).status_code,
            404,
        )

        self.client.force_login(self.employer)
        owner_dashboard = self.client.get(
            reverse(
                "recruitment:employer_job_list",
                kwargs={"slug": self.company.slug},
            ),
            HTTP_HOST="localhost",
        )
        self.assertEqual(owner_dashboard.status_code, 200)
        self.assertContains(owner_dashboard, "Post a job")
        self.assertContains(owner_dashboard, "Membership requests")
        self.assertContains(owner_dashboard, self.applicant.email)
        self.assertContains(owner_dashboard, "Edit")
        self.assertContains(owner_dashboard, "Close")
        approve_response = self.client.post(
            reverse(
                "recruitment:company_membership_action",
                kwargs={"slug": self.company.slug, "membership_id": membership.pk},
            ),
            {"action": "approve", "role": CompanyMembership.Role.RECRUITER},
            HTTP_HOST="localhost",
        )
        membership.refresh_from_db()
        self.assertEqual(approve_response.status_code, 302)
        self.assertEqual(membership.status, CompanyMembership.Status.ACTIVE)
        self.assertEqual(membership.role, CompanyMembership.Role.RECRUITER)

        self.client.force_login(self.applicant)
        self.assertEqual(
            self.client.get(
                reverse(
                    "recruitment:employer_job_list",
                    kwargs={"slug": self.company.slug},
                ),
                HTTP_HOST="localhost",
            ).status_code,
            200,
        )

    def test_only_owner_can_manage_members_and_last_owner_is_protected(self):
        owner_membership = CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.OWNER,
        )
        request_membership = CompanyMembership.objects.create(
            company=self.company,
            user=self.applicant,
            role=CompanyMembership.Role.RECRUITER,
            status=CompanyMembership.Status.PENDING,
        )
        action_url = reverse(
            "recruitment:company_membership_action",
            kwargs={
                "slug": self.company.slug,
                "membership_id": request_membership.pk,
            },
        )
        denied = self.client.post(
            action_url,
            {"action": "approve", "role": CompanyMembership.Role.RECRUITER},
            HTTP_HOST="localhost",
        )
        self.assertEqual(denied.status_code, 404)
        request_membership.refresh_from_db()
        self.assertEqual(request_membership.status, CompanyMembership.Status.PENDING)

        self.client.force_login(self.employer)
        owner_url = reverse(
            "recruitment:company_membership_action",
            kwargs={
                "slug": self.company.slug,
                "membership_id": owner_membership.pk,
            },
        )
        self.client.post(
            owner_url,
            {"action": "change_role", "role": CompanyMembership.Role.RECRUITER},
            HTTP_HOST="localhost",
        )
        owner_membership.refresh_from_db()
        self.assertEqual(owner_membership.role, CompanyMembership.Role.OWNER)
        self.client.post(
            owner_url,
            {"action": "revoke"},
            HTTP_HOST="localhost",
        )
        owner_membership.refresh_from_db()
        self.assertEqual(owner_membership.status, CompanyMembership.Status.ACTIVE)

    def test_recruiter_can_manage_company_jobs_but_not_members(self):
        CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.RECRUITER,
        )
        self.client.force_login(self.employer)
        dashboard_response = self.client.get(
            reverse(
                "recruitment:employer_job_list",
                kwargs={"slug": self.company.slug},
            ),
            HTTP_HOST="localhost",
        )
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertContains(dashboard_response, "Post a job")
        self.assertNotContains(dashboard_response, "Membership requests")
        create_form_response = self.client.get(
            reverse("recruitment:job_create", kwargs={"slug": self.company.slug}),
            HTTP_HOST="localhost",
        )
        self.assertEqual(create_form_response.status_code, 200)
        self.assertContains(create_form_response, "Create job")
        deadline = (timezone.now() + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("recruitment:job_create", kwargs={"slug": self.company.slug}),
            {
                "title": "Recruiter-created role",
                "description": "A role for this company.",
                "location": "Remote",
                "deadline": deadline,
                "status": Job.Status.OPEN,
            },
            HTTP_HOST="localhost",
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Job.objects.filter(
                company=self.company,
                title="Recruiter-created role",
                status=Job.Status.OPEN,
            ).exists()
        )

        pending = CompanyMembership.objects.create(
            company=self.company,
            user=self.other_user,
            role=CompanyMembership.Role.RECRUITER,
            status=CompanyMembership.Status.PENDING,
        )
        denied = self.client.post(
            reverse(
                "recruitment:company_membership_action",
                kwargs={"slug": self.company.slug, "membership_id": pending.pk},
            ),
            {"action": "approve", "role": CompanyMembership.Role.RECRUITER},
            HTTP_HOST="localhost",
        )
        self.assertEqual(denied.status_code, 404)
        pending.refresh_from_db()
        self.assertEqual(pending.status, CompanyMembership.Status.PENDING)

    def test_job_edit_close_and_company_isolation(self):
        CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.OWNER,
        )
        self.client.force_login(self.employer)
        application = JobApplication.objects.create(
            job=self.job,
            applicant=self.applicant,
            resume=self.resume,
        )
        edit_url = reverse(
            "recruitment:job_edit",
            kwargs={"slug": self.company.slug, "job_id": self.job.pk},
        )
        deadline = (timezone.now() + timedelta(days=8)).strftime("%Y-%m-%dT%H:%M")
        edit_response = self.client.post(
            edit_url,
            {
                "title": "Updated Developer",
                "description": "Updated description.",
                "location": "Dhaka",
                "deadline": deadline,
                "status": Job.Status.OPEN,
                "version": self.job.version,
            },
            HTTP_HOST="localhost",
        )
        self.assertEqual(edit_response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.title, "Updated Developer")

        close_response = self.client.post(
            reverse(
                "recruitment:job_close",
                kwargs={"slug": self.company.slug, "job_id": self.job.pk},
            ),
            HTTP_HOST="localhost",
        )
        self.assertEqual(close_response.status_code, 302)
        self.job.refresh_from_db()
        application.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.CLOSED)
        self.assertEqual(application.job_id, self.job.pk)

        other_company = Company.objects.create(
            name="Other Company",
            slug="other-company",
        )
        self.client.force_login(self.applicant)
        denied = self.client.get(
            reverse(
                "recruitment:job_edit",
                kwargs={"slug": other_company.slug, "job_id": self.job.pk},
            ),
            HTTP_HOST="localhost",
        )
        self.assertEqual(denied.status_code, 404)

    def test_employer_status_update_records_history_and_rejects_invalid_changes(self):
        application = JobApplication.objects.create(
            job=self.job,
            applicant=self.applicant,
            resume=self.resume,
        )
        CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.OWNER,
        )
        self.client.force_login(self.employer)
        detail_url = reverse(
            "recruitment:application_detail",
            kwargs={"slug": self.company.slug, "pk": application.pk},
        )

        response = self.client.post(
            detail_url,
            {"status": JobApplication.Status.UNDER_REVIEW},
            HTTP_HOST="localhost",
        )
        application.refresh_from_db()
        history = ApplicationStatusHistory.objects.get(application=application)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(application.status, JobApplication.Status.UNDER_REVIEW)
        self.assertEqual(history.previous_status, JobApplication.Status.SUBMITTED)
        self.assertEqual(history.new_status, JobApplication.Status.UNDER_REVIEW)
        self.assertEqual(history.changed_by, self.employer)

        withdrawn_response = self.client.post(
            detail_url,
            {"status": JobApplication.Status.WITHDRAWN},
            HTTP_HOST="localhost",
        )
        application.refresh_from_db()
        self.assertEqual(withdrawn_response.status_code, 400)
        self.assertEqual(application.status, JobApplication.Status.UNDER_REVIEW)
        self.assertEqual(
            ApplicationStatusHistory.objects.filter(application=application).count(),
            1,
        )

        application.status = JobApplication.Status.ACCEPTED
        application.save(update_fields=("status",))
        terminal_response = self.client.post(
            detail_url,
            {"status": JobApplication.Status.REJECTED},
            HTTP_HOST="localhost",
        )
        application.refresh_from_db()
        self.assertEqual(terminal_response.status_code, 409)
        self.assertEqual(application.status, JobApplication.Status.ACCEPTED)
        self.assertEqual(
            ApplicationStatusHistory.objects.filter(application=application).count(),
            1,
        )

    def test_is_expired_is_derived_from_deadline(self):
        self.assertFalse(self.job.is_expired)
        self.job.deadline = timezone.now() - timedelta(seconds=1)
        self.assertTrue(self.job.is_expired)


    def test_job_list_search_matches_title_company_location_and_description(self):
        other_company = Company.objects.create(name="PixelForge", slug="pixelforge")
        second = Job.objects.create(
            company=other_company,
            title="Product Designer",
            description="Design useful products.",
            location="Dhaka",
            status=Job.Status.OPEN,
            deadline=timezone.now() + timedelta(days=6),
        )
        by_title = self.client.get(reverse("recruitment:job_list"), {"q": "junior"}, HTTP_HOST="localhost")
        self.assertEqual([job.pk for job in by_title.context["page_obj"].object_list], [self.job.pk])
        by_company = self.client.get(reverse("recruitment:job_list"), {"q": "pixelforge"}, HTTP_HOST="localhost")
        self.assertEqual([job.pk for job in by_company.context["page_obj"].object_list], [second.pk])
        by_location = self.client.get(reverse("recruitment:job_list"), {"q": "remote"}, HTTP_HOST="localhost")
        self.assertEqual([job.pk for job in by_location.context["page_obj"].object_list], [self.job.pk])
        by_description = self.client.get(
            reverse("recruitment:job_list"),
            {"q": "useful software"},
            HTTP_HOST="localhost",
        )
        self.assertEqual(
            [job.pk for job in by_description.context["page_obj"].object_list],
            [self.job.pk],
        )

    def test_stale_job_edit_is_rejected(self):
        CompanyMembership.objects.create(
            company=self.company,
            user=self.employer,
            role=CompanyMembership.Role.OWNER,
        )
        stale_version = self.job.version
        self.job.title = "Newer title"
        self.job.save()
        self.client.force_login(self.employer)
        response = self.client.post(
            reverse("recruitment:job_edit", kwargs={"slug": self.company.slug, "job_id": self.job.pk}),
            {
                "title": "Older title",
                "description": self.job.description,
                "location": self.job.location,
                "deadline": (timezone.now() + timedelta(days=8)).strftime("%Y-%m-%dT%H:%M"),
                "status": Job.Status.OPEN,
                "version": stale_version,
            },
            HTTP_HOST="localhost",
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn(f'value="{stale_version}"', response.content.decode())
        self.job.refresh_from_db()
        self.assertEqual(self.job.title, "Newer title")

    def test_job_list_only_shows_open_unexpired_jobs_for_active_companies(self):
        expired_job = Job.objects.create(
            company=self.company,
            title="Expired role",
            description="No longer available.",
            status=Job.Status.OPEN,
            deadline=timezone.now() - timedelta(days=1),
        )
        closed_job = Job.objects.create(
            company=self.company,
            title="Closed role",
            description="No longer available.",
            status=Job.Status.CLOSED,
            deadline=timezone.now() + timedelta(days=1),
        )
        restricted_company = Company.objects.create(
            name="Restricted Company",
            slug="restricted-company",
            status=Company.Status.RESTRICTED,
        )
        restricted_job = Job.objects.create(
            company=restricted_company,
            title="Restricted role",
            description="Not listed.",
            status=Job.Status.OPEN,
            deadline=timezone.now() + timedelta(days=1),
        )

        response = self.client.get(
            reverse("recruitment:job_list"),
            HTTP_HOST="localhost",
        )

        listed_jobs = list(response.context["page_obj"].object_list)
        self.assertEqual([job.pk for job in listed_jobs], [self.job.pk])
        self.assertNotIn(expired_job, listed_jobs)
        self.assertNotIn(closed_job, listed_jobs)
        self.assertNotIn(restricted_job, listed_jobs)

    def test_anonymous_job_detail_offers_sign_in_to_apply(self):
        response = self.client_class().get(
            reverse("recruitment:job_detail", args=[self.job.pk]),
            HTTP_HOST="localhost",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign in to apply")

    def test_application_submission_and_duplicate_conflict(self):
        apply_url = reverse("recruitment:apply", args=[self.job.pk])
        response = self.client.post(
            apply_url,
            {
                "resume": self.resume.pk,
                "cover_letter": "I am excited to apply.",
            },
            HTTP_HOST="localhost",
        )

        self.assertRedirects(
            response,
            reverse("recruitment:job_detail", args=[self.job.pk]),
            fetch_redirect_response=False,
        )
        application = JobApplication.objects.get(
            job=self.job,
            applicant=self.applicant,
        )
        self.assertEqual(application.resume, self.resume)
        self.assertEqual(application.cover_letter, "I am excited to apply.")

        duplicate_response = self.client.post(
            apply_url,
            {"resume": self.resume.pk},
            HTTP_HOST="localhost",
        )
        self.assertEqual(duplicate_response.status_code, 409)
        self.assertEqual(
            JobApplication.objects.filter(
                job=self.job,
                applicant=self.applicant,
            ).count(),
            1,
        )

    def test_application_rejects_another_users_resume_and_closed_jobs(self):
        another_resume = Resume.objects.create(
            owner=self.other_user,
            file="resumes/other.pdf",
            label="Other resume",
        )
        apply_url = reverse("recruitment:apply", args=[self.job.pk])
        response = self.client.post(
            apply_url,
            {"resume": another_resume.pk},
            HTTP_HOST="localhost",
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            JobApplication.objects.filter(
                job=self.job,
                applicant=self.applicant,
            ).exists()
        )

        self.job.status = Job.Status.CLOSED
        self.job.save(update_fields=["status"])
        closed_response = self.client.post(
            apply_url,
            {"resume": self.resume.pk},
            HTTP_HOST="localhost",
        )
        self.assertEqual(closed_response.status_code, 409)
        self.assertFalse(
            JobApplication.objects.filter(
                job=self.job,
                applicant=self.applicant,
            ).exists()
        )


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locking")
@override_settings(ALLOWED_HOSTS=["localhost"])
class ApplicationConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        user_model = get_user_model()
        self.applicant = user_model.objects.create_user(
            email="parallel-applicant@example.test",
            password="test-password",
        )
        employer = user_model.objects.create_user(
            email="parallel-employer@example.test",
            password="test-password",
        )
        company = Company.objects.create(name="Parallel Co", slug="parallel-co")
        self.job = Job.objects.create(
            company=company,
            title="Concurrent role",
            description="A role used by the concurrency test.",
            location="Remote",
            status=Job.Status.OPEN,
            deadline=timezone.now() + timedelta(days=3),
        )
        self.resume = Resume.objects.create(
            owner=self.applicant,
            file="resumes/parallel.pdf",
            label="Parallel resume",
        )

    def test_parallel_duplicate_applications_create_only_one_record(self):
        barrier = Barrier(2)
        url = reverse("recruitment:apply", args=[self.job.pk])

        def submit():
            close_old_connections()
            client = Client()
            client.force_login(self.applicant)
            barrier.wait(timeout=10)
            try:
                return client.post(
                    url,
                    {"resume": self.resume.pk},
                    HTTP_HOST="localhost",
                ).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda _: submit(), range(2)))

        self.assertCountEqual(statuses, [302, 409])
        self.assertEqual(
            JobApplication.objects.filter(
                job=self.job,
                applicant=self.applicant,
            ).count(),
            1,
        )
