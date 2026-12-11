# TechCentrix Staff Management System — Backend

![CI](https://github.com/mohammed-noushad-rafi/techcentrix-staff-management/actions/workflows/ci.yml/badge.svg)

REST API for a staff management system I built during my internship at **TechCentrix Pvt. Ltd., Mysuru** (May–Jul 2026). It covers geo-fenced attendance, leave approval, task assignment on Kanban boards, and team management for three roles: **admin**, **employee** and **intern**.

**Stack:** Python 3.13 · Django 5.2 · Django REST Framework · PostgreSQL · SimpleJWT · APScheduler · ReportLab · drf-spectacular (OpenAPI) · pytest · Docker · GitHub Actions

---

## Architecture

```
 Flutter app (Android)                      Django REST API                          PostgreSQL
 ─────────────────────        HTTPS/JWT     ───────────────────────────────          ──────────
  GPS check-in screen  ─────────────────▶   accounts   – login, roles, staff, teams
  Task board                                attendance – geofence, leave, reports  ───▶ staff, attendance,
  Attendance calendar  ◀─────────────────   tasks      – tasks, review workflow          leave, tasks, ...
                                            boards / workspaces – Kanban columns
                                                 ▲
                                    APScheduler (in-process, Asia/Kolkata)
                                    auto-absent job · Mon–Fri · 10:30 & 19:00
```

## Key engineering decisions

**Server-side geofence.** The client sends raw GPS coordinates and the server decides. `attendance/services.py` resolves the staff member's office (department-specific first, then the global one). `haversine_distance()` then computes the great-circle distance and the check-in is rejected outside `radius_meters`. Coordinates are validated for type and range, so bad input returns a 400 instead of a 500.

**Time zone correctness.** With `USE_TZ=True`, `timezone.now()` is UTC. Check-in and check-out times are stored in local time (`timezone.localtime()`) because late detection compares them with the office's local `shift_start` and grace period. A regression test covers this.

**Scheduled auto-absent job.** APScheduler starts inside the web process (`attendance/scheduler.py`). It only starts under `runserver`/`gunicorn`, never during migrations or tests. The job runs on weekdays at configurable times and calls the same `mark_absent_for_date()` service as the `mark_absent` management command and the admin "mark absent now" endpoint. It is idempotent and never overwrites leave, holiday, WFH or an existing check-in.

**Role-based access.** `accounts/permissions.py` defines `IsAdmin` and `IsAdminOrReadOnly`, and every queryset is scoped per role. Staff can read their own tasks, but can only change them through the `submit`/`move` workflow endpoints. Completing a task requires admin verification. Staff can edit only safe fields on their own profile. Department, status and role stay admin-managed, because department decides which geofence applies.

**Query efficiency.** Staff lists annotate task counters with `Count(..., filter=Q(...))`, and the all-staff attendance report aggregates in one query. Tests assert a constant query count regardless of the number of staff, using `django_assert_max_num_queries`.

**PDF reports.** ReportLab generates per-staff attendance reports with summary stats and a colour-coded day-by-day table.

## API

Interactive docs: **`/api/docs/`** (Swagger UI) · raw schema: `/api/schema/`

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/login/` · `POST /api/auth/login/refresh/` · `GET/PATCH /api/auth/me/` |
| Attendance (staff) | `POST /api/attendance/check-in/` · `check-out/` · `GET nearby/` · `GET my/` |
| Leave | `/api/attendance/leaves/` (CRUD, scoped) · `POST {id}/approve/` · `POST {id}/reject/` (admin) |
| Attendance (admin) | `admin/today/` · `admin/staff/{id}/` · `admin/override/` · `admin/mark-absent/` · `office-locations/` |
| Reports | `reports/` · `reports/all/` · `reports/pdf/` |
| Tasks | `/api/tasks/` (admin write) · `{id}/verify/` · `{id}/reassign/` · `/api/tasks/{id}/submit/` · `/api/tasks/{id}/move/` |
| Staff & teams | `/api/staff/` · `/api/staff-search/` · `/api/teams/` · `/api/my-tasks/` · `/api/my-teams/` |

## Running locally

**Docker (API + PostgreSQL):**

```bash
docker compose up --build
# http://localhost:8000/api/docs/
docker compose exec api python manage.py createsuperuser
```

**Without Docker:**

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then edit values; set DEBUG=True for local dev
export $(grep -v '^#' .env | xargs)
python manage.py migrate
python manage.py runserver
```

Configure the office GPS coordinates under **Attendance → Office Locations** (admin) before testing check-in.

## Tests

```bash
pytest                                   # SQLite in-memory
DATABASE_URL=postgres://... pytest       # against PostgreSQL (what CI does)
pytest --cov=accounts --cov=attendance --cov=tasks
```

51 tests cover the Haversine maths, the geofence accept/reject paths, late-minute calculation, the auto-absent rules (grace period, weekends, leave, idempotency), the scheduler configuration, the leave approval workflow, the JWT auth flow, role-based permission boundaries, query-count budgets, PDF generation and OpenAPI schema generation. CI runs lint, a missing-migrations check and the full suite against PostgreSQL on every push.

## Configuration

All secrets and environment-specific values come from environment variables (see `.env.example`). The app refuses to start with `DEBUG=False` and no `DJANGO_SECRET_KEY`.

## Field testing

Geofenced check-in was tested on a real Android device at the TechCentrix office in KR Mohalla, Mysuru.

## Roadmap

- FCM push notifications for task assignment and leave decisions
- Detection of mock-location apps and GPS accuracy thresholds on check-in
- iOS build of the Flutter client
