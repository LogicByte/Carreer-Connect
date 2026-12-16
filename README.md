# CareerConnect

**A Django platform for professional networking, articles, and early-career recruitment.**

![Django 6.1](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-supported-4169E1?logo=postgresql&logoColor=white)
![Bootstrap 5.3](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)

CareerConnect brings a member feed, article publishing, and a job board into one app. Visitors can browse articles and search jobs. Members can connect, publish and save articles, and apply to jobs. Employers manage companies, job listings, and applications through company workspaces.

## Screenshots

### Networking feed

![CareerConnect networking feed](image/README/1797232109463.png)

### Job board

![CareerConnect job board](image/README/1797232196121.png)

### Member profile

![CareerConnect member profile](image/README/1797232221516.png)

### Articles

![CareerConnect articles](image/README/1797232246116.png)

## Features

### Accounts and networking

- Register and sign in with an email address. Accounts can be active, suspended, or deactivated.
- View and edit member profiles; follow other members.
- Share public or private text posts with up to four validated images, like posts, and comment.
- Delete your own posts. Deleted posts are hidden from the feed and profile while retained with their related records.

### Articles

- Create and edit articles; save drafts or publish them.
- Create a category and tags while writing. New categories and tags are shared with the community.
- Choose up to five tags per article.
- Search published articles by title, excerpt, body text, or tag, and browse by category.
- Published articles with three or more comments are featured automatically on the homepage.
- Bookmark published articles, view your saved articles at `/articles/bookmarks/`, and comment on articles.
- Delete your own articles. Deletion also removes associated comments and bookmarks, and deletes the cover image file.

### Recruitment

- Search open jobs by title, company, location, or description.
- Apply using a saved resume and an optional cover letter. Duplicate applications are prevented.
- Create a company or request to join an existing company. An Owner approves requests and manages membership roles.
- Active Owners and Recruiters can create, edit, and close jobs and review applications.
- Application status changes are recorded in a history.

### Current limitations

- The app has no UI for uploading or managing resumes. Applicants can select resumes already associated with their account; demo resumes are created by the seed script.
- Private resume downloads are not available in the UI.
- Password reset and login rate limiting are not implemented.

## Technology

| Area | Technology |
| --- | --- |
| Backend | Python 3.14, Django 6.1 |
| Database | PostgreSQL, `psycopg2-binary` |
| Frontend | Django templates, Bootstrap 5.3, custom CSS |
| Images | Pillow |
| Static files | WhiteNoise |
| Configuration | Environment variables, `python-dotenv` |

Pinned Python dependencies are listed in [`requirements.txt`](requirements.txt). The deployment manifest currently targets Python 3.14.10.

## Getting started

### Requirements

- Python 3.14
- PostgreSQL
- Git

### 1. Clone the repository

The repository name in this command matches the current Git remote.

```bash
git clone https://github.com/LogicByte/Carreer-Connect.git
cd Carreer-Connect
```

### 2. Create an environment and install dependencies

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 3. Create a PostgreSQL database

Create a database and make sure the database role configured below can connect to it. For example, from `psql`:

```sql
CREATE DATABASE careerconnect;
```

### 4. Configure environment variables

Create a `.env` file in the project root. Keep it private and do not commit it. `DJANGO_SECRET_KEY` is required.

```dotenv
DJANGO_SECRET_KEY=replace-with-a-new-random-secret
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=careerconnect
DB_USER=postgres
DB_PASSWORD=your-local-postgres-password
DB_HOST=localhost
DB_PORT=5432
```

`DJANGO_DEBUG` defaults to `False`. Use `True` only for local development. `DJANGO_ALLOWED_HOSTS` defaults to `localhost,127.0.0.1`. Change the database values if your local PostgreSQL setup uses different credentials.

### 5. Set up and run the app

```bash
python manage.py migrate
python seed_demo.py
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The homepage shows featured articles and links to articles and jobs. The networking feed is at `/feed/`.

`seed_demo.py` creates or refreshes demo records and writes sample images and PDFs into `media/`. It resets the seeded accounts to the shared demo password each time it runs. Use it only with a local, disposable database; never run it against shared or production data.

## Demo accounts

All seeded accounts use the password `CareerConnectDemo123!`. These credentials are for local demonstrations only.

| Email | Demo role |
| --- | --- |
| `maya.student@careerconnect.test` | Candidate; Owner of Northstar Labs; pending Cedar Analytics request |
| `liam.student@careerconnect.test` | Candidate; pending Northstar Labs request |
| `aisha.student@careerconnect.test` | Candidate; Recruiter at PixelForge Studio |
| `noah.student@careerconnect.test` | Candidate; Owner of BluePeak Systems |
| `priya.student@careerconnect.test` | Candidate; Owner of Cedar Analytics |
| `omar.student@careerconnect.test` | Candidate; pending PixelForge Studio request |
| `olivia.recruiter@careerconnect.test` | Recruiter at Northstar Labs |
| `ethan.employer@careerconnect.test` | Owner of PixelForge Studio |
| `ivy.suspended@careerconnect.test` | Suspended account; sign-in is refused |
| `deactivated.user@careerconnect.test` | Deactivated account; sign-in is refused |
| `admin@careerconnect.test` | Django administrator at `/admin/` |

The seed data includes published, draft, unpublished, and removed articles with bookmarks; social posts with likes and comments; open, draft, closed, expired, and removed jobs; company memberships in different states; and applications across the status workflow. Article comments can be added through the app and count toward automatic homepage featuring.

## Project structure

```text
Carreer-Connect/
├── accounts/       # Custom user, profiles, registration, login
├── networking/     # Feed, posts, images, likes, comments, follows
├── recruitment/    # Companies, jobs, resumes, applications, history
├── articles/       # Articles, categories, tags, comments, bookmarks
├── config/         # Django settings and URL configuration
├── templates/      # Shared layout and app templates
├── static/         # Shared CSS and JavaScript
├── image/README/   # README screenshots
├── seed_demo.py    # Local demo data
├── requirements.txt
└── manage.py
```

Uploaded and generated files are stored in `media/`. The `.gitignore` excludes media, local databases, static build output, and local environment files.

## Main routes

| Route | Purpose | Access |
| --- | --- | --- |
| `/` | Homepage and featured articles | Public |
| `/accounts/register/`, `/accounts/login/` | Register or sign in | Public |
| `/accounts/profile/<email>/` | View a member profile | Public |
| `/accounts/profile/edit/` | Edit your profile | Signed in |
| `/feed/` | View the networking feed | Signed in |
| `/feed/posts/create/` | Create a post | Signed in |
| `/articles/` | Search and browse published articles | Public |
| `/articles/create/` | Create an article | Signed in |
| `/articles/<slug>/` | Read an article | Public for published articles; author can view their own |
| `/articles/bookmarks/` | View your saved articles | Signed in |
| `/jobs/` | Search open jobs | Public |
| `/jobs/<id>/` | View a job | Public |
| `/jobs/<id>/apply/` | Apply for a job | Signed in |
| `/jobs/companies/` | View companies and request membership | Signed in |
| `/jobs/c/create/` | Create a company | Signed in |
| `/jobs/c/<slug>/jobs/` | Company jobs and applications | Active Owner or Recruiter |
| `/admin/` | Django administration | Staff |

## Engineering notes

- Job applications are created in a database transaction. A uniqueness constraint prevents duplicate applications by the same candidate for the same job.
- Application status updates and their history are saved together.
- Company actions are restricted to active members with the required role.
- Job expiry is calculated from its deadline. Closed jobs are retained with their application history.
- Article editing uses a version check to reject stale updates. Article deletion checks ownership and version, then removes related comments and bookmarks.
- Adding tags to an article is limited to five, with the article row locked to protect the limit during concurrent updates.
- Post deletion is an owner-only status change. Deleted posts no longer appear in the feed or profile.

## Checks and tests

Run Django's configuration check with:

```bash
python manage.py check
```

Run the automated test suite with:

```bash
python manage.py test
```

The PostgreSQL role used for tests needs permission to create a temporary test database. To build static assets for deployment:

```bash
python manage.py collectstatic --noinput
```

## Security and deployment

The app defaults to `DEBUG=False` and requires `DJANGO_SECRET_KEY`. The included Render configuration provides PostgreSQL and builds static assets before starting Gunicorn. Review the deployment environment, allowed hosts, HTTPS, secure cookies, email, and resume access before using the app with real users.

Before deploying, configure production environment variables and run:

```bash
python manage.py check --deploy
```

Never use the demo seed script or demo credentials in a shared or production environment.

## License

No license has been selected yet. All rights are reserved by the author.

## Maintainer

Built by [LogicByte](https://github.com/LogicByte).
