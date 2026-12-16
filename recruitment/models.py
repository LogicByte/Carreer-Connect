from django.conf import settings
from django.db import models
from django.utils import timezone


class Company(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        RESTRICTED = "RESTRICTED", "Restricted"
        REMOVED = "REMOVED", "Removed"

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=180, unique=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    class Meta:
        ordering = ("name", "pk")

    def __str__(self):
        return self.name


class CompanyMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "OWNER", "Owner"
        RECRUITER = "RECRUITER", "Recruiter"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending approval"
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_memberships",
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    status = models.CharField(
        max_length=8,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("company", "user"),
                name="recruitment_company_user_uniq",
            ),
        ]

    def __str__(self):
        return f"{self.user} — {self.company} ({self.get_role_display()})"


class Job(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"
        REMOVED = "REMOVED", "Removed"

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="jobs",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=180, blank=True)
    status = models.CharField(
        max_length=7,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    deadline = models.DateTimeField()
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ("deadline", "pk")

    @property
    def is_expired(self):
        return self.deadline <= timezone.now()

    def __str__(self):
        return f"{self.title} at {self.company.name}"

    def save(self, *args, **kwargs):
        if self.pk:
            self.version += 1
            fields = kwargs.get('update_fields')
            if fields is not None:
                kwargs['update_fields'] = tuple(set(fields) | {'version'})
        return super().save(*args, **kwargs)


class Resume(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="resumes",
    )
    file = models.FileField(upload_to="resumes/")
    label = models.CharField(max_length=120)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ("-is_default", "label", "pk")

    def __str__(self):
        return self.label


class JobApplication(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under review"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    job = models.ForeignKey(
        Job,
        on_delete=models.PROTECT,
        related_name="applications",
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="job_applications",
    )
    resume = models.ForeignKey(
        Resume,
        on_delete=models.PROTECT,
        related_name="applications",
    )
    cover_letter = models.TextField(max_length=5000, blank=True)
    status = models.CharField(
        max_length=14,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("job", "applicant"),
                name="recruitment_job_applicant_uniq",
            ),
        ]
        ordering = ("-submitted_at", "-pk")

    def __str__(self):
        return f"{self.applicant} — {self.job}"


class ApplicationStatusHistory(models.Model):
    application = models.ForeignKey(
        JobApplication,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    previous_status = models.CharField(
        max_length=14,
        choices=JobApplication.Status.choices,
    )
    new_status = models.CharField(
        max_length=14,
        choices=JobApplication.Status.choices,
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="application_status_changes",
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("changed_at", "pk")

    def __str__(self):
        return f"{self.application}: {self.previous_status} → {self.new_status}"
