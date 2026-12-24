# Employee Management Portal — Project Blueprint

> **Stack:** Python · Flask · Flask-SocketIO · SQLite (local) / PostgreSQL (production) · SortableJS
> **Port:** 5001 (local) · **Last updated:** December 2026

## Summary

- Flask web app where a team plans and tracks daily tasks on a real-time Kanban board.
- Role-based access: **managers** see/assign/move/delete everyone's tasks and manage users and projects; **members** see and update only their own tasks.
- Pages: Login, Dashboard (Kanban), Task History, Edit Task, Projects, Users (manager), Settings / Change password.
- Live updates between browsers via Socket.IO events: `task_moved`, `task_status`, `board_refresh`, `project_updated`.
- Passwords are bcrypt-hashed. Every login, task and profile action is written to `activity_log`.
- Storage: local `team_planner.db` (SQLite) when `DATABASE_URL` is unset, otherwise PostgreSQL.
- Users are auto-created with a generated login ID (e.g. `aturner01`) and a temporary password (`FirstName@123`).

## RBAC

| Action | Manager | Member |
|--------|---------|--------|
| View tasks | All members | Own only |
| Add task | Any member (via modal) | Self only (forced) |
| Edit task | All fields | Status / 7 PM note / description on own tasks only |
| Move task between members | Yes | No |
| Delete task | Yes | No |
| Manage users, reset passwords | Yes | No |
| Add / edit / delete projects, members, project tasks | Yes | View only |
| Change own username / display name / password | Yes | Yes |

## File Structure

```
app.py                  Entry point — wires Flask, SocketIO, routes; dashboard + task-history views
auth.py                 Login/logout, bcrypt verify, session helpers, @login_required / @manager_required
config.py               Static constants — STATUS_OPTIONS, PRIORITY_OPTIONS, ROLE_OPTIONS

routes_tasks.py         Task CRUD: edit task + /api/task/{add, move, status-update, delete-id}
routes_admin.py         Manager routes: users, projects, settings, change-password
                        /api/project/{task add/delete/reorder, member add/remove}

db_backup.py            All DB I/O — schema init, migrations, task CRUD, user CRUD,
                        activity log, project helpers (re-exports db_projects), seed_users()
db_projects.py          Project-specific queries — projects, project tasks, project members
db_sqlite_adapter.py    Wraps SQLite to speak the same %s-style API as psycopg2

templates/
  base.html             Shared layout, nav, flash messages
  login.html            Login form with password toggle
  dashboard.html        Kanban board (today / all), drag-drop, add-task modal
  task_history.html     Full task log with Assigned By column
  edit_task.html        Edit task form (manager sees all fields; member sees status/note/description)
  projects.html         Project list with members and checklist tasks
  users.html            User management (manager only)
  settings.html         Profile + password change (inline form)
  change_password.html  Standalone change-password page

static/
  style.css             All styling (916 lines)
  app.js                Kanban drag-drop, task-add modal, SocketIO listener
  pw-toggle.js          Show/hide password eye icon

start_team_planner.command    macOS double-click launcher (kills port 5001, starts app, opens browser)
team_planner.db               Live SQLite database (local dev only, not committed)
```

## Unnecessary / Dead Files

| File | Reason |
|------|--------|
| `api/index.py` | 1-line Vercel adapter (`handler = app`) — Vercel deployment was removed |
| `PROJECT_BLUEPRINT.md` | Planning doc, not used at runtime |
| `docs/` | Documentation folder, not referenced by the app |

## Database Tables

| Table | Purpose |
|-------|---------|
| `tasks` | All task rows — date, member, text, priority, status, project_id, assigned_by, description |
| `users` | username, bcrypt password, role, display_name, team_name |
| `activity_log` | Audit trail — every login, add/edit/delete/move action |
| `projects` | Project name, description, status |
| `project_members` | project_id ↔ team_member name |
| `project_tasks` | Checklist tasks inside a project (title, assignee, sort_order) |

## Known Issues / Tech Debt

- `db_backup.py` is overloaded (554 lines) — schema, migrations, users, tasks, activity log and seeding all in one file. Should be split into `db/connection.py`, `db/users.py`, `db/tasks.py`, `db/activity.py`.
- No ORM — raw SQL everywhere; schema changes require manual ALTER TABLE strings.
- No shipped test suite — a comprehensive test script exists (`tests/test_dummy.py`) but is not wired to pytest or CI.
- `style.css` is 916 lines with no build step — hard to maintain at scale.
- Session role is set at login and not refreshed until logout — a role change only takes effect after the user logs out and back in.
- Tasks created before December 2026 have a blank `assigned_by` column; a one-time migration script can back-fill from `activity_log`.

## Recent Changes (December 2026)

- **Fixed:** `assigned_by` was never saved when a manager (or member) added a task. `write_task_db()` in [db_backup.py](db_backup.py) now updates `assigned_by` when the row already exists (pre-inserted by `add_task()`). Task History "Assigned By" column now shows the correct name.
- **Removed:** Excel sync, OneDrive sync, Gemini AI, meetings, discussion board, analytics page, team page, SQLite backup viewer, standalone Add Task page, Vercel/Railway/Nixpacks deployment configs.
- **Tested:** 92-check automated test suite covering auth, RBAC, task CRUD, project CRUD, password validation, and all pages — all passing.

## Run Locally

```bash
# First time
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Every time
.venv/bin/python app.py        # http://127.0.0.1:5001

# Or double-click:
open start_team_planner.command
```

Default users seeded by `db_backup.seed_users()` on first run:

| Login | Password | Role |
|-------|----------|------|
| AdityaNaik | Aditya@123 | Manager |
| SachinSahane | Sachin@123 | Manager |
| KathaPawale | Katha@123 | Member |
| DrashtiMakwana | Drashti@123 | Member |
| DhrumiKhatri | Dhrumi@123 | Member |
| HarshMarodia | Harsh@123 | Member |
| MohitJain | Mohit@123 | Member |

Change passwords after first login. Password rules: min 6 chars, at least one uppercase, lowercase, number, and special character.

## Improvement Roadmap

| Priority | Task | Effort |
|----------|------|--------|
| 🔴 Now | Fix role refresh in `before_request` so changes take effect without logout | 5 min |
| 🔴 Now | Delete dead `api/` folder | 1 min |
| 🔴 Now | Back-fill blank `assigned_by` on old tasks from `activity_log` | 15 min |
| 🟡 Soon | Split `db_backup.py` into focused modules under `db/` | 1–2 hrs |
| 🟡 Soon | Move tests into `tests/` folder + wire up pytest | 1 hr |
| 🟢 Later | Add SQLAlchemy ORM | 1–2 days |
| 🟢 Later | Switch to Tailwind CSS | half day |
