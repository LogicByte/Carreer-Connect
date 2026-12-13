from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.utils import timezone

from .forms import (
    ApplicationForm,
    ApplicationStatusForm,
    CompanyCreationForm,
)
from .models import (
    ApplicationStatusHistory,
    Company,
    CompanyMembership,
    Job,
    JobApplication,
)


APPLICATION_STATUS_TRANSITIONS = {
    JobApplication.Status.SUBMITTED: (
        JobApplication.Status.UNDER_REVIEW,
        JobApplication.Status.SHORTLISTED,
        JobApplication.Status.ACCEPTED,
        JobApplication.Status.REJECTED,
    ),
    JobApplication.Status.UNDER_REVIEW: (
        JobApplication.Status.SHORTLISTED,
        JobApplication.Status.ACCEPTED,
        JobApplication.Status.REJECTED,
    ),
    JobApplication.Status.SHORTLISTED: (
        JobApplication.Status.UNDER_REVIEW,
        JobApplication.Status.ACCEPTED,
        JobApplication.Status.REJECTED,
    ),
}


def job_list_view(request):
    now = timezone.now()
    jobs = (
        Job.objects.filter(
            company__status=Company.Status.ACTIVE,
            status=Job.Status.OPEN,
            deadline__gt=now,
        )
        .select_related("company")
        .order_by("deadline", "pk")
    )
    page_obj = Paginator(jobs, 12).get_page(request.GET.get("page"))
    return render(request, "recruitment/job_list.html", {"page_obj": page_obj})


def job_detail_view(request, job_id):
    job = get_object_or_404(
        Job.objects.select_related("company").filter(
            company__status=Company.Status.ACTIVE,
            status__in=(Job.Status.OPEN, Job.Status.CLOSED),
        ),
        pk=job_id,
    )
    application = None
    if request.user.is_authenticated:
        application = JobApplication.objects.filter(
            job=job,
            applicant=request.user,
        ).first()
    return render(
        request,
        "recruitment/job_detail.html",
        {
            "job": job,
            "application": application,
            "has_applied": application is not None,
        },
    )


@login_required
@transaction.atomic
def apply_view(request, job_id):
    job = get_object_or_404(
        Job.objects.select_for_update(of=("self",)).select_related("company"),
        pk=job_id,
    )
    now = timezone.now()
    if (
        job.status != Job.Status.OPEN
        or job.deadline <= now
        or job.company.status != Company.Status.ACTIVE
    ):
        messages.error(request, "This job is no longer accepting applications.")
        return render(
            request,
            "recruitment/job_detail.html",
            {"job": job, "application": None, "has_applied": False},
            status=409,
        )

    existing_application = JobApplication.objects.filter(
        job=job,
        applicant=request.user,
    ).first()
    if existing_application:
        messages.error(request, "You have already applied for this job.")
        return render(
            request,
            "recruitment/job_detail.html",
            {
                "job": job,
                "application": existing_application,
                "has_applied": True,
            },
            status=409,
        )

    form = ApplicationForm(
        request.user,
        request.POST if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                application = form.save(commit=False)
                application.job = job
                application.applicant = request.user
                application.save()
        except IntegrityError:
            existing_application = JobApplication.objects.filter(
                job=job,
                applicant=request.user,
            ).first()
            if existing_application is None:
                raise
            messages.error(request, "You have already applied for this job.")
            return render(
                request,
                "recruitment/job_detail.html",
                {
                    "job": job,
                    "application": existing_application,
                    "has_applied": True,
                },
                status=409,
            )

        messages.success(request, "Your application has been submitted.")
        return redirect("recruitment:job_detail", job_id=job.pk)

    if request.method == "POST":
        messages.error(request, "Please correct the errors below and try again.")

    return render(
        request,
        "recruitment/apply.html",
        {
            "job": job,
            "form": form,
            "has_resumes": form.fields["resume"].queryset.exists(),
        },
    )


@login_required
@transaction.atomic
def company_create_view(request):
    form = CompanyCreationForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        company = form.save(commit=False)
        base_slug = slugify(company.name)
        if not base_slug:
            form.add_error("name", "Enter a company name that can form a URL.")
        else:
            company.slug = base_slug
            suffix = 2
            while Company.objects.filter(slug=company.slug).exists():
                company.slug = f"{base_slug}-{suffix}"
                suffix += 1

            company.save()
            CompanyMembership.objects.create(
                company=company,
                user=request.user,
                role=CompanyMembership.Role.OWNER,
                status=CompanyMembership.Status.ACTIVE,
            )
            messages.success(request, f"{company.name} has been created.")
            return redirect("recruitment:employer_job_list", slug=company.slug)

    if request.method == "POST":
        messages.error(request, "Please correct the error below and try again.")

    return render(
        request,
        "recruitment/company_create.html",
        {"form": form},
    )


@login_required
def employer_job_list_view(request, slug):
    company = get_object_or_404(
        Company.objects.filter(
            slug=slug,
            memberships__user=request.user,
            memberships__status=CompanyMembership.Status.ACTIVE,
        ).distinct()
    )
    jobs = (
        Job.objects.filter(company=company)
        .annotate(application_count=Count("applications"))
        .prefetch_related("applications__applicant__profile")
        .order_by("deadline", "pk")
    )
    return render(
        request,
        "recruitment/employer_job_list.html",
        {"company": company, "jobs": jobs},
    )


@login_required
def application_detail_view(request, slug, pk):
    company = get_object_or_404(
        Company.objects.filter(
            slug=slug,
            memberships__user=request.user,
            memberships__status=CompanyMembership.Status.ACTIVE,
        ).distinct()
    )
    application_queryset = (
        JobApplication.objects.select_related(
            "applicant__profile",
            "resume",
            "job",
        )
        .filter(job__company=company)
    )

    if request.method == "POST":
        with transaction.atomic():
            application = get_object_or_404(
                application_queryset.select_for_update(of=("self",)),
                pk=pk,
            )
            allowed_statuses = APPLICATION_STATUS_TRANSITIONS.get(
                application.status, ()
            )
            form = ApplicationStatusForm(
                request.POST,
                choices=[
                    (status, JobApplication.Status(status).label)
                    for status in allowed_statuses
                ],
            )

            if application.status in (
                JobApplication.Status.ACCEPTED,
                JobApplication.Status.REJECTED,
            ):
                form.add_error(
                    None,
                    "This application has a final status and cannot be changed.",
                )
                response_status = 409
            elif form.is_valid():
                new_status = form.cleaned_data["status"]
                if new_status not in allowed_statuses:
                    form.add_error(
                        "status",
                        "That status transition is not allowed.",
                    )
                    response_status = 400
                else:
                    previous_status = application.status
                    application.status = new_status
                    application.save(update_fields=("status",))
                    ApplicationStatusHistory.objects.create(
                        application=application,
                        previous_status=previous_status,
                        new_status=new_status,
                        changed_by=request.user,
                    )
                    messages.success(request, "Application status updated.")
                    return redirect(
                        "recruitment:application_detail",
                        slug=company.slug,
                        pk=application.pk,
                    )
            else:
                response_status = 400
    else:
        application = get_object_or_404(
            application_queryset,
            pk=pk,
        )
        allowed_statuses = APPLICATION_STATUS_TRANSITIONS.get(
            application.status, ()
        )
        form = ApplicationStatusForm(
            choices=[
                (status, JobApplication.Status(status).label)
                for status in allowed_statuses
            ],
        )
        response_status = 200

    return render(
        request,
        "recruitment/application_detail.html",
        {
            "application": application,
            "company": company,
            "form": form,
            "can_update_status": bool(allowed_statuses),
            "status_history": application.status_history.select_related(
                "changed_by__profile"
            ),
        },
        status=response_status,
    )
