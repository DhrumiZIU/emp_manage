"""Task Management Web App — Flask entry point."""
from __future__ import annotations
import json, os
from datetime import date, timedelta
from dotenv import load_dotenv
load_dotenv(override=False)
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_socketio import SocketIO, join_room
import auth
import db_backup

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-dev-only-change-on-render")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")


def emit_update(event: str, data: dict):
    """Broadcast a real-time event to all clients in the team room."""
    socketio.emit(event, data, room="team")


@socketio.on("join")
def on_join(data):
    join_room("team")


_db_ready = False

def _ensure_db():
    global _db_ready
    if not _db_ready:
        db_backup.init_db()
        db_backup.seed_users()
        _db_ready = True

@app.before_request
def before_request():
    _ensure_db()

@app.after_request
def add_no_cache(response):
    if "username" in session or request.endpoint in ("login", "logout"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

import routes_tasks; routes_tasks.register(app)
import routes_admin; routes_admin.register(app)


# ── Auth ──────────────────────────────────────────────────────────────────────

@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("username"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if auth.login_user(username, password):
            db_backup.log_activity("login", session.get("username", username),
                                   session.get("display_name", username))
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    db_backup.log_activity("logout", session.get("username", ""),
                           session.get("display_name", ""))
    auth.logout_user()
    return redirect(url_for("login"))


# ── Dashboard ─────────────────────────────────────────────────────────────────

@app.route("/dashboard")
@auth.login_required
def dashboard():
    today = date.today()
    view = request.args.get("view", "today") if auth.is_manager() else "today"
    if view == "all":
        filter_date = None
    else:
        view, filter_date = "today", today

    tasks = db_backup.get_tasks_db(filter_date=filter_date)

    try:
        import excel_utils as xl
        all_users = xl.get_all_users()
    except Exception:
        all_users = db_backup.get_users_backup()

    members       = [u["team_name"]    for u in all_users if u.get("role") == "member"  and u.get("team_name")]
    manager_names = [u["display_name"] for u in all_users if u.get("role") == "manager" and u.get("display_name")]

    all_names = members + [n for n in manager_names if n not in members]

    drawer_members = [u.get("display_name") or u.get("username") for u in all_users
                      if u.get("display_name") or u.get("username")]

    current_user_name = session.get("display_name") or session.get("team_name") or session.get("username", "")

    # Build member → projects mapping for card badges
    member_projects = {}  # {member_name: ["Project A", "Project B"]}
    dash_projects = []    # [{id, name, members:[]}] for Add Task modal
    try:
        import db_projects as _dbp
        all_projects = _dbp.get_projects()
        for proj in all_projects:
            proj_members = db_backup.get_project_members(proj["id"])
            for m in proj_members:
                member_projects.setdefault(m, []).append(proj["name"])
            dash_projects.append({"id": proj["id"], "name": proj["name"],
                                   "members": proj_members})
    except Exception:
        pass

    # For members: only show their own tasks; for manager: show all
    status_cols = ["Not started", "In progress", "Done", "Blocked"]
    by_status = {s: [] for s in status_cols}
    for t in tasks:
        if not auth.is_manager() and t["team_member"] != current_user_name:
            continue
        s = t.get("status") or "Not started"
        if s not in by_status:
            s = "Not started"
        by_status[s].append(t)

    return render_template(
        "dashboard.html",
        by_status=by_status, status_cols=status_cols,
        all_names=all_names,
        member_projects=member_projects,
        today=today, current_view=view,
        is_manager=auth.is_manager(), can_edit_task=auth.can_edit_task,
        can_delete=auth.can_delete_task(), team_name=session.get("team_name", ""),
        drawer_members=drawer_members,
        priorities=["High", "Medium", "Low"],
        current_user_name=current_user_name,
        statuses=status_cols,
        dash_projects=dash_projects,
    )


# ── Task History ──────────────────────────────────────────────────────────────

@app.route("/task-history")
@auth.login_required
def task_history():
    if auth.is_manager():
        all_tasks = db_backup.get_all_tasks_history()
    else:
        member = session.get("team_name") or session.get("display_name") or session.get("username", "")
        all_tasks = db_backup.get_all_tasks_history(member=member)
    # Build member → [project names] mapping for the Project column
    member_projects = {}
    try:
        import db_projects as _dbp
        for proj in db_backup.get_projects():
            for m in db_backup.get_project_members(proj["id"]):
                member_projects.setdefault(m, []).append(proj["name"])
    except Exception:
        pass
    current_user_name = session.get("display_name") or session.get("team_name") or session.get("username", "")
    # A task belongs to the single project it was created in (tasks.project_id)
    try:
        project_names = {p["id"]: p["name"] for p in db_backup.get_projects()}
    except Exception:
        project_names = {}
    return render_template("task_history.html", tasks=all_tasks,
                           project_names=project_names,
                           is_manager=auth.is_manager(),
                           member_projects=member_projects,
                           current_user_name=current_user_name)


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5001, debug=True, use_reloader=False, allow_unsafe_werkzeug=True)
