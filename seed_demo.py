import os
from datetime import timedelta
from io import BytesIO

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw

from articles.models import Article, ArticleCategory, Bookmark, Tag
from networking.models import Comment, Follow, Like, Post, PostImage
from recruitment.models import (
    ApplicationStatusHistory,
    Company,
    CompanyMembership,
    Job,
    JobApplication,
    Resume,
)


DEMO_PASSWORD = "CareerConnectDemo123!"

USER_SPECS = (
    ("maya.student@careerconnect.test", "Maya", "Rahman", "ACTIVE", False),
    ("liam.student@careerconnect.test", "Liam", "Chen", "ACTIVE", False),
    ("aisha.student@careerconnect.test", "Aisha", "Karim", "ACTIVE", False),
    ("noah.student@careerconnect.test", "Noah", "Patel", "ACTIVE", False),
    ("priya.student@careerconnect.test", "Priya", "Das", "ACTIVE", False),
    ("omar.student@careerconnect.test", "Omar", "Hassan", "ACTIVE", False),
    ("olivia.recruiter@careerconnect.test", "Olivia", "Grant", "ACTIVE", False),
    ("ethan.employer@careerconnect.test", "Ethan", "Brooks", "ACTIVE", False),
    ("ivy.suspended@careerconnect.test", "Ivy", "Morgan", "SUSPENDED", False),
    ("admin@careerconnect.test", "CareerConnect", "Admin", "ACTIVE", True),
    ("deactivated.user@careerconnect.test", "Drew", "Demo", "DEACTIVATED", False),
)

PROFILE_SPECS = (
    ("Maya Rahman", "Frontend Developer", "I enjoy turning complex ideas into clear, useful interfaces."),
    ("Liam Chen", "Software Engineering Student", "Learning by building projects and sharing what I discover."),
    ("Aisha Karim", "Data Analyst", "Curious about analytics, experimentation, and responsible data use."),
    ("Noah Patel", "Backend Developer", "I like thoughtful APIs, testing, and maintainable systems."),
    ("Priya Das", "UX Researcher", "I use research and collaboration to make digital experiences better."),
    ("Omar Hassan", "QA Engineer", "Focused on test design, accessibility, and quality practices."),
    ("Olivia Grant", "Technical Recruiter", "Partnering with candidates and hiring teams throughout the process."),
    ("Ethan Brooks", "Company Founder", "Working with practical teams to solve meaningful problems."),
    ("Ivy Morgan", "Account unavailable", "Use this account to verify suspended-account behavior."),
    ("CareerConnect Admin", "Platform Administrator", "Use only in a local development environment."),
    ("Drew Demo", "Deactivated account", "Use this account to verify deactivated-account behavior."),
)

COMPANY_SPECS = (
    ("Northstar Labs", "northstar-labs", "ACTIVE"),
    ("PixelForge Studio", "pixelforge-studio", "ACTIVE"),
    ("BluePeak Systems", "bluepeak-systems", "ACTIVE"),
    ("Cedar Analytics", "cedar-analytics", "ACTIVE"),
    ("Restricted Demo Co", "restricted-demo-co", "RESTRICTED"),
    ("Removed Demo Works", "removed-demo-works", "REMOVED"),
)

JOB_SPECS = (
    ("northstar-open-1", "Northstar Labs", "Junior Software Engineer", "OPEN", 30),
    ("northstar-open-2", "Northstar Labs", "QA Automation Associate", "OPEN", 24),
    ("northstar-open-3", "Northstar Labs", "Product Design Intern", "OPEN", 18),
    ("northstar-open-4", "Northstar Labs", "Technical Support Engineer", "OPEN", 16),
    ("northstar-expired", "Northstar Labs", "Expired Demo Role", "OPEN", -2),
    ("pixelforge-open-1", "PixelForge Studio", "Frontend Developer", "OPEN", 28),
    ("pixelforge-open-2", "PixelForge Studio", "Visual Designer", "OPEN", 21),
    ("pixelforge-open-3", "PixelForge Studio", "Product Design Associate", "OPEN", 17),
    ("pixelforge-draft-1", "PixelForge Studio", "Senior UX Designer", "DRAFT", 40),
    ("pixelforge-draft-2", "PixelForge Studio", "Motion Design Assistant", "DRAFT", 35),
    ("pixelforge-closed", "PixelForge Studio", "Web Producer", "CLOSED", 10),
    ("bluepeak-open-1", "BluePeak Systems", "Cloud Support Engineer", "OPEN", 26),
    ("bluepeak-draft", "BluePeak Systems", "Platform Engineer", "DRAFT", 32),
    ("bluepeak-closed", "BluePeak Systems", "IT Operations Associate", "CLOSED", 4),
    ("bluepeak-removed", "BluePeak Systems", "Removed Demo Listing", "REMOVED", 14),
    ("cedar-open-1", "Cedar Analytics", "Junior Data Analyst", "OPEN", 25),
    ("cedar-draft", "Cedar Analytics", "Research Assistant", "DRAFT", 33),
    ("cedar-draft-2", "Cedar Analytics", "Summer Research Intern", "DRAFT", 42),
    ("cedar-closed", "Cedar Analytics", "Data Quality Associate", "CLOSED", 3),
    ("cedar-removed", "Cedar Analytics", "Archived Analyst Role", "REMOVED", 16),
    ("restricted-open", "Restricted Demo Co", "Restricted Company Role", "OPEN", 20),
    ("restricted-draft", "Restricted Demo Co", "Restricted Draft Role", "DRAFT", 31),
    ("removed-company-open", "Removed Demo Works", "Removed Company Role", "OPEN", 22),
    ("removed-company-closed", "Removed Demo Works", "Former Company Role", "CLOSED", 5),
    ("removed-company-removed", "Removed Demo Works", "Archived Company Role", "REMOVED", 12),
)

POST_SPECS = (
    ("maya.student@careerconnect.test", "I have started documenting the decisions behind my latest portfolio project.", "PUBLIC", "ACTIVE"),
    ("liam.student@careerconnect.test", "What small habit has made the biggest difference in your learning?", "PUBLIC", "ACTIVE"),
    ("aisha.student@careerconnect.test", "I am sharing a short dashboard project and would value feedback.", "PUBLIC", "ACTIVE"),
    ("noah.student@careerconnect.test", "A good code review is a chance to help the whole team improve.", "PUBLIC", "ACTIVE"),
    ("priya.student@careerconnect.test", "Today I practiced making a form easier to use with a keyboard.", "PUBLIC", "ACTIVE"),
    ("omar.student@careerconnect.test", "Looking forward to connecting with more people working in QA.", "PUBLIC", "ACTIVE"),
    ("olivia.recruiter@careerconnect.test", "Our team is meeting candidates for several early-career roles.", "PUBLIC", "ACTIVE"),
    ("ethan.employer@careerconnect.test", "We are building a welcoming team and learning from every release.", "PUBLIC", "ACTIVE"),
    ("maya.student@careerconnect.test", "Private planning note: review the draft before sharing it.", "PRIVATE", "ACTIVE"),
    ("liam.student@careerconnect.test", "Private note for testing author-only visibility.", "PRIVATE", "ACTIVE"),
    ("aisha.student@careerconnect.test", "This removed post is kept as a moderation test record.", "PUBLIC", "REMOVED"),
    ("noah.student@careerconnect.test", "This deleted post is kept as a deletion-state test record.", "PUBLIC", "DELETED"),
)

ARTICLE_SPECS = (
    ("A Practical Guide to Your First Portfolio", "PUBLISHED", "Career Guidance"),
    ("Writing Project Notes That Tell a Story", "PUBLISHED", "Portfolio Building"),
    ("A Calm Approach to Technical Interviews", "PUBLISHED", "Interview Skills"),
    ("How to Learn from a Code Review", "PUBLISHED", "Engineering"),
    ("Planning a Small Product Experiment", "DRAFT", "Career Guidance"),
    ("A Checklist for Accessible Interfaces", "DRAFT", "Engineering"),
    ("Questions to Ask Before Applying", "DRAFT", "Interview Skills"),
    ("An Earlier Version of My Portfolio Guide", "UNPUBLISHED", "Portfolio Building"),
    ("Notes from a Previous Interview Cycle", "UNPUBLISHED", "Interview Skills"),
    ("Building a Study Routine That Lasts", "REMOVED", "Career Guidance"),
    ("A Removed Example About Hiring", "REMOVED", "Engineering"),
    ("Archived Notes on Workplace Collaboration", "REMOVED", "Workplace"),
)

APPLICATION_SPECS = (
    ("northstar-open-1", "liam.student@careerconnect.test", "SUBMITTED"),
    ("pixelforge-open-1", "aisha.student@careerconnect.test", "SUBMITTED"),
    ("bluepeak-open-1", "noah.student@careerconnect.test", "SUBMITTED"),
    ("northstar-open-2", "liam.student@careerconnect.test", "UNDER_REVIEW"),
    ("pixelforge-open-2", "noah.student@careerconnect.test", "UNDER_REVIEW"),
    ("cedar-open-1", "aisha.student@careerconnect.test", "UNDER_REVIEW"),
    ("northstar-open-3", "omar.student@careerconnect.test", "SHORTLISTED"),
    ("pixelforge-closed", "priya.student@careerconnect.test", "SHORTLISTED"),
    ("bluepeak-closed", "liam.student@careerconnect.test", "SHORTLISTED"),
    ("northstar-open-1", "noah.student@careerconnect.test", "ACCEPTED"),
    ("cedar-closed", "omar.student@careerconnect.test", "ACCEPTED"),
    ("bluepeak-open-1", "priya.student@careerconnect.test", "ACCEPTED"),
    ("northstar-open-2", "aisha.student@careerconnect.test", "REJECTED"),
    ("pixelforge-open-1", "omar.student@careerconnect.test", "REJECTED"),
    ("cedar-removed", "liam.student@careerconnect.test", "REJECTED"),
    ("northstar-open-3", "priya.student@careerconnect.test", "WITHDRAWN"),
    ("pixelforge-open-2", "omar.student@careerconnect.test", "WITHDRAWN"),
    ("cedar-open-1", "liam.student@careerconnect.test", "WITHDRAWN"),
)


def ensure_demo_file(path, content):
    if not default_storage.exists(path):
        default_storage.save(path, ContentFile(content))
    return path


def make_demo_image():
    image = Image.new("RGB", (720, 420), "#dce8f5")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 285, 720, 420), fill="#1d3557")
    draw.ellipse((500, 35, 665, 200), fill="#e9a23b")
    draw.text((40, 315), "CareerConnect demo image", fill="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def make_demo_pdf(label):
    safe_label = label.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = (
        "BT /F1 18 Tf 54 740 Td (CareerConnect demo resume) Tj "
        "0 -32 Td /F1 12 Tf (" + safe_label + ") Tj ET"
    ).encode("ascii")
    objects = (
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n"
        + stream + b"\nendstream",
    )
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)


def build_demo_files():
    image_path = ensure_demo_file("demo/seed-demo.png", make_demo_image())
    resumes = {}
    for email, first_name, last_name, _, _ in USER_SPECS[:8]:
        owner_slug = slugify(email.split("@", 1)[0])
        for label in ("Primary Resume", "Project Resume"):
            file_path = f"resumes/demo/{owner_slug}-{slugify(label)}.pdf"
            ensure_demo_file(file_path, make_demo_pdf(f"{first_name} {last_name} - {label}"))
            resumes[(email, label)] = file_path
    return image_path, resumes


def seed_users(image_path):
    User = get_user_model()
    users = {}
    for user_spec, profile_spec in zip(USER_SPECS, PROFILE_SPECS):
        email, first_name, last_name, account_status, is_admin = user_spec
        display_name, headline, bio = profile_spec
        user, _ = User.objects.update_or_create(
            email=email,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "account_status": account_status,
                "is_active": True,
                "is_staff": is_admin,
                "is_superuser": is_admin,
            },
        )
        user.set_password(DEMO_PASSWORD)
        user.save(update_fields=("password",))
        user.profile.display_name = display_name
        user.profile.headline = headline
        user.profile.bio = bio
        user.profile.avatar = image_path
        user.profile.save(update_fields=("display_name", "headline", "bio", "avatar"))
        users[email] = user
    return users


def seed_companies(users):
    companies = {}
    for name, slug, status in COMPANY_SPECS:
        company, _ = Company.objects.update_or_create(
            slug=slug,
            defaults={"name": name, "status": status},
        )
        companies[name] = company

    membership_specs = (
        ("Northstar Labs", "maya.student@careerconnect.test", "OWNER", "ACTIVE"),
        ("Northstar Labs", "olivia.recruiter@careerconnect.test", "RECRUITER", "ACTIVE"),
        ("Northstar Labs", "liam.student@careerconnect.test", "RECRUITER", "PENDING"),
        ("PixelForge Studio", "ethan.employer@careerconnect.test", "OWNER", "ACTIVE"),
        ("PixelForge Studio", "aisha.student@careerconnect.test", "RECRUITER", "ACTIVE"),
        ("PixelForge Studio", "omar.student@careerconnect.test", "RECRUITER", "PENDING"),
        ("BluePeak Systems", "noah.student@careerconnect.test", "OWNER", "ACTIVE"),
        ("BluePeak Systems", "olivia.recruiter@careerconnect.test", "RECRUITER", "REVOKED"),
        ("Cedar Analytics", "priya.student@careerconnect.test", "OWNER", "ACTIVE"),
        ("Cedar Analytics", "maya.student@careerconnect.test", "RECRUITER", "PENDING"),
        ("Restricted Demo Co", "ethan.employer@careerconnect.test", "OWNER", "ACTIVE"),
        ("Removed Demo Works", "maya.student@careerconnect.test", "OWNER", "ACTIVE"),
    )
    for company_name, email, role, status in membership_specs:
        CompanyMembership.objects.update_or_create(
            company=companies[company_name],
            user=users[email],
            defaults={"role": role, "status": status},
        )
    return companies


def seed_jobs(companies):
    jobs = {}
    now = timezone.now()
    for key, company_name, title, status, deadline_offset in JOB_SPECS:
        job, _ = Job.objects.update_or_create(
            company=companies[company_name],
            title=title,
            defaults={
                "description": (
                    f"{title} at {company_name}. Work with a supportive team, "
                    "contribute to practical projects, and share what you learn. "
                    "This listing is demo content for testing search, details, "
                    "employer workflows, and application states."
                ),
                "location": ("Remote", "Dhaka / Hybrid", "Chattogram", "London / Remote")[
                    len(jobs) % 4
                ],
                "status": status,
                "deadline": now + timedelta(days=deadline_offset),
            },
        )
        jobs[key] = job
    return jobs


def seed_networking(users, image_path):
    posts = []
    for email, body, visibility, status in POST_SPECS:
        post, _ = Post.objects.update_or_create(
            author=users[email],
            body=body,
            defaults={"visibility": visibility, "status": status},
        )
        posts.append(post)
    for post in (posts[0], posts[2], posts[6], posts[7]):
        PostImage.objects.get_or_create(
            post=post,
            order=0,
            defaults={"image": image_path},
        )

    follow_specs = (
        (0, 1), (0, 2), (1, 0), (1, 3), (2, 0), (2, 4),
        (3, 1), (3, 5), (4, 0), (4, 2), (5, 6), (6, 7),
    )
    active_users = [users[spec[0]] for spec in USER_SPECS[:8]]
    for follower_index, followed_index in follow_specs:
        Follow.objects.get_or_create(
            follower=active_users[follower_index],
            followed=active_users[followed_index],
        )

    like_specs = (
        (1, 0), (2, 0), (3, 0), (0, 1), (2, 1), (4, 1),
        (0, 2), (1, 2), (5, 2), (0, 3), (2, 3), (6, 3),
        (1, 4), (3, 4), (5, 4), (0, 6), (2, 6), (7, 6),
    )
    for user_index, post_index in like_specs:
        Like.objects.get_or_create(user=active_users[user_index], post=posts[post_index])

    comment_specs = (
        (1, 0, "The project context makes this especially useful."),
        (2, 0, "I like the emphasis on explaining decisions."),
        (3, 1, "A weekly review has helped me stay consistent."),
        (4, 1, "Thanks for asking this; I am curious too."),
        (0, 2, "The dashboard is clear and easy to follow."),
        (5, 2, "Would love to see how you handled the data."),
        (1, 3, "Constructive reviews make a big difference."),
        (2, 3, "Agreed, asking questions first helps."),
        (3, 4, "Keyboard testing catches issues quickly."),
        (6, 4, "Great reminder to include accessibility early."),
        (0, 5, "Quality work is a team effort."),
        (4, 5, "Good luck with the connections."),
        (2, 6, "I would be interested in learning more."),
        (7, 6, "Thanks for sharing the opportunity."),
        (1, 7, "Looking forward to seeing what the team ships."),
        (4, 7, "A supportive environment matters."),
        (3, 0, "I will try this structure for my next project."),
        (5, 2, "The notes about the process are helpful."),
    )
    for user_index, post_index, body in comment_specs:
        Comment.objects.get_or_create(
            author=active_users[user_index],
            post=posts[post_index],
            body=body,
        )
    return posts


def seed_articles(users, image_path):
    category_specs = (
        ("Career Guidance", "career-guidance"),
        ("Portfolio Building", "portfolio-building"),
        ("Interview Skills", "interview-skills"),
        ("Engineering", "engineering"),
        ("Workplace", "workplace"),
    )
    categories = {}
    for name, slug in category_specs:
        category, _ = ArticleCategory.objects.update_or_create(
            slug=slug,
            defaults={"name": name},
        )
        categories[name] = category

    tag_specs = (
        ("Early Career", "early-career"),
        ("Portfolio", "portfolio"),
        ("Interview", "interview"),
        ("Engineering", "engineering"),
        ("Accessibility", "accessibility"),
        ("Job Search", "job-search"),
        ("Learning", "learning"),
        ("Communication", "communication"),
        ("Research", "research"),
        ("Design", "design"),
        ("Testing", "testing"),
        ("Career Growth", "career-growth"),
        ("Product", "product"),
        ("Teamwork", "teamwork"),
        ("Wellbeing", "wellbeing"),
    )
    tags = {}
    for name, slug in tag_specs:
        tag, _ = Tag.objects.update_or_create(slug=slug, defaults={"name": name})
        tags[name] = tag

    authors = tuple(spec[0] for spec in USER_SPECS[:6])
    articles = []
    now = timezone.now()
    for index, (title, status, category_name) in enumerate(ARTICLE_SPECS):
        slug = slugify(title)
        article, _ = Article.objects.update_or_create(
            slug=slug,
            defaults={
                "author": users[authors[index % len(authors)]],
                "title": title,
                "body": (
                    f"{title} starts with a clear goal and a manageable next step. "
                    "Collect a few examples, write down the decisions you made, "
                    "and explain what you would improve next time. Specific "
                    "context helps readers understand both the result and the "
                    "work behind it. Keep the advice practical, honest, and easy "
                    "to apply."
                ),
                "excerpt": f"Demo article for testing the {category_name.lower()} topic.",
                "cover_image": image_path if index < 4 else "",
                "category": categories[category_name],
                "status": status,
                "published_at": now - timedelta(days=index)
                if status == Article.Status.PUBLISHED
                else None,
            },
        )
        selected_tags = list(tags.values())[index % 10 : index % 10 + 3]
        if index == 0:
            selected_tags = list(tags.values())[:5]
        article.tags.set(selected_tags)
        articles.append(article)

    bookmark_specs = (
        (0, 0), (1, 0), (2, 1), (3, 1), (4, 2),
        (5, 2), (0, 3), (2, 3), (6, 0), (7, 1),
    )
    readers = [users[spec[0]] for spec in USER_SPECS[:8]]
    for user_index, article_index in bookmark_specs:
        Bookmark.objects.get_or_create(
            user=readers[user_index],
            article=articles[article_index],
        )
    return articles


def seed_recruitment(users, jobs, resumes_by_user):
    resume_records = {}
    for user_spec in USER_SPECS[:8]:
        email = user_spec[0]
        user = users[email]
        for index, label in enumerate(("Primary Resume", "Project Resume")):
            resume, _ = Resume.objects.update_or_create(
                owner=user,
                label=label,
                defaults={
                    "file": resumes_by_user[(email, label)],
                    "is_default": index == 0,
                },
            )
            resume_records[(email, label)] = resume

    for index, (job_key, email, status) in enumerate(APPLICATION_SPECS):
        resume_label = "Project Resume" if index % 2 else "Primary Resume"
        application, _ = JobApplication.objects.update_or_create(
            job=jobs[job_key],
            applicant=users[email],
            defaults={
                "resume": resume_records[(email, resume_label)],
                "cover_letter": (
                    f"I am interested in {jobs[job_key].title}. "
                    "My experience and project work are a good match for this role."
                ),
                "status": status,
            },
        )
        if status == JobApplication.Status.SUBMITTED:
            continue

        company_owner = CompanyMembership.objects.filter(
            company=jobs[job_key].company,
            role=CompanyMembership.Role.OWNER,
        ).first()
        employer = company_owner.user if company_owner else users["admin@careerconnect.test"]
        transitions = {
            JobApplication.Status.UNDER_REVIEW: (
                (JobApplication.Status.SUBMITTED, JobApplication.Status.UNDER_REVIEW, employer),
            ),
            JobApplication.Status.SHORTLISTED: (
                (JobApplication.Status.SUBMITTED, JobApplication.Status.UNDER_REVIEW, employer),
                (JobApplication.Status.UNDER_REVIEW, JobApplication.Status.SHORTLISTED, employer),
            ),
            JobApplication.Status.ACCEPTED: (
                (JobApplication.Status.SUBMITTED, JobApplication.Status.UNDER_REVIEW, employer),
                (JobApplication.Status.UNDER_REVIEW, JobApplication.Status.ACCEPTED, employer),
            ),
            JobApplication.Status.REJECTED: (
                (JobApplication.Status.SUBMITTED, JobApplication.Status.UNDER_REVIEW, employer),
                (JobApplication.Status.UNDER_REVIEW, JobApplication.Status.REJECTED, employer),
            ),
            JobApplication.Status.WITHDRAWN: (
                (JobApplication.Status.SUBMITTED, JobApplication.Status.WITHDRAWN, users[email]),
            ),
        }
        for previous_status, new_status, changed_by in transitions[status]:
            ApplicationStatusHistory.objects.get_or_create(
                application=application,
                previous_status=previous_status,
                new_status=new_status,
                changed_by=changed_by,
            )


@transaction.atomic
def main():
    image_path, resumes_by_user = build_demo_files()
    users = seed_users(image_path)
    companies = seed_companies(users)
    jobs = seed_jobs(companies)
    posts = seed_networking(users, image_path)
    articles = seed_articles(users, image_path)
    seed_recruitment(users, jobs, resumes_by_user)

    print(
        "Demo seed complete. Current database totals: "
        f"{get_user_model().objects.filter(email__endswith='@careerconnect.test').count()} users, "
        f"{Company.objects.count()} companies, {CompanyMembership.objects.count()} memberships, "
        f"{Job.objects.count()} jobs, {Resume.objects.count()} resumes, "
        f"{JobApplication.objects.count()} applications, "
        f"{ApplicationStatusHistory.objects.count()} application history records, "
        f"{len(posts)} posts, {Follow.objects.count()} follows, "
        f"{Like.objects.count()} likes, {Comment.objects.count()} comments, "
        f"{len(articles)} articles, {ArticleCategory.objects.count()} categories, "
        f"{Tag.objects.count()} tags, and {Bookmark.objects.count()} bookmarks."
    )


if __name__ == "__main__":
    main()
