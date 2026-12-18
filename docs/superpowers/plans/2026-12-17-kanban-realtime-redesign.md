# Kanban + Real-Time + UI Redesign — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Remove analytics and 7PM meeting pages; rebuild dashboard as a drag-and-drop Kanban board where manager can reassign tasks between members; rebuild projects page with drag-and-drop; add Flask-SocketIO real-time sync; modernise UI; add bcrypt password hashing and auto-generated login IDs.

**Architecture:** Flask + SQLite locally; Flask-SocketIO with eventlet for WebSocket real-time; SortableJS (CDN) for drag-and-drop; bcrypt for password hashing. All existing routes/DB structure preserved — only add/replace on top.

**Tech Stack:** Python/Flask, Flask-SocketIO, eventlet, bcrypt, SQLite (local), SortableJS CDN, Inter font (Google Fonts CDN).

**Spec:** Conversation context — user's verbal requirements above.

## Global Constraints

- All dependencies must be free/open-source.
- Local SQLite must continue to work (no PostgreSQL required locally).
- SQLite adapter translates `%s` → `?` and `RETURNING id` → `lastrowid` — all new SQL must use `%s` placeholders.
- Font must be Inter (already loaded); no layout shift between Mac and Windows.
- Manager role: full edit/reassign/delete. Member role: view all, edit own task status only.
- Real-time events broadcast to all connected clients in the same Flask-SocketIO room `"team"`.

## Review Focus

- Drag between member columns emits socket event AND persists to DB — if socket emit fails silently, DB is still updated but other clients don't refresh.
- bcrypt verify must handle legacy plain-text passwords during migration (existing users have plain-text; new users get hashed).
- SortableJS `onEnd` fires even when item is dropped back in its original position — must guard against no-op DB writes.
- Auto-generated login ID must be unique; collision possible if two managers create users simultaneously.
- Project task drag reorder uses `sort_order` column — must initialise `sort_order` for existing rows that have NULL.

---

## Task 1: Dependencies + SocketIO Init

**Files:**
- Modify: `requirements.txt`
- Modify: `app.py`

**Interfaces:**
- Produces: `socketio` object importable as `from app import socketio`; `emit_update(event, data)` helper in `app.py`

- [ ] Add to `requirements.txt`: `flask-socketio>=5.3,<6.0`, `eventlet>=0.33,<1.0`, `bcrypt>=4.0,<5.0`

- [ ] In `app.py`, after `app = Flask(__name__)`, add:
  ```python
  from flask_socketio import SocketIO, emit, join_room
  socketio = SocketIO(app, async_mode="eventlet", cors_allowed_origins="*")

  def emit_update(event: str, data: dict):
      socketio.emit(event, data, room="team")
  ```

- [ ] Replace `app.run()` at bottom of `app.py` with:
  ```python
  if __name__ == "__main__":
      socketio.run(app, host="0.0.0.0", port=5001, debug=True)
  ```

- [ ] Add SocketIO join-room handler in `app.py`:
  ```python
  @socketio.on("join")
  def on_join(data):
      join_room("team")
  ```

- [ ] Run `pip install flask-socketio eventlet bcrypt` in the project venv. Verify: `python -c "import flask_socketio, eventlet, bcrypt; print('ok')"`.

---

## Task 2: bcrypt Password Hashing + Auto Login ID

**Files:**
- Modify: `auth.py`
- Modify: `routes_admin.py`
- Modify: `db_backup.py` (seed_users + get_user_db)

**Interfaces:**
- Produces: `hash_password(plain: str) -> str`, `verify_password(plain: str, stored: str) -> bool` in `auth.py`
- `generate_login_id(display_name: str) -> str` in `routes_admin.py` returns e.g. `"asmith01"`

- [ ] Add to `auth.py`:
  ```python
  import bcrypt as _bcrypt

  def hash_password(plain: str) -> str:
      return _bcrypt.hashpw(plain.encode(), _bcrypt.gensalt()).decode()

  def verify_password(plain: str, stored: str) -> bool:
      try:
          return _bcrypt.checkpw(plain.encode(), stored.encode())
      except Exception:
          return plain == stored  # legacy plain-text fallback
  ```

- [ ] In `auth.py` `login_user()`, replace `user["password"] == password` with `verify_password(password, user["password"])`.

- [ ] Add `generate_login_id(display_name: str) -> str` in `routes_admin.py`:
  - Take first letter of first name + last name lowercased, e.g. "Alice Smith" → `asmith`
  - Append `01`; if already exists in DB, increment to `02`, `03`, etc.
  - Return the unique ID.

- [ ] In `routes_admin.py` `add_user()`:
  - Auto-generate `username` from `display_name` using `generate_login_id` (ignore the form `username` field for new members; show it read-only in UI).
  - Auto-generate a temporary password: `FirstName@123` (e.g. `Alice@123`).
  - Hash the password with `hash_password()` before storing.
  - Flash the generated username + temp password to the manager so they can share it.

- [ ] In `routes_admin.py` `reset_password()`, hash the new password before storing.

- [ ] In `routes_admin.py` `change_password()` POST, hash the validated new password before storing.

- [ ] In `db_backup.py` `seed_users()`, hash seeded passwords if not already hashed (check for `$2b$` prefix).

---

## Task 3: Remove Analytics + Meeting, Add project_tasks Table

**Files:**
- Modify: `app.py` — remove `analytics` route
- Modify: `routes_tasks.py` — remove `meeting`, `upload_meeting`, `api_meeting_audio`, `meeting_history`, `api_meeting_summary` routes
- Modify: `db_backup.py` — add `project_tasks` table init, add `sort_order` column to tasks
- Modify: `db_projects.py` — add project_tasks CRUD
- Delete (keep file but clear routes): `templates/analytics.html`, `templates/meeting.html`, `templates/meeting_history.html`

**Interfaces:**
- Produces DB table `project_tasks(id, project_id, title, status, assignee, sort_order, created_at)`
- Produces: `get_project_tasks(pid) -> list[dict]`, `add_project_task(pid, title, assignee) -> int`, `update_project_task(task_id, title, status, assignee)`, `delete_project_task(task_id)`, `reorder_project_task(task_id, new_sort_order)` in `db_projects.py`

- [ ] In `app.py`, delete the `analytics` route function entirely.

- [ ] In `routes_tasks.py`, delete: `meeting`, `upload_meeting`, `api_meeting_audio`, `meeting_history`, `api_meeting_summary` route functions. Keep: `add_task`, `edit_task`, `quick_status`, `delete_task`, `delete_task_by_id`.

- [ ] In `db_backup.py` `_init_db_sqlite()` and `_init_db_postgres()`, add:
  ```sql
  CREATE TABLE IF NOT EXISTS project_tasks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
      title TEXT NOT NULL,
      status TEXT DEFAULT 'To Do',
      assignee TEXT DEFAULT '',
      sort_order INTEGER DEFAULT 0,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
  )
  ```
  Also add migration: `ALTER TABLE tasks ADD COLUMN sort_order INTEGER DEFAULT 0` (wrapped in try/except).

- [ ] Add all 5 `project_tasks` CRUD functions to `db_projects.py` using `%s` placeholders.

- [ ] Delete (or empty-out) `templates/analytics.html`, `templates/meeting.html`, `templates/meeting_history.html` — replace each with a redirect template that sends to dashboard. Actually just delete the route and let the nav not link to them.

---

## Task 4: Kanban Dashboard API Endpoints

**Files:**
- Modify: `routes_tasks.py` — add `/api/kanban` GET, `/api/task/move` POST, `/api/task/reorder` POST

**Interfaces:**
- Consumes: `emit_update` from `app.py`
- `GET /api/kanban` → `{"members": [{"name": str, "tasks": [{id, task, priority, status, assigned_by, date}]}]}`
- `POST /api/task/move` body `{task_id, new_member}` → `{"ok": true}`, emits `"task_moved"` to room
- `POST /api/task/reorder` body `{task_id, new_order}` → `{"ok": true}`

- [ ] Add `GET /api/kanban` in `routes_tasks.py`:
  - Manager: all members' tasks (today + incomplete carry-forward).
  - Member: only their own column.
  - Return JSON grouped by `team_member`.

- [ ] Add `POST /api/task/move` (manager_required):
  - Validate `task_id` exists, `new_member` is a known user display_name.
  - Call `db_backup.update_task_member(task_id, new_member)` (add this function).
  - Log activity.
  - Call `emit_update("task_moved", {"task_id": task_id, "new_member": new_member})`.
  - Return `jsonify({"ok": True})`.

- [ ] Add `update_task_member(task_id: int, new_member: str)` to `db_backup.py`.

- [ ] Add `POST /api/task/status` (login_required, member can only update own):
  - Body `{task_id, status}`.
  - Validate ownership.
  - Update DB.
  - Emit `"task_status"` event.
  - Return `jsonify({"ok": True})`.

---

## Task 5: Project Tasks API Endpoints

**Files:**
- Modify: `routes_admin.py` — add project task routes

**Interfaces:**
- `POST /api/project/<pid>/task/add` body `{title, assignee}` → `{"ok": true, "id": int}`
- `POST /api/project/task/<tid>/update` body `{title, status, assignee}` → `{"ok": true}`
- `POST /api/project/task/<tid>/delete` → `{"ok": true}`
- `POST /api/project/task/<tid>/reorder` body `{sort_order}` → `{"ok": true}`
- `POST /api/project/<pid>/member/add` body `{member}` → `{"ok": true}` emits `"project_updated"`
- `POST /api/project/<pid>/member/remove` body `{member}` → `{"ok": true}` emits `"project_updated"`
- All emit `"project_updated"` with `{"project_id": pid}` to room.

- [ ] Add all 6 route functions in `routes_admin.py` inside the `register(app)` function. Each is `@auth.manager_required` except read routes. Each calls `emit_update("project_updated", {"project_id": pid})` from `app.emit_update`.

---

## Task 6: UI Redesign — CSS

**Files:**
- Replace: `static/style.css` — full rewrite
- Modify: `static/app.js` — full rewrite

**Design tokens (copy exactly):**
```css
--primary: #2563eb;
--primary-hover: #1d4ed8;
--surface: #f8fafc;
--card: #ffffff;
--border: #e2e8f0;
--border2: #cbd5e1;
--text1: #0f172a;
--text2: #1e293b;
--text3: #475569;
--text4: #94a3b8;
--success: #16a34a;
--warning: #d97706;
--danger: #dc2626;
--sidebar-bg: #0f172a;
--sidebar-text: #94a3b8;
--sidebar-active: #2563eb;
--radius: 10px;
--radius-sm: 6px;
--shadow: 0 1px 3px rgba(0,0,0,.08), 0 1px 2px rgba(0,0,0,.04);
--shadow-md: 0 4px 12px rgba(0,0,0,.10);
```

- [ ] Write `static/style.css` with:
  - CSS reset + box-sizing border-box
  - Design tokens as CSS custom properties
  - `body { font-family: 'Inter', system-ui, sans-serif; font-size: 14px; color: var(--text1); background: var(--surface); }`
  - `.app-layout` = flex row, full viewport height
  - Sidebar: 220px fixed, `var(--sidebar-bg)`, smooth hover states
  - Topbar: 56px, white, border-bottom, flex space-between
  - `.page-body` scrollable area
  - Card: `background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow);`
  - **Kanban board**: `.kanban-board { display: flex; gap: 16px; overflow-x: auto; padding-bottom: 16px; }` `.kanban-col { min-width: 260px; max-width: 300px; flex-shrink: 0; }` `.kanban-col-header { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; }` `.task-card { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 10px 12px; cursor: grab; transition: box-shadow .15s; }` `.task-card:active { cursor: grabbing; box-shadow: var(--shadow-md); }`
  - `.sortable-ghost { opacity: .4; background: #dbeafe; }`
  - Priority badges: High=red-50/red-700, Medium=amber-50/amber-700, Low=green-50/green-700
  - Status badges: Done=green, In progress=blue, Blocked=red, Not started=slate
  - Button system: `.btn` base, `.btn-primary`, `.btn-ghost`, `.btn-danger`, sizes `.btn-sm`
  - Form inputs: `border: 1px solid var(--border2); border-radius: var(--radius-sm); padding: 7px 10px; font-size: 14px; font-family: inherit; outline: none; transition: border-color .15s;` `:focus { border-color: var(--primary); box-shadow: 0 0 0 3px rgba(37,99,235,.12); }`
  - Flash messages: success=green-50/green-700 border, error=red-50/red-700 border
  - Modal: backdrop + centered card, 400px max-width
  - Responsive: sidebar collapses to overlay at < 768px

---

## Task 7: Kanban Dashboard Template

**Files:**
- Replace: `templates/dashboard.html` — full rewrite
- Modify: `templates/base.html` — remove analytics/meeting nav links, add SocketIO `<script>` tag

**What the page shows:**
- Manager view: one column per team member, showing their tasks as cards. Header shows member name + avatar initial + task count.
- Member view: single column (their own tasks only).
- Each task card: task title, priority badge, status badge, assigned_by (small), drag handle (manager only).
- Manager: "Add Task" button opens a modal (inline form — no separate add_task page needed).
- Status change via click on badge (dropdown) for the task owner or manager.
- Manager can drag card from one member column to another → calls `/api/task/move`.
- SortableJS loaded from CDN: `https://cdn.jsdelivr.net/npm/sortablejs@1.15.2/Sortable.min.js`

- [ ] Update `templates/base.html`:
  - Remove nav links for Analytics, 7 PM Meeting.
  - Add before `</body>`: `<script src="https://cdn.socket.io/4.7.4/socket.io.min.js"></script>`
  - Add after that: a small inline script that connects socket and joins room "team", stores as `window._socket`.

- [ ] Write `templates/dashboard.html` as a Jinja template:
  - Renders member columns from `grouped` context variable (dict of `{member_name: [tasks]}`)
  - Each column is a `<div class="kanban-col" data-member="{{ member }}">` with a `<ul class="task-list" data-member="{{ member }}">` inside
  - Each task card: `<li class="task-card" data-id="{{ task.id }}" data-member="{{ task.team_member }}">`
  - Manager only: initialise SortableJS on each `.task-list` with `group: "tasks"` so cards move between lists
  - On `onEnd`: if `from !== to`, POST to `/api/task/move` with `task_id` + `new_member`
  - Socket listener: on `"task_moved"` or `"task_status"`, reload the board (simple `location.reload()` for v1; can upgrade later)
  - Add Task modal: form posts to `/task/add` (existing route, manager only)

- [ ] Update `app.py` `dashboard` route to pass `grouped` dict: `{member_name: [tasks]}` for all members (manager) or just self (member). Use existing `get_tasks_db()` + group by `team_member`.

---

## Task 8: Projects Page Rebuild

**Files:**
- Replace: `templates/projects.html` — full rewrite
- Modify: `static/app.js` — add project drag logic

**What the page shows:**
- Grid of project cards. Each card: project name, status badge, description, member avatar chips.
- Manager: drag member chips onto/off projects (calls member add/remove API).
- Expand a project card → shows its task list (from `project_tasks`).
- Manager: within expanded card, tasks are sortable (reorder), can add new task via inline form, drag to change assignee.
- Member: view-only — sees projects they're on, tasks within them.
- SortableJS used for: member chips drag (handle), task reorder within project.

- [ ] Write `templates/projects.html`:
  - Loads project data server-side; project tasks loaded via `GET /api/project/<pid>/tasks` (add this endpoint).
  - Each project card has `data-pid="{{ p.id }}"`.
  - Member chip: `<span class="member-chip" data-member="{{ m }}">{{ m }}</span>` with remove ×  button (manager only).
  - "Add member" dropdown: select from team members not yet on project, POST to member add API.
  - Expanded task list: SortableJS on `ul.project-task-list` for reorder; calls `/api/project/task/<tid>/reorder`.
  - Socket `"project_updated"` → reload relevant project card or full page reload for v1.

- [ ] Add `GET /api/project/<int:pid>/tasks` route in `routes_admin.py` returning JSON list of project tasks.

---

## Task 9: Wire Up + Smoke Test

**Files:**
- Modify: `start_team_planner.command` — update to use `socketio.run`

- [ ] Update `start_team_planner.command` to call `python app.py` (which now uses `socketio.run`).

- [ ] Run app: `python app.py`. Open `http://127.0.0.1:5001` in browser.

- [ ] Log in as `manager1`. Verify:
  - Dashboard shows Kanban columns per member.
  - Can drag a task from one member column to another.
  - Dragged task appears in the new column immediately.
  - Open a second browser window logged in as `member1` — see the board update within 1–2 seconds of the manager's drag.

- [ ] Verify Projects page:
  - Cards render with member chips.
  - Manager can remove a member chip (fires API, member disappears).
  - Manager can add a project task via inline form.

- [ ] Verify login with new bcrypt flow:
  - Create a new user as manager → note the auto-generated username + temp password in the flash.
  - Log out, log in as the new user with the temp password.
  - Change password via Settings.

- [ ] Verify removed pages return 404 or redirect (not 500).
