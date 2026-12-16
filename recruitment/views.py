from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    ApplicationForm,
    ApplicationStatusForm,
    CompanyCreationForm,
    CompanyMembershipRoleForm,
    JobForm,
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

COMPANY_JOB_MANAGER_ROLES = (
    CompanyMembership.Role.OWNER,
    CompanyMembership.Role.RECRUITER,
)


def _company_for_member(request, slug, roles):
    return get_object_or_404(
        Company.objects.filter(
            slug=slug,
            status=Company.Status.ACTIVE,
            memberships__user=request.user,
            memberships__status=CompanyMembership.Status.ACTIVE,
            memberships__role__in=roles,
        ).distinct()
    )


def job_list_view(request):
    now = timezone.now()
    query = request.GET.get('q', '').strip()
    jobs = (
        Job.objects.filter(
            company__status=Company.Status.ACTIVE,
            status=Job.Status.OPEN,
            deadline__gt=now,
        )
        .select_related("company")
        .order_by("deadline", "pk")
    )
    if query:
        jobs = jobs.filter(
            Q(title__icontains=query)
            | Q(company__name__icontains=query)
            | Q(location__icontains=query)
            | Q(description__icontains=query)
        )
    page_obj = Paginator(jobs, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "recruitment/job_list.html",
        {"page_obj": page_obj, "query": query},
    )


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
def company_directory_view(request):
    companies = Company.objects.filter(
        status=Company.Status.ACTIVE
    ).prefetch_related("memberships")
    memberships = {
        membership.company_id: membership
        for membership in CompanyMembership.objects.filter(
            user=request.user
        ).select_related("company")
    }
    company_rows = [
        {"company": company, "membership": memberships.get(company.pk)}
        for company in companies
    ]
    my_companies = [
        membership
        for membership in memberships.values()
        if membership.status == CompanyMembership.Status.ACTIVE
        and membership.company.status == Company.Status.ACTIVE
    ]
    return render(
        request,
        "recruitment/company_directory.html",
        {"company_rows": company_rows, "my_companies": my_companies},
    )


@login_required
@require_POST
@transaction.atomic
def company_membership_request_view(request, slug):
    company = get_object_or_404(
        Company,
        slug=slug,
        status=Company.Status.ACTIVE,
    )
    membership, created = CompanyMembership.objects.get_or_create(
        company=company,
        user=request.user,
        defaults={
            "role": CompanyMembership.Role.RECRUITER,
            "status": CompanyMembership.Status.PENDING,
        },
    )
    if created:
        messages.success(
            request,
            f"Your request to join {company.name} was sent to its owner.",
        )
    elif membership.status == CompanyMembership.Status.REVOKED:
        membership.role = CompanyMembership.Role.RECRUITER
        membership.status = CompanyMembership.Status.PENDING
        membership.save(update_fields=("role", "status"))
        messages.success(
            request,
            f"Your request to rejoin {company.name} was sent to its owner.",
        )
    elif membership.status == CompanyMembership.Status.ACTIVE:
        messages.info(request, f"You are already a member of {company.name}.")
    else:
        messages.info(request, "Your membership request is already pending.")
    return redirect("recruitment:company_directory")


@login_required
@require_POST
@transaction.atomic
def company_membership_action_view(request, slug, membership_id):
    company = (
        Company.objects.select_for_update()
        .filter(slug=slug, status=Company.Status.ACTIVE)
        .first()
    )
    if company is None:
        raise Http404
    owner_membership = (
        CompanyMembership.objects.select_for_update()
        .filter(
            company=company,
            user=request.user,
            status=CompanyMembership.Status.ACTIVE,
            role=CompanyMembership.Role.OWNER,
        )
        .first()
    )
    if owner_membership is None:
        raise Http404
    membership = get_object_or_404(
        CompanyMembership.objects.select_for_update(),
        pk=membership_id,
        company=company,
    )
    action = request.POST.get("action")
    role_form = CompanyMembershipRoleForm(request.POST)

    if action == "approve" and membership.status == CompanyMembership.Status.PENDING:
        if role_form.is_valid():
            membership.role = role_form.cleaned_data["role"]
            membership.status = CompanyMembership.Status.ACTIVE
            membership.save(update_fields=("role", "status"))
            messages.success(
                request,
                f"{membership.user.email} is now a member of {company.name}.",
            )
        else:
            messages.error(request, "Choose a valid company role.")
    elif action == "reject" and membership.status == CompanyMembership.Status.PENDING:
        membership.status = CompanyMembership.Status.REVOKED
        membership.save(update_fields=("status",))
        messages.success(request, "The membership request was declined.")
    elif action in ("change_role", "revoke") and membership.status == CompanyMembership.Status.ACTIVE:
        if action == "change_role":
            if not role_form.is_valid():
                messages.error(request, "Choose a valid company role.")
                return redirect("recruitment:employer_job_list", slug=company.slug)
            new_role = role_form.cleaned_data["role"]
            if (
                membership.role == CompanyMembership.Role.OWNER
                and new_role != CompanyMembership.Role.OWNER
                and company.memberships.filter(
                    role=CompanyMembership.Role.OWNER,
                    status=CompanyMembership.Status.ACTIVE,
                ).count() <= 1
            ):
                messages.error(request, "A company must retain at least one active owner.")
            else:
                membership.role = new_role
                membership.save(update_fields=("role",))
                messages.success(request, "Company role updated.")
        else:
            if (
                membership.role == CompanyMembership.Role.OWNER
                and company.memberships.filter(
                    role=CompanyMembership.Role.OWNER,
                    status=CompanyMembership.Status.ACTIVE,
                ).count() <= 1
            ):
                messages.error(request, "You cannot remove the last active owner.")
            else:
                membership.status = CompanyMembership.Status.REVOKED
                membership.save(update_fields=("status",))
                messages.success(request, "Company membership revoked.")
    else:
        messages.error(request, "That membership action is no longer available.")

    return redirect("recruitment:employer_job_list", slug=company.slug)


@login_required
def job_create_view(request, slug):
    company = _company_for_member(request, slug, COMPANY_JOB_MANAGER_ROLES)
    form = JobForm(
        request.POST if request.method == "POST" else None,
        initial={"status": Job.Status.OPEN},
    )
    if request.method == "POST" and form.is_valid():
        job = form.save(commit=False)
        job.company = company
        job.save()
        messages.success(request, "Job listing created.")
        return redirect("recruitment:employer_job_list", slug=company.slug)
    return render(
        request,
        "recruitment/job_form.html",
        {"company": company, "form": form, "page_title": "Create a job"},
    )


@login_required
@transaction.atomic
def job_edit_view(request, slug, job_id):
    company = _company_for_member(request, slug, COMPANY_JOB_MANAGER_ROLES)
    queryset = Job.objects.filter(company=company).exclude(status=Job.Status.REMOVED)
    if request.method == 'POST':
        queryset = queryset.select_for_update()
    job = get_object_or_404(queryset, pk=job_id)
    form = JobForm(
        request.POST if request.method == "POST" else None,
        instance=job,
    )
    if request.method == "POST" and str(job.version) != request.POST.get("version"):
        form.add_error(
            None,
            "This job changed while you were editing it. Reload and try again.",
        )
        return render(
            request,
            "recruitment/job_form.html",
            {
                "company": company,
                "form": form,
                "job": job,
                "page_title": "Edit job",
                "edit_version": request.POST.get("version", ""),
            },
            status=409,
        )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Job listing updated.")
        return redirect("recruitment:employer_job_list", slug=company.slug)
    return render(
        request,
        "recruitment/job_form.html",
        {
            "company": company,
            "form": form,
            "job": job,
            "page_title": "Edit job",
            "edit_version": job.version,
        },
    )


@login_required
@require_POST
@transaction.atomic
def job_close_view(request, slug, job_id):
    company = _company_for_member(request, slug, COMPANY_JOB_MANAGER_ROLES)
    job = get_object_or_404(
        Job.objects.select_for_update().filter(company=company),
        pk=job_id,
    )
    if job.status != Job.Status.REMOVED:
        job.status = Job.Status.CLOSED
        job.save(update_fields=("status",))
        messages.success(request, "Job listing closed.")
    return redirect("recruitment:employer_job_list", slug=company.slug)


@login_required
def employer_job_list_view(request, slug):
    company = _company_for_member(request, slug, COMPANY_JOB_MANAGER_ROLES)
    membership = CompanyMembership.objects.get(
        company=company,
        user=request.user,
        status=CompanyMembership.Status.ACTIVE,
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
        {
            "company": company,
            "jobs": jobs,
            "membership": membership,
            "can_manage_members": membership.role == CompanyMembership.Role.OWNER,
            "pending_memberships": (
                company.memberships.filter(status=CompanyMembership.Status.PENDING)
                .select_related("user")
                .order_by("user__email")
                if membership.role == CompanyMembership.Role.OWNER
                else ()
            ),
            "active_memberships": company.memberships.filter(
                status=CompanyMembership.Status.ACTIVE
            ).select_related("user").order_by("role", "user__email"),
            "membership_role_choices": CompanyMembership.Role.choices,
        },
    )


@login_required
def application_detail_view(request, slug, pk):
    company = _company_for_member(request, slug, COMPANY_JOB_MANAGER_ROLES)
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
