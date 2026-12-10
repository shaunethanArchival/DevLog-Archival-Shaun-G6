# DevLog Archival

A Django full-stack project for DevLog, a work session tracker for creators. It includes the account feature and the core feature, work session logging.

## Tech stack
- Django
- PostgreSQL
- Supabase-ready environment variables
- Django templates for frontend rendering

## Project features
- User registration with validation
- Login and logout
- Role-based dashboards for admin and member
- Profile viewing and editing
- Protected routes using Django authentication

## Core Feature: Work Session Logging

Logged-in users create projects (with optional categories) and log work sessions
with a date, duration in minutes and notes. Members see and manage only their own
records. Admins can view and manage all sessions.

- Models: Category, Project (many-to-many with Category), WorkSession (ForeignKey to User and Project)
- Pages: /tracker/sessions/, /tracker/projects/, /tracker/categories/
- Validation: duration must be at least 1 minute, the date cannot be in the future, project and category names must be unique per user

## Setup
1. Create and activate a virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a PostgreSQL database and add the connection values in a local `.env` file.
4. Run migrations:
   ```bash
   python manage.py migrate
   ```
5. Create a superuser:
   ```bash
   python manage.py createsuperuser
   ```
6. Start the development server:
   ```bash
   python manage.py runserver
   ```

## Environment variables
Use a local `.env` file based on `.env.example`.

Example:
```env
SECRET_KEY=your-secret-key
DEBUG=True
DB_NAME=devlog_archival
DB_USER=postgres
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=5432
```

## GitHub repo notes
- Keep `.env` out of version control.
- Keep `venv/` and `__pycache__/` out of version control.
- Use a public repository and commit the project in stages as it develops.
 
## Running the tests (Project Development 3)

The automated tests for the core feature (work session logging) are in `tracker/tests.py`.
They use a temporary in-memory database, so your Supabase data is never touched.

```
python manage.py test tracker
```

To run every test in the project:

```
python manage.py test
```

The tests cover valid input, invalid input (zero duration, future date, over 24 hours, duplicate names),
login required, and blocked access to another user's records.

## Deployment (Project Development 4)

Deployment Link: https://devlog-archival.onrender.com

The site runs on Render's free plan, so it sleeps when unused. The first load can take about a minute.

### Test accounts

| Role | Username | Password |
|------|----------|----------|
| Admin | adminshun | Kiwi7Orbit2026 |
| Member | test2 | Mango2026Test |

### Deployment steps followed

1. Created a `deploy/production-settings` branch and installed `gunicorn` and `whitenoise`.
2. Updated `settings.py` for production: `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` from environment variables, the WhiteNoise middleware, `STATIC_ROOT` and HTTPS cookie settings.
3. Updated `requirements.txt` and merged the branch into `develop`, then `develop` into `main`.
4. Created a Render web service from the GitHub repository (branch `main`, free plan, Python 3.12.10).
5. Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
6. Start command: `gunicorn devlog_archival.wsgi:application`
7. Added the environment variables on Render: `PYTHON_VERSION`, `DEBUG=False`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `DATABASE_URL` (Supabase PostgreSQL).
8. Verified registration, login, both dashboards, the core feature and the custom 404 page on the live site.

The Final SRS/SDD is in `docs/DevLog-Archival-ShaunEthan-G6-SRS.docx`.
