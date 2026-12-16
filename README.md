# CareerConnect

**A Django platform for professional networking, publishing, and recruitment.**

![Django 6.1](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PostgreSQL 19](https://img.shields.io/badge/PostgreSQL-19-4169E1?logo=postgresql&logoColor=white)
![Bootstrap 5.3](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)

CareerConnect brings a social feed, long-form articles, and a job board together. The homepage automatically features published articles with at least three comments; visitors can search article titles, excerpts, body text, and tags, browse by category, and search open jobs by title, company, or location. Members can share updates, follow other members, publish, bookmark, and comment on articles, and apply for jobs with a saved resume. Company members can review applications and track status history.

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

- Email-based custom user model, registration, login, and account status checks.
- Public member profiles with editable profile details.
- Follow members and share public or private text posts with up to four validated images.
- Like posts and add comments.

### Articles

- Create, edit, and save article drafts before publishing.
- Search article titles, excerpts, body text, and tags; browse by category. Published articles with at least three comments are featured automatically.
- Organize articles with categories and up to five tags.
- Add cover images, bookmark published articles, and comment on published articles.

### Recruitment

- Search open jobs by title, company, or location and apply with a saved resume and optional cover letter.
- Create a company and become its owner.
- Request to join a company; its owner approves the request and assigns a role.
- Owners manage company memberships. Active Owners and Recruiters manage that company's jobs and applications.
- Create, edit, draft, publish, and close jobs from the employer dashboard. Closing a job preserves its application history.
- Company dashboards and job actions are scoped to active membership in that company.
- Application status changes are recorded in a history.

### Current limitations

Resume uploads and private resume downloads are not available in the UI. Demo data for job listings, company memberships, and applications can be created with `seed_demo.py` or through the Django shell. Password reset and login rate limiting are also not implemented.

## Technology

| Area             | Technology                                  |
| ---------------- | ------------------------------------------- |
| Backend          | Python 3.14, Django 6.1                     |
| Database         | PostgreSQL 19, `psycopg2-binary`          |
| Frontend         | Django templates, Bootstrap 5.3, custom CSS |
| Image processing | Pillow                                      |
| Configuration    | Environment variables and `python-dotenv` |

## Getting started

### Requirements

- Python 3.14
- PostgreSQL, running locally
- Git

### 1. Clone the repository

```bash
git clone https://github.com/LogicByte/Carrier-Connect.git
cd Carrier-Connect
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

Create a database named `careerconnect` and a PostgreSQL role with permission to connect to it. For example, from `psql`:

```sql
CREATE DATABASE careerconnect;
```

### 4. Configure environment variables

Create a `.env` file in the project root. Keep this file private and do not commit it. Generate a fresh Django key for your local environment.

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

`DJANGO_SECRET_KEY` is required. `DJANGO_DEBUG` defaults to `False`; set it to `True` only for local development. `DJANGO_ALLOWED_HOSTS` defaults to `localhost,127.0.0.1`. Database values shown here match the project defaults and can be adjusted for your local PostgreSQL setup.

### 5. Set up and run the application

```bash
python manage.py migrate
python seed_demo.py
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The root path redirects to the networking feed.

`seed_demo.py` creates or refreshes its own demo records and writes sample images and PDFs into `media/`. It also creates a Django administrator account with a publicly known demo password, resetting that password each time it runs. Use the seed script only with a local disposable database.

## Demo accounts

All seeded accounts use the password `CareerConnectDemo123!`. These accounts are for local demonstrations only.

| Email                                   | Demo role                             |
| --------------------------------------- | ------------------------------------- |
| `maya.student@careerconnect.test`     | Candidate; owner of Northstar Labs; pending Cedar request |
| `liam.student@careerconnect.test`     | Candidate; pending Northstar Labs request |
| `aisha.student@careerconnect.test`    | Candidate; recruiter at PixelForge Studio |
| `noah.student@careerconnect.test`     | Candidate; owner of BluePeak Systems  |
| `priya.student@careerconnect.test`    | Candidate; owner of Cedar Analytics   |
| `omar.student@careerconnect.test`     | Candidate; pending PixelForge request |
| `olivia.recruiter@careerconnect.test` | Recruiter at Northstar Labs           |
| `ethan.employer@careerconnect.test`   | Owner of PixelForge Studio            |
| `ivy.suspended@careerconnect.test`    | Suspended account; login is refused   |
| `deactivated.user@careerconnect.test` | Deactivated account; login is refused |
| `admin@careerconnect.test`            | Django administrator at `/admin/`   |

The seed data includes open, draft, closed, expired, and removed jobs; active, pending, and revoked company memberships; and applications across the status workflow. Liam has a pending Northstar Labs request, Omar has a pending PixelForge Studio request, and Maya has a pending Cedar Analytics request.

## Project structure

```text
Carrier-Connect/
├── accounts/       # Custom user, profiles, registration, login
├── networking/     # Feed, posts, images, likes, comments, follows
├── articles/       # Articles, categories, tags, bookmarks
├── recruitment/    # Companies, jobs, resumes, applications, history
├── config/         # Django settings and URL configuration
├── templates/      # Shared layout and app templates
├── static/         # Shared CSS
├── image/README/   # README screenshots
├── seed_demo.py    # Local demo data
├── requirements.txt
└── manage.py
```

Uploaded files and generated demo files are stored in `media/`, which should stay out of version control.

## Main routes

| Route                                         | Purpose                     | Access                |
| --------------------------------------------- | --------------------------- | --------------------- |
| `/`                                         | Featured articles and discovery        | Public                |
| `/accounts/register/`, `/accounts/login/` | Register or sign in         | Public                |
| `/accounts/profile/<email>/`                | View a member profile       | Public                |
| `/feed/`                                    | View the networking feed    | Signed in             |
| `/articles/`, `/articles/<slug>/`         | Search, browse, and read articles    | Public                |
| `/articles/create/`                         | Create an article           | Signed in             |
| `/jobs/`, `/jobs/<id>/`                   | Search jobs and view job details | Public                |
| `/jobs/<id>/apply/`                         | Apply for a job             | Signed in             |
| `/jobs/companies/`                          | View companies and request membership | Signed in |
| `/jobs/companies/<slug>/request/`            | Request to join a company   | Signed in             |
| `/jobs/c/create/`                           | Create a company            | Signed in             |
| `/jobs/c/<slug>/jobs/`                      | Company job and application dashboard | Active Owner or Recruiter |
| `/jobs/c/<slug>/jobs/create/`               | Create a company job        | Active Owner or Recruiter |
| `/jobs/c/<slug>/jobs/<id>/edit/`            | Edit a company job          | Active Owner or Recruiter |
| `/jobs/c/<slug>/jobs/<id>/close/`            | Close a company job         | Active Owner or Recruiter |
| `/jobs/c/<slug>/members/<id>/`              | Approve requests and manage members | Company Owner |
| `/jobs/c/<slug>/applications/<id>/`         | Review an application       | Active Owner or Recruiter |
| `/admin/`                                   | Django administration       | Staff                 |

## Engineering notes

- Job applications are created within a database transaction, with a row lock and a uniqueness constraint preventing duplicate applications for the same job and candidate.
- Application status changes and their audit history are written together within a transaction.
- A resume referenced by an application cannot be deleted while the application uses it.
- Job expiry is computed from its deadline when requested.
- Employer queries are scoped to companies where the current user has an active membership.
- The company creator becomes the initial Owner. Membership requests remain pending until an Owner approves them.
- Owners can manage company membership; active Owners and Recruiters can manage company jobs and applications.
- Company jobs are closed rather than hard-deleted so application records and status history remain available.

## Tests

Collect the manifest-based static files once, then run the test suite:

```bash
python manage.py collectstatic --noinput
python manage.py test
```

The PostgreSQL role used for testing needs permission to create a temporary test database.

## Security and deployment status

The project is intended for local development and is **not yet deployment-ready**. Django now reads `DJANGO_SECRET_KEY` from the environment, defaults `DJANGO_DEBUG` to `False`, and uses local development hosts by default. Production still requires a generated secret, `DEBUG=False`, and a restrictive `DJANGO_ALLOWED_HOSTS` value, along with deployment configuration for HTTPS, secure cookies, HSTS, email, static files, and protected resume delivery.

Before deploying, configure production settings and run:

```bash
python manage.py check --deploy
```

Never use the demo seed script or demo credentials in a shared or production environment.

## Roadmap

- Resume upload and management
- Password reset and password change
- Login rate limiting
- Private, access-checked resume downloads
- Automated test runs in CI

## License

No license has been selected yet. All rights are reserved by the author. 

## Maintainer

Built by [LogicByte](https://github.com/LogicByte).
