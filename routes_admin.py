"""Users, projects, discussion and backup routes — registered onto the main app."""
from __future__ import annotations
import re
from flask import flash, redirect, render_template, request, session, url_for
import auth
import excel_utils as xl
import db_backup
from config import ROLE_OPTIONS


def _generate_login_id(display_name: str) -> str:
    """Generate a unique login ID like 'asmith01' from a display name."""
    parts = display_name.strip().lower().split()
    if len(parts) >= 2:
        base = parts[0][0] + parts[-1]
    else:
        base = parts[0] if parts else "user"
    base = re.sub(r"[^a-z0-9]", "", base)
    if not base:
        base = "user"
    for n in range(1, 100):
        candidate = f"{base}{n:02d}"
        if not xl.get_user(candidate):
            return candidate
    return base + "99"


def _validate_password(pw: str) -> str | None:
    """Return an error message, or None if the password is valid."""
    if len(pw) < 6:
        return "Password must be at least 6 characters."
    if not re.search(r"[A-Z]", pw):
        return "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", pw):
        return "Password must contain at least one lowercase letter."
    if not re.search(r"\d", pw):
        return "Password must contain at least one number."
    if not re.search(r"[^A-Za-z0-9]", pw):
        return "Password must contain at least one special character (e.g. @, #, !)."
    return None


def register(app):

    # ── Users ──────────────────────────────────────────────────────────────

    @app.route("/users")
    @auth.manager_required
    def users():
        return render_template("users.html", users=xl.get_all_users(), roles=ROLE_OPTIONS,
                               current_username=session.get("username"))

    @app.route("/users/add", methods=["POST"])
    @auth.manager_required
    def add_user():
        role         = request.form.get("role", "member")
        display_name = request.form.get("display_name", "").strip()
        team_name    = request.form.get("team_name", "").strip()
        if not display_name:
            flash("Display name is required.", "error")
            return redirect(url_for("users"))
        # Auto-generate login ID from display name
        username = _generate_login_id(display_name)
        # Auto-generate temp password: FirstName@123
        first = display_name.strip().split()[0] if display_name.strip() else "User"
        temp_password = f"{first}@123"
        hashed = auth.hash_password(temp_password)
        if role == "member" and not team_name:
            team_name = display_name
        xl.add_user(username, hashed, role, display_name,
                    team_name if role == "member" else "")
        flash(f"User '{display_name}' added. Login: {username} / Password: {temp_password}", "success")
        return redirect(url_for("users"))

    @app.route("/users/delete/<username>", methods=["POST"])
    @auth.manager_required
    def delete_user(username: str):
        if username == session.get("username"):
            flash("You cannot delete your own account.", "error")
            return redirect(url_for("users"))
        xl.delete_user(username)
        flash(f"User '{username}' removed.", "success")
        return redirect(url_for("users"))

    @app.route("/users/reset-password/<username>", methods=["POST"])
    @auth.manager_required
    def reset_password(username: str):
        new_pass = request.form.get("new_password", "").strip()
        if not new_pass:
            flash("New password cannot be empty.", "error")
            return redirect(url_for("users"))
        xl.update_user_password(username, auth.hash_password(new_pass))
        flash(f"Password updated for '{username}'.", "success")
        return redirect(url_for("users"))

    # ── Projects ───────────────────────────────────────────────────────────

    @app.route("/projects")
    @auth.login_required
    def projects():
        all_projects = db_backup.get_projects()
        all_tasks = db_backup.get_tasks_db(filter_date=None)
        from flask import session as _sess
        current_user_name = _sess.get("team_name") or _sess.get("display_name") or _sess.get("username", "")
        is_mgr = auth.is_manager()
        # Members only see their own tasks; managers see everyone's
        member_tasks = {}
        for t in all_tasks:
            if is_mgr or t["team_member"] == current_user_name:
                member_tasks.setdefault(t["team_member"], []).append(t)
        # Tasks belong to the project they were created in (tasks.project_id)
        project_tasks = {}
        for t in all_tasks:
            pid = t.get("project_id")
            if pid and (is_mgr or t["team_member"] == current_user_name):
                project_tasks.setdefault(pid, {}).setdefault(t["team_member"], []).append(t)
        return render_template("projects.html",
                               project_tasks=project_tasks,
                               projects=all_projects,
                               member_tasks=member_tasks,
                               members=xl.get_team_members(),
                               is_manager=is_mgr,
                               current_user_name=current_user_name)

    @app.route("/projects/add", methods=["POST"])
    @auth.manager_required
    def add_project():
        name = request.form.get("name", "").strip()
        if not name:
            flash("Project name is required.", "error")
            return redirect(url_for("projects"))
        db_backup.add_project(name, request.form.get("description", "").strip(),
                              request.form.get("status", "Active"),
                              request.form.getlist("members"))
        db_backup.log_activity("add_project", session.get("username", ""),
                               session.get("display_name", ""), f"Project: {name}")
        flash(f"Project '{name}' created.", "success")
        return redirect(url_for("projects"))

    @app.route("/projects/edit/<int:pid>", methods=["POST"])
    @auth.manager_required
    def edit_project(pid: int):
        name = request.form.get("name", "").strip()
        if not name:
            flash("Project name is required.", "error")
            return redirect(url_for("projects"))
        db_backup.update_project(pid, name, request.form.get("description", "").strip(),
                                 request.form.get("status", "Active"),
                                 request.form.getlist("members") if "members" in request.form else None)
        flash("Project updated.", "success")
        return redirect(url_for("projects"))

    @app.route("/projects/delete/<int:pid>", methods=["POST"])
    @auth.manager_required
    def delete_project(pid: int):
        db_backup.delete_project(pid)
        flash("Project deleted.", "success")
        return redirect(url_for("projects"))

    # ── Discussion ─────────────────────────────────────────────────────────

    @app.route("/discussion", methods=["GET", "POST"])
    @auth.login_required
    def discussion():
        if session.get("role") != "manager":
            flash("Notes are only available to managers.", "error")
            return redirect(url_for("dashboard"))
        u, d = session.get("username", ""), session.get("display_name", "")
        if request.method == "POST":
            note = request.form.get("note", "").strip()
            if note:
                db_backup.add_note(u, d, note)
                db_backup.log_activity("add_note", u, d, note[:80])
                flash("Note added.", "success")
            return redirect(url_for("discussion"))
        return render_template("discussion.html", notes=db_backup.get_notes(u))

    @app.route("/discussion/delete/<int:note_id>", methods=["POST"])
    @auth.login_required
    def delete_note(note_id: int):
        deleted = db_backup.delete_note(note_id, session.get("username", ""))
        if not deleted:
            flash("Note not found or not yours.", "error")
        return redirect(url_for("discussion"))

    # ── Change Password / Profile ──────────────────────────────────────────

    @app.route("/change-password", methods=["GET", "POST"])
    @auth.login_required
    def change_password():
        if request.method == "POST":
            current      = request.form.get("current_password", "").strip()
            new_pass     = request.form.get("new_password", "").strip()
            confirm      = request.form.get("confirm_password", "").strip()
            new_username = request.form.get("new_username", "").strip()
            new_dispname = request.form.get("new_display_name", "").strip()
            username     = session.get("username", "")
            # Forms in Settings post next=settings so errors/success stay on that page
            from_settings = request.form.get("next") == "settings"
            back = url_for("settings") if from_settings else url_for("change_password")

            user = xl.get_user(username)
            if not user or not auth.verify_password(current, user["password"]):
                flash("Current password is incorrect.", "error")
                return redirect(back)

            # Validate new username
            if not new_username:
                flash("Username cannot be empty.", "error")
                return redirect(back)
            if not new_dispname:
                flash("Display name cannot be empty.", "error")
                return redirect(back)
            # Check username collision (allow keeping same username)
            if new_username != username and xl.get_user(new_username):
                flash(f"Username '{new_username}' is already taken.", "error")
                return redirect(back)

            # Password change is optional — only validate if user typed something
            validated_pass = None
            if new_pass or confirm:
                err = _validate_password(new_pass)
                if err:
                    flash(err, "error")
                    return redirect(back)
                if new_pass == current:
                    flash("New password must be different from your current password.", "error")
                    return redirect(back)
                if new_pass != confirm:
                    flash("New passwords do not match.", "error")
                    return redirect(back)
                validated_pass = new_pass

            hashed_pass = auth.hash_password(validated_pass) if validated_pass else None
            xl.update_user_profile(username, new_username, new_dispname, hashed_pass)
            session["username"]     = new_username
            session["display_name"] = new_dispname
            db_backup.log_activity("update_profile", new_username, new_dispname,
                                   "Profile updated" + (" + password" if validated_pass else ""))
            if from_settings:
                flash("Password updated successfully." if validated_pass else "Settings saved.", "success")
                return redirect(url_for("settings"))
            flash("Profile updated successfully.", "success")
            return redirect(url_for("dashboard"))
        return render_template("change_password.html",
                               current_username=session.get("username", ""),
                               current_display=session.get("display_name", ""))

    @app.route("/settings")
    @auth.login_required
    def settings():
        return render_template("settings.html",
                               current_username=session.get("username", ""),
                               current_display=session.get("display_name", ""),
                               role=session.get("role", ""))

    # ── Backup ─────────────────────────────────────────────────────────────

    @app.route("/backup")
    @auth.manager_required
    def backup_status():
        return render_template("backup.html", tasks=db_backup.get_tasks_backup(),
                               users=db_backup.get_users_backup(),
                               last_sync=db_backup.last_sync_time())

    @app.route("/backup/sync", methods=["POST"])
    @auth.manager_required
    def backup_sync():
        t_count, u_count = db_backup.sync_from_excel()
        flash(f"SQLite synced: {t_count} tasks, {u_count} users.", "success")
        return redirect(url_for("backup_status"))

    @app.route("/onedrive/push", methods=["POST"])
    @auth.manager_required
    def onedrive_push():
        """Manually push latest data to the manager's OneDrive."""
        import onedrive_sync
        if not onedrive_sync.is_configured():
            flash(
                "OneDrive sync is not configured. "
                "Set AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET "
                "and ONEDRIVE_USER_EMAIL in Railway environment variables.",
                "error",
            )
            return redirect(url_for("backup_status"))
        ok, msg = onedrive_sync.push_to_onedrive_sync()
        flash(msg, "success" if ok else "error")
        return redirect(url_for("backup_status"))

    # ── Project Tasks API ─────────────────────────────────────────────────────

    @app.route("/api/project/<int:pid>/tasks")
    @auth.login_required
    def api_project_tasks(pid: int):
        import db_projects
        return __import__("flask").jsonify(db_projects.get_project_tasks(pid))

    @app.route("/api/project/<int:pid>/task/add", methods=["POST"])
    @auth.manager_required
    def api_project_task_add(pid: int):
        from app import emit_update
        import db_projects
        data = request.get_json(force=True) or {}
        title = data.get("title", "").strip()
        assignee = data.get("assignee", "").strip()
        if not title:
            return __import__("flask").jsonify({"ok": False, "error": "title required"}), 400
        new_id = db_projects.add_project_task(pid, title, assignee)
        emit_update("project_updated", {"project_id": pid})
        return __import__("flask").jsonify({"ok": True, "id": new_id})

    @app.route("/api/project/task/<int:tid>/update", methods=["POST"])
    @auth.manager_required
    def api_project_task_update(tid: int):
        from app import emit_update
        import db_projects
        data = request.get_json(force=True) or {}
        title = data.get("title", "").strip()
        status = data.get("status", "To Do")
        assignee = data.get("assignee", "").strip()
        if not title:
            return __import__("flask").jsonify({"ok": False, "error": "title required"}), 400
        db_projects.update_project_task(tid, title, status, assignee)
        # get project_id for emit
        from db_backup import get_connection
        with get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT project_id FROM project_tasks WHERE id=%s", (tid,))
            row = cur.fetchone()
            pid = row[0] if row else 0
        emit_update("project_updated", {"project_id": pid})
        return __import__("flask").jsonify({"ok": True})

    @app.route("/api/project/task/<int:tid>/delete", methods=["POST"])
    @auth.manager_required
    def api_project_task_delete(tid: int):
        from app import emit_update
        import db_projects
        from db_backup import get_connection
        with get_connection() as con:
            cur = con.cursor()
            cur.execute("SELECT project_id FROM project_tasks WHERE id=%s", (tid,))
            row = cur.fetchone()
            pid = row[0] if row else 0
        db_projects.delete_project_task(tid)
        emit_update("project_updated", {"project_id": pid})
        return __import__("flask").jsonify({"ok": True})

    @app.route("/api/project/task/<int:tid>/reorder", methods=["POST"])
    @auth.manager_required
    def api_project_task_reorder(tid: int):
        import db_projects
        data = request.get_json(force=True) or {}
        db_projects.reorder_project_task(tid, int(data.get("sort_order", 0)))
        return __import__("flask").jsonify({"ok": True})

    @app.route("/api/project/<int:pid>/member/add", methods=["POST"])
    @auth.manager_required
    def api_project_member_add(pid: int):
        from app import emit_update
        from db_backup import get_connection
        data = request.get_json(force=True) or {}
        member = data.get("member", "").strip()
        if not member:
            return __import__("flask").jsonify({"ok": False, "error": "member required"}), 400
        with get_connection() as con:
            cur = con.cursor()
            cur.execute(
                "INSERT INTO project_members (project_id, team_member) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                (pid, member))
        emit_update("project_updated", {"project_id": pid})
        return __import__("flask").jsonify({"ok": True})

    @app.route("/api/project/<int:pid>/member/remove", methods=["POST"])
    @auth.manager_required
    def api_project_member_remove(pid: int):
        from app import emit_update
        from db_backup import get_connection
        data = request.get_json(force=True) or {}
        member = data.get("member", "").strip()
        if not member:
            return __import__("flask").jsonify({"ok": False, "error": "member required"}), 400
        with get_connection() as con:
            cur = con.cursor()
            cur.execute(
                "DELETE FROM project_members WHERE project_id=%s AND team_member=%s",
                (pid, member))
        emit_update("project_updated", {"project_id": pid})
        return __import__("flask").jsonify({"ok": True})
