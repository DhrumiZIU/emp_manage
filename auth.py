"""Session-based auth + permission helpers."""
from __future__ import annotations
from functools import wraps
from flask import redirect, session, url_for
import bcrypt as _bcrypt


def hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode(), _bcrypt.gensalt()).decode()


def verify_password(plain: str, stored: str) -> bool:
    try:
        if stored.startswith("$2b$") or stored.startswith("$2a$"):
            return _bcrypt.checkpw(plain.encode(), stored.encode())
    except Exception:
        pass
    return plain == stored  # legacy plain-text fallback


def login_user(username: str, password: str) -> bool:
    import db_backup
    user = db_backup.get_user_db(username)
    if user and verify_password(password, user["password"]):
        session["username"] = username
        session["role"] = user["role"]
        session["display_name"] = user["display_name"]
        session["team_name"] = user.get("team_name", "")
        return True
    return False


def logout_user():
    session.clear()


def is_manager() -> bool:
    return session.get("role") == "manager"


def can_edit_task(task_member: str) -> bool:
    if is_manager():
        return True
    return session.get("team_name") == task_member


def can_delete_task() -> bool:
    return is_manager()


def can_manage_users() -> bool:
    return is_manager()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def manager_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        if not is_manager():
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


def member_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        if is_manager():
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated
