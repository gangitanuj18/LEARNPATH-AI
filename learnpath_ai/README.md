# LearnPath AI

Smart Learning, Quiz & Assessment Management System — built with Django, following
the PRD for a role-based platform connecting **Students**, **Teachers**, and **Administrators**.

Design: a deep night-sky **glassmorphism** UI (frosted glass cards, blurred panels,
soft glows) built around a teal/indigo/amber palette, Space Grotesk display type,
and a signature animated "learning path" visual on the homepage that traces the
Course → Quiz → Result flow the whole product is built on.

---

## 1. Requirements

- Python 3.10+
- pip

## 2. Setup

```bash
# from the project root (this folder)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

python manage.py makemigrations core
python manage.py migrate
python manage.py seed_data      # creates demo users, courses, quizzes, results
python manage.py runserver
```

Then open **http://127.0.0.1:8000/**

> If you ever want to reset and reseed demo data: `python manage.py seed_data --flush`

## 3. Demo accounts

Seeding creates the following accounts (all passwords shown are demo-only —
change them before deploying anywhere real):

| Role      | Username  | Password      |
|-----------|-----------|----------------|
| Admin     | `admin`   | `admin12345`   |
| Teacher   | `rpatel`  | `teacher1234`  |
| Teacher   | `jkim`    | `teacher1234`  |
| Teacher   | `mgarcia` | `teacher1234`  |
| Student   | `asharma` | `student1234`  |
| Student   | `bwilson` | `student1234`  |
| Student   | ... (8 seeded students total, same password pattern) | `student1234` |

The admin account is also a Django superuser, so it has full access to `/admin/`.

## 4. What's included

- **Custom `User` model** (`core.User`) with a `role` field (`STUDENT` / `TEACHER` / `ADMIN`)
  driving both navigation and access control.
- **Role-based dashboards**: `/student/dashboard/`, `/teacher/dashboard/`, `/admin-dashboard/`,
  each behind a `role_required` decorator (`core/decorators.py`) so students can never reach
  teacher views and vice versa.
- **Course → Enrollment → Quiz → Question → QuizAttempt → StudentAnswer** data model, matching
  the PRD's entity relationships exactly.
- **Teacher quiz builder**: create a quiz, add multiple-choice questions, publish/unpublish,
  and only students enrolled in the linked course ever see it.
- **Instant auto-grading**: submitting a quiz calculates the score immediately and stores a
  `QuizAttempt` + per-question `StudentAnswer` rows.
- **Assignments module** scoped to a course, with due dates and an overdue indicator.
- **Django Admin** fully wired for admin-level management of users, courses, quizzes,
  questions, assignments and results (per PRD section 19), plus a friendlier
  glass-styled "Overview" dashboard at `/admin-dashboard/` for at-a-glance stats.
- **No dead links**: every nav item resolves to a real Django URL/view/template — no
  `href="#"` on functional buttons, per the PRD's navigation requirement.
- **`seed_data` management command** populating realistic sample courses, quizzes,
  questions, assignments, enrollments and quiz attempts (with randomized but plausible
  scores) so the platform looks alive on first run.

## 5. Project structure

```
learnpath_ai/
├── manage.py
├── requirements.txt
├── learnpath/              # Django project (settings, urls, wsgi/asgi)
├── core/                   # The LearnPath app
│   ├── models.py           # User, Course, Enrollment, Quiz, Question, QuizAttempt, StudentAnswer, Assignment
│   ├── views.py            # All role-scoped views
│   ├── forms.py            # Registration, login, quiz/question/assignment forms
│   ├── decorators.py       # student_required / teacher_required / admin_required
│   ├── admin.py            # Django Admin registrations
│   ├── management/commands/seed_data.py
│   ├── static/core/css/style.css   # Glassmorphism design system
│   ├── static/core/js/main.js
│   └── templates/core/     # base.html, dashboard_base.html, home/login/register,
│                            #   student/*, teacher/*, admin/*
```

## 6. Notes

- SQLite is used out of the box (per the PRD's tech stack) — the DB file `db.sqlite3`
  is created automatically on first `migrate`.
- `DEBUG = True` and a placeholder `SECRET_KEY` are set for local/demo use in
  `learnpath/settings.py` — rotate the secret key and set `DEBUG = False` with a
  real `ALLOWED_HOSTS` before deploying anywhere public.


V3 NOTE
Fresh installs use a single core 0001_initial migration. Delete any old v2 db.sqlite3 before first migrate if reusing the folder.

## 7. v5 features and fixes

**Features (all reachable from the menus, no dead links)**
- Roles: student, teacher and admin, each with its own dashboard and access rules.
- Courses, enrollment, quizzes (multiple choice), instant auto-grading, one attempt per quiz, results and review.
- Assignments with due dates.
- Exam integrity: tab switch, copy, paste, right-click, idle and Esc/fullscreen exit are recorded; 3 warnings auto-submit.
- Learning Truth (confidence versus quiz evidence), Academic Domino Map (downstream course impact) and Teacher
  Intervention Priority (ranked students with reasons).
- **Contact page** (`/contact/`): validated form with a spam honeypot; messages are saved and shown to admins on
  `/admin-dashboard/` and in `/admin/`.
- Automated tests (`python manage.py test`, 24 tests) and a manual checklist (`TESTING_GUIDE.md`).

**Fixes**
- Startup error: two `TeacherIntervention` fields shared one `related_name`, so `check`, `migrate` and `runserver` failed.
  `teacher` now uses `interventions_assigned`.
- Contact: the link only scrolled to a footer with a fake email. It now opens the working Contact page.
- `requirements.txt` allows Django 5.0 up to (not including) 6.2; tested on 6.1.

**Known limits**
- Logout is a plain link (GET). The quiz time limit is displayed but not enforced. Two simultaneous submissions of one
  quiz could in theory store two attempts.
- **Features section redesigned:** 8 clickable cards (access control, grading, course-linked quizzes, exam integrity, Learning Truth, Domino Map, Intervention priority, Admin overview), plus Create-account and Contact buttons. Scrolling to a section no longer hides its heading under the sticky menu.
- **For You and Features sections rebuilt** as always-visible cards (no tabs, nothing hidden) with real screenshots and a "See it" popup (`core/static/core/img/`), main objective, detailed points and try-it steps; keyboard accessible and still readable without JavaScript. `seed_data` now also adds course dependencies and confidence ratings so the Domino map and Learning Truth have data. Phone menu no longer covers content.
- **Top menu now does something:** *Features* opens a full Features page (`/features/`) and *Contact* opens a Contact page with help text, FAQ and the form. Both pages share the same top menu.
