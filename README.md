# CareerConnect

**A Django platform for professional networking, publishing, and recruitment.**

![Django 6.1](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PostgreSQL 19](https://img.shields.io/badge/PostgreSQL-19-4169E1?logo=postgresql&logoColor=white)
![Bootstrap 5.3](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)

CareerConnect brings a social feed, long-form articles, and a job board together. Members can share updates, follow other members, publish and bookmark articles, and apply for jobs with a saved resume. Company members can review applications and track status history.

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
- Organize articles with categories and up to five tags.
- Add cover images and bookmark published articles.

### Recruitment

- Browse open jobs and apply with a saved resume and optional cover letter.
- Create a company and become its owner.
- Active company members can review applications and update their status.
- Application status changes are recorded in a history.

### Current limitations

Job creation and editing, resume uploads, and company membership management are not available in the UI. Demo data for these features can be created with `seed_demo.py` or through the Django shell. Company roles currently do not have different permissions. Password reset, login rate limiting, and private resume downloads are also not implemented.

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
| `maya.student@careerconnect.test`     | Candidate; owner of Northstar Labs    |
| `liam.student@careerconnect.test`     | Candidate                             |
| `aisha.student@careerconnect.test`    | Candidate; admin at PixelForge Studio |
| `noah.student@careerconnect.test`     | Candidate; owner of BluePeak Systems  |
| `priya.student@careerconnect.test`    | Candidate; owner of Cedar Analytics   |
| `omar.student@careerconnect.test`     | Candidate                             |
| `olivia.recruiter@careerconnect.test` | Recruiter at Northstar Labs           |
| `ethan.employer@careerconnect.test`   | Owner of PixelForge Studio            |
| `ivy.suspended@careerconnect.test`    | Suspended account; login is refused   |
| `deactivated.user@careerconnect.test` | Deactivated account; login is refused |
| `admin@careerconnect.test`            | Django administrator at `/admin/`   |

The seed data includes jobs in different states, companies with different access states, and applications across the status workflow.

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
| `/`                                         | Redirect to the feed        | Public                |
| `/accounts/register/`, `/accounts/login/` | Register or sign in         | Public                |
| `/accounts/profile/<email>/`                | View a member profile       | Public                |
| `/feed/`                                    | View the networking feed    | Signed in             |
| `/articles/`, `/articles/<slug>/`         | Browse and read articles    | Public                |
| `/articles/create/`                         | Create an article           | Signed in             |
| `/jobs/`, `/jobs/<id>/`                   | Browse jobs and job details | Public                |
| `/jobs/<id>/apply/`                         | Apply for a job             | Signed in             |
| `/jobs/c/create/`                           | Create a company            | Signed in             |
| `/jobs/c/<slug>/jobs/`                      | Employer job dashboard      | Active company member |
| `/jobs/c/<slug>/applications/<id>/`         | Review an application       | Active company member |
| `/admin/`                                   | Django administration       | Staff                 |

## Engineering notes

- Job applications are created within a database transaction, with a row lock and a uniqueness constraint preventing duplicate applications for the same job and candidate.
- Application status changes and their audit history are written together within a transaction.
- A resume referenced by an application cannot be deleted while the application uses it.
- Job expiry is computed from its deadline when requested.
- Employer queries are scoped to companies where the current user has an active membership.

## Tests

Run the test suite with:

```bash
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

- Job posting and editing for company members
- Resume upload and management
- Different permissions for Owner, Admin, and Recruiter roles
- Password reset and password change
- Login rate limiting
- Private, access-checked resume downloads
- Automated test runs in CI

## License

No license has been selected yet. All rights are reserved by the author. 

## Maintainer

Built by [LogicByte](https://github.com/LogicByte).
