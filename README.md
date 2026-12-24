# Team Daily Planner

A Flask web app for a small team to plan and track daily tasks on a real-time Kanban board, with role-based access (managers and members).

## Features (in the browser)

| Page | URL | Who | What it does |
|------|-----|-----|--------------|
| Login / Logout | `/`, `/logout` | all | Session login (bcrypt-hashed passwords) |
| Dashboard | `/dashboard` | all | Kanban board by status (Not started / In progress / Done / Blocked). Managers see everyone's tasks (Today / All), members only their own. Add Task modal, drag-and-drop status change, drag a card to another member (manager), delete task (manager). Live updates via Socket.IO |
| Task History | `/task-history` | all | Every task with project, status, details popup |
| Edit Task | `/task/edit/<id>` | all* | Managers edit everything; members update status, 7 PM note and description on their own tasks |
| Projects | `/projects` | all | Project cards with members and tasks. Managers add/edit/delete projects, manage members and project tasks |
| Users | `/users` | manager | Add/delete users, reset passwords |
| Settings / Change password | `/settings`, `/change-password` | all | Change username, display name and password |

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py        # http://127.0.0.1:5001
```

On macOS you can also double-click `start_team_planner.command`.

Without `DATABASE_URL`, data is stored in the local SQLite file `team_planner.db`. Set `DATABASE_URL=postgresql://...` to use Postgres (production). `SECRET_KEY` should be set outside local development.

Default users are seeded on first start (see `seed_users()` in `db_backup.py`); change the passwords after first login.

## Project layout

```
app.py            Flask + Socket.IO entry point, login, dashboard, task history
auth.py           Session auth and role decorators
routes_tasks.py   Task edit page and task JSON APIs (add/move/status/delete)
routes_admin.py   Users, projects, settings, project-task/member APIs
db_backup.py      Database layer (SQLite locally, Postgres in production)
db_projects.py    Project / project-member / project-task queries
db_sqlite_adapter.py  psycopg2-style adapter over sqlite3
config.py         Status, priority, role options
templates/        Jinja pages (base, login, dashboard, task_history, edit_task, projects, users, settings, change_password)
static/           app.js, pw-toggle.js, style.css
api/index.py, vercel.json, Procfile, railway.toml, nixpacks.toml   Deployment config
```
