from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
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
