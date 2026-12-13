# CareerConnect

### A unified professional networking, publishing, and recruitment platform.

![Django 6.1](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)
![PostgreSQL 19](https://img.shields.io/badge/PostgreSQL-19-4169E1?logo=postgresql&logoColor=white)
![Bootstrap 5](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)

## 📌 About the Project

CareerConnect brings professional networking and a social feed together with long-form publishing, giving members one place to share work, ideas, and career updates. It also includes a transactional job board where candidates apply with saved resumes and employers review applications through a company dashboard.

## ✨ Key Features

- **Custom authentication:** Email-based custom user model, account status, password validation, and an editable public profile.
- **Networking feed:** Follow members, publish text and image posts, like posts, and comment; feed queries use joins, prefetching, and aggregate counts to avoid per-row database lookups.
- **Transactional job applications:** Apply with a saved resume and optional cover letter, with duplicate applications prevented and application status changes recorded.
- **Employer dashboard:** Create a company, manage its job listings, review candidate applications, and track status history. Employer views require an active company membership.
- **Articles and blogging:** Create and edit your own articles, save drafts, organize by category, add up to five tags, and bookmark published articles. Only published articles appear in public listings.
- **Company access control:** Memberships carry `OWNER`, `ADMIN`, or `RECRUITER` roles. Employer endpoints currently check for active membership; they do not yet apply different permissions per role.

## 🏗️ Architecture & Engineering Decisions

- **Concurrency control:** Job applications are created inside `transaction.atomic()` while the job row is locked with `select_for_update()`. This serializes competing submissions for the same job; a database uniqueness constraint also enforces one application per candidate and job. Application status updates lock the application row and persist the status history in the same transaction.
- **Derived job state:** A job's expired state is calculated from its deadline at request time. It is not stored as a separate database status.
- **Resume reference protection:** Each application references the selected `Resume` row. `on_delete=PROTECT` prevents deleting a resume while an application references it; the uploaded file itself is not versioned or made immutable.
- **Database query efficiency:** The networking feed uses `select_related()` for authors, `annotate()` for like and comment counts, and `prefetch_related()` for images and recent comments.
- **Authorization and validation:** The custom user model uses email as its login identifier. Views validate submitted forms server-side, employer application queries are scoped to companies where the viewer has an active membership, and content querysets restrict access to non-public records.

## 🧰 Tech Stack

| Area | Technologies |
| --- | --- |
| Backend | Django 6.1, Python 3.14 |
| Database | PostgreSQL 19, `psycopg2-binary` |
| Frontend | Django templates, Bootstrap 5.3, custom CSS, vanilla JavaScript through Bootstrap's bundle |
| Developer tools | Git, GitHub, `python-dotenv` |

## 🚀 Local Setup

### Prerequisites

- Python 3.14
- PostgreSQL 19, with a database and role available for the application
- Git

### Install and configure

1. Clone the repository and enter the project directory:

   ```bash
   git clone https://github.com/LogicByte/Carrier-Connect.git
   cd Carrier-Connect
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   ```

   Windows PowerShell:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   macOS or Linux:

   ```bash
   source .venv/bin/activate
   ```

3. Install the project dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Create a `.env` file in the repository root with the PostgreSQL connection details:

   ```dotenv
   DB_NAME=careerconnect
   DB_USER=postgres
   DB_PASSWORD=replace-with-your-local-password
   DB_HOST=localhost
   DB_PORT=5432
   ```

   Create the `careerconnect` database and ensure the values above match your PostgreSQL setup. `.env` is ignored by Git; do not commit real credentials.

5. Apply database schema migrations, then populate the local demo records:

   ```bash
   python manage.py migrate
   python seed_demo.py
   ```

   Migrations create or update database tables. The seed script adds or refreshes
   only its named demo records; it does not erase unrelated records. Running it
   again is safe. It also creates a demo PNG and PDF files under `media/`.

6. Check the project and start the development server:

   ```bash
   python manage.py check
   python manage.py runserver
   ```

   Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The root redirects to the networking feed. Run the tests with:

   ```bash
   python manage.py test
   ```

### Demo accounts

The seed script sets the following shared password each time it runs:
`CareerConnectDemo123!`. These are local-only accounts; seeding resets these
accounts' passwords and demo profile/status fields.

| Email | Use |
| --- | --- |
| `maya.student@careerconnect.test` | Candidate; Northstar Labs owner |
| `liam.student@careerconnect.test` | Candidate |
| `aisha.student@careerconnect.test` | Candidate; PixelForge Studio admin |
| `noah.student@careerconnect.test` | Candidate; BluePeak Systems owner |
| `priya.student@careerconnect.test` | Candidate; Cedar Analytics owner |
| `omar.student@careerconnect.test` | Candidate |
| `olivia.recruiter@careerconnect.test` | Recruiter at Northstar Labs |
| `ethan.employer@careerconnect.test` | PixelForge Studio owner |
| `ivy.suspended@careerconnect.test` | Suspended-account test |
| `deactivated.user@careerconnect.test` | Deactivated-account test |
| `admin@careerconnect.test` | Local Django administrator |

### Updating the database

When model fields or tables change, generate and apply migrations:

```powershell
python manage.py makemigrations
python manage.py migrate
```

For regular development data refreshes, do not make a migration; run:

```powershell
python seed_demo.py
```

To change the sample records, edit the corresponding `*_SPECS` data in
`seed_demo.py` and run the script again. For a one-off manual change, use
`python manage.py shell` and Django's model APIs. Changing a model's fields is
different: edit the model, run `makemigrations`, then `migrate`.

The seed provides sample users, profiles, posts, follows, likes, comments,
articles, bookmarks, companies, memberships, jobs in every status, resumes,
applications in every status, and application history. To log into the Django
admin, first apply migrations and then use the seeded administrator account.

Do not use these example credentials or the development server configuration in production. The project settings currently use development defaults and should be hardened before deployment.

## 🗂️ Project Structure

```text
CareerConnect/
├── accounts/       # Email-based custom user, profile, registration, and login
├── networking/     # Feed, posts, images, follows, likes, and comments
├── recruitment/    # Companies, memberships, jobs, resumes, and applications
├── articles/       # Articles, categories, tags, and bookmarks
├── config/         # Django settings and root URL configuration
├── templates/      # Shared base template and app pages
├── static/         # Shared stylesheet and frontend assets
├── seed_demo.py    # Idempotent local demo data setup
├── requirements.txt
└── manage.py
```

## 🖼️ Screenshots

Replace these placeholders with screenshots from the running application. Add the image files to `docs/screenshots/` or update the paths to match where you keep them.

![Networking feed](docs/screenshots/feed.png)

![Article list](docs/screenshots/articles.png)

![Employer dashboard](docs/screenshots/employer-dashboard.png)

![Application review](docs/screenshots/application-detail.png)

## ⚖️ License & Contact

### MIT License placeholder

Replace `[YEAR]` and `[COPYRIGHT HOLDER]` before publishing a `LICENSE` file.

```text
MIT License

Copyright (c) [YEAR] [COPYRIGHT HOLDER]

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Maintainer and project profile: [LogicByte on GitHub](https://github.com/LogicByte). Replace this link with your personal profile if you prefer.
