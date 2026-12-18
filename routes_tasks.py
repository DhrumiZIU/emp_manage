"""Task CRUD routes — registered onto the main app."""
from __future__ import annotations
from datetime import date, datetime
from flask import flash, jsonify, redirect, render_template, request, session, url_for
import auth
import excel_utils as xl
import db_backup
from config import PRIORITY_OPTIONS, STATUS_OPTIONS


def register(app):
    @app.route("/task/add", methods=["GET", "POST"])
    @auth.login_required
    def add_task():
        if not auth.is_manager():
            flash("Task assignment is handled from the dashboard.", "error")
            return redirect(url_for("dashboard"))
        all_users = xl.get_all_users()
        members = [u["display_name"] or u["username"] for u in all_users if u.get("display_name") or u.get("username")]
        if request.method == "POST":
            raw_date  = request.form.get("task_date") or str(date.today())
            member    = request.form.get("team_member", "").strip()
            # Members can only assign tasks to themselves
            if not auth.is_manager():
                member = session.get("team_name") or session.get("display_name") or session.get("username", "")
            task      = request.form.get("task", "").strip()
            priority  = request.form.get("priority", "Medium")
            dll       = request.form.get("done_looks_like", "").strip()
            hrs_raw   = request.form.get("est_hours", "").strip()
            est_hours = float(hrs_raw) if hrs_raw else None
            assigned_by = session.get("display_name") or session.get("username", "")
            if not task or not member:
                flash("Task description and team member are required.", "error")
            else:
                d = datetime.strptime(raw_date, "%Y-%m-%d").date()
                if not auth.is_manager() and d < date.today():
                    flash("You cannot add tasks for past dates.", "error")
                    return redirect(url_for("add_task"))
                # Write to Excel (manager view) then immediately write to SQLite
                excel_row = xl.add_task(d, member, task, priority, dll, est_hours)
                db_backup.write_task_db(excel_row, d, member, task, priority,
                                        "Not started", dll, est_hours, "",
                                        assigned_by=assigned_by)
                db_backup.log_activity("add_task", session.get("username", ""),
                                       session.get("display_name", ""),
                                       f"Task for {member}: {task[:60]}")
                flash(f"Task added for {member}.", "success")
                return redirect(url_for("dashboard"))
        return render_template("add_task.html", members=members,
                               priorities=PRIORITY_OPTIONS, today=date.today(),
                               is_manager=auth.is_manager())

    @app.route("/task/edit/<int:task_id>", methods=["GET", "POST"])
    @auth.login_required
    def edit_task(task_id: int):
        all_tasks = db_backup.get_all_tasks_history()
        task = next((t for t in all_tasks if t["id"] == task_id), None)
        if not task:
            flash("Task not found.", "error")
            return redirect(url_for("dashboard"))
        if not auth.can_edit_task(task["team_member"]):
            flash("You can only edit your own tasks.", "error")
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            if auth.is_manager():
                t_text = request.form.get("task", task["task"])
                t_pri  = request.form.get("priority", task["priority"])
                t_stat = request.form.get("status", task["status"])
                t_dll  = request.form.get("done_looks_like", task["done_looks_like"] or "")
                t_hrs  = float(request.form.get("est_hours") or 0) or None
                t_7pm  = request.form.get("update_7pm", task["update_7pm"] or "")
                t_desc = request.form.get("description", task.get("description") or "")
                db_backup.update_task_full_by_id(task_id, task["date"], task["team_member"],
                                                 t_text, t_pri, t_stat, t_dll, t_hrs, t_7pm, t_desc)
            else:
                t_stat = request.form.get("status", task["status"])
                t_7pm  = request.form.get("update_7pm", task["update_7pm"] or "")
                t_desc = request.form.get("description", task.get("description") or "")
                db_backup.update_task_status_by_id(task_id, t_stat, t_7pm, t_desc)
            db_backup.log_activity("update_task", session.get("username", ""),
                                   session.get("display_name", ""),
                                   f"ID {task_id}: {task.get('task','')[:60]}")
            flash("Task updated.", "success")
            back = request.form.get("back") or url_for("dashboard")
            return redirect(back)
        back = request.referrer or url_for("dashboard")
        return render_template("edit_task.html", task=task,
                               statuses=STATUS_OPTIONS, priorities=PRIORITY_OPTIONS,
                               is_manager=auth.is_manager(), back=back)

    @app.route("/task/status/<int:task_id>", methods=["POST"])
    @auth.login_required
    def quick_status(task_id: int):
        """Inline status update from the dashboard — no full edit page needed."""
        tasks = db_backup.get_tasks_db()
        task  = next((t for t in tasks if t["id"] == task_id), None)
        if not task or not auth.can_edit_task(task["team_member"]):
            flash("Not allowed.", "error")
            return redirect(url_for("dashboard"))
        new_status = request.form.get("status", "").strip()
        if new_status not in STATUS_OPTIONS:
            flash("Invalid status.", "error")
            return redirect(url_for("dashboard"))
        db_backup.update_task_status_by_id(task_id, new_status, task.get("update_7pm") or "")
        db_backup.log_activity("status_change", session.get("username", ""),
                               session.get("display_name", ""),
                               f"ID {task_id} → {new_status}")
        # AJAX callers send X-Requested-With header
        from flask import jsonify
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"ok": True, "status": new_status})
        return redirect(request.referrer or url_for("dashboard"))

    @app.route("/task/delete/<int:row_num>", methods=["POST"])
    @auth.manager_required
    def delete_task(row_num: int):
        xl.delete_task(row_num)
        db_backup.delete_task_db(row_num)
        db_backup.log_activity("delete_task", session.get("username", ""),
                               session.get("display_name", ""), f"Row {row_num}")
        flash("Task deleted.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/task/delete/id/<int:task_id>", methods=["POST"])
    @auth.manager_required
    def delete_task_by_id(task_id: int):
        db_backup.delete_task_by_id(task_id)
        db_backup.log_activity("delete_task", session.get("username", ""),
                               session.get("display_name", ""), f"ID {task_id}")
        flash("Task deleted.", "success")
        # Preserve the current view (today/tomorrow/all) so user stays on the same tab
        return redirect(request.referrer or url_for("dashboard"))

    @app.route("/meeting")
    @auth.login_required
    def meeting():
        return redirect(url_for("dashboard"))

    @app.route("/meeting/history")
    @auth.login_required
    def meeting_history():
        return redirect(url_for("dashboard"))

    # ── Kanban real-time API ──────────────────────────────────────────────────

    @app.route("/api/task/move", methods=["POST"])
    @auth.manager_required
    def api_task_move():
        from app import emit_update
        data = request.get_json(force=True) or {}
        task_id = data.get("task_id")
        new_member = data.get("new_member", "").strip()
        if not task_id or not new_member:
            return jsonify({"ok": False, "error": "task_id and new_member required"}), 400
        tasks = db_backup.get_tasks_db()
        task = next((t for t in tasks if t["id"] == int(task_id)), None)
        if not task:
            return jsonify({"ok": False, "error": "task not found"}), 404
        if task["team_member"] == new_member:
            return jsonify({"ok": True, "noop": True})
        db_backup.update_task_member(int(task_id), new_member)
        db_backup.log_activity("move_task", session.get("username", ""),
                               session.get("display_name", ""),
                               f"ID {task_id} → {new_member}")
        emit_update("task_moved", {"task_id": int(task_id), "new_member": new_member,
                                   "by": session.get("display_name", "")})
        return jsonify({"ok": True})

    @app.route("/api/task/status-update", methods=["POST"])
    @auth.login_required
    def api_task_status_update():
        from app import emit_update
        data = request.get_json(force=True) or {}
        task_id = data.get("task_id")
        new_status = data.get("status", "").strip()
        if not task_id or not new_status:
            return jsonify({"ok": False, "error": "task_id and status required"}), 400
        if new_status not in STATUS_OPTIONS:
            return jsonify({"ok": False, "error": "invalid status"}), 400
        tasks = db_backup.get_tasks_db()
        task = next((t for t in tasks if t["id"] == int(task_id)), None)
        if not task:
            return jsonify({"ok": False, "error": "task not found"}), 404
        if not auth.can_edit_task(task["team_member"]):
            return jsonify({"ok": False, "error": "not allowed"}), 403
        db_backup.update_task_status_by_id(int(task_id), new_status, task.get("update_7pm") or "")
        db_backup.log_activity("status_change", session.get("username", ""),
                               session.get("display_name", ""),
                               f"ID {task_id} → {new_status}")
        emit_update("task_status", {"task_id": int(task_id), "status": new_status,
                                    "by": session.get("display_name", "")})
        return jsonify({"ok": True, "status": new_status})

    @app.route("/api/task/add", methods=["POST"])
    @auth.login_required
    def api_task_add():
        from app import emit_update
        data = request.get_json(force=True) or {}
        task_text = data.get("task", "").strip()
        description = data.get("description", "").strip()
        priority = data.get("priority", "Medium")
        # Members can only add tasks for themselves
        if auth.is_manager():
            member = data.get("member", "").strip()
        else:
            member = (session.get("team_name") or session.get("display_name") or
                      session.get("username", "")).strip()
        if not member or not task_text:
            return jsonify({"ok": False, "error": "member and task required"}), 400
        project_id = None
        raw_pid = str(data.get("project_id") or "").strip()
        if raw_pid:
            try:
                project_id = int(raw_pid)
            except ValueError:
                return jsonify({"ok": False, "error": "invalid project"}), 400
            if member not in db_backup.get_project_members(project_id):
                return jsonify({"ok": False, "error": f"{member} is not a member of that project"}), 400
        assigned_by = session.get("display_name") or session.get("username", "")
        excel_row = xl.add_task(date.today(), member, task_text, priority, "")
        db_backup.write_task_db(excel_row, date.today(), member, task_text, priority,
                                "Not started", "", None, "", assigned_by=assigned_by,
                                description=description)
        # Guarantee description is saved — xl.add_task may have pre-inserted the row
        # without description when Excel is unavailable, causing write_task_db to skip.
        if description:
            db_backup.set_task_description_by_excel_row(excel_row, description)
        db_backup.set_task_project_by_excel_row(excel_row, project_id)
        db_backup.log_activity("add_task", session.get("username", ""),
                               session.get("display_name", ""),
                               f"Task for {member}: {task_text[:60]}")
        emit_update("board_refresh", {"by": assigned_by})
        return jsonify({"ok": True})

    @app.route("/api/task/delete-id", methods=["POST"])
    @auth.manager_required
    def api_task_delete_id():
        from app import emit_update
        data = request.get_json(force=True) or {}
        task_id = data.get("task_id")
        if not task_id:
            return jsonify({"ok": False, "error": "task_id required"}), 400
        db_backup.delete_task_by_id(int(task_id))
        db_backup.log_activity("delete_task", session.get("username", ""),
                               session.get("display_name", ""), f"ID {task_id}")
        emit_update("board_refresh", {"by": session.get("display_name", "")})
        return jsonify({"ok": True})
