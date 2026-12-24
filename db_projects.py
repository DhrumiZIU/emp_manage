"""Postgres CRUD for projects and project_members tables."""
from __future__ import annotations




def get_projects() -> list[dict]:
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("SELECT * FROM projects ORDER BY created_at DESC")
        cols = [d[0] for d in cur.description]
        projects = [dict(zip(cols, row)) for row in cur.fetchall()]
        for p in projects:
            cur.execute(
                "SELECT team_member FROM project_members WHERE project_id=%s", (p["id"],)
            )
            p["members"] = [r[0] for r in cur.fetchall()]
    return projects


def add_project(name: str, description: str, status: str, members: list[str]) -> int:
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute(
            "INSERT INTO projects (name, description, status) VALUES (%s,%s,%s) RETURNING id",
            (name, description, status),
        )
        pid = cur.fetchone()[0]
        for m in members:
            cur.execute(
                "INSERT INTO project_members VALUES (%s,%s) ON CONFLICT DO NOTHING", (pid, m)
            )
    return pid


def update_project(pid: int, name: str, description: str, status: str, members: list[str] | None):
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute(
            "UPDATE projects SET name=%s, description=%s, status=%s WHERE id=%s",
            (name, description, status, pid),
        )
        # members=None means "leave membership untouched" (e.g. status-only edits)
        if members is not None:
            cur.execute("DELETE FROM project_members WHERE project_id=%s", (pid,))
            for m in members:
                cur.execute(
                    "INSERT INTO project_members VALUES (%s,%s) ON CONFLICT DO NOTHING", (pid, m)
                )


def delete_project(pid: int):
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("DELETE FROM project_members WHERE project_id=%s", (pid,))
        cur.execute("DELETE FROM projects WHERE id=%s", (pid,))


# ── Project Tasks ─────────────────────────────────────────────────────────────

def add_project_task(pid: int, title: str, assignee: str = "") -> int:
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute(
            "SELECT COALESCE(MAX(sort_order), 0) FROM project_tasks WHERE project_id=%s", (pid,)
        )
        max_order = cur.fetchone()[0] or 0
        cur.execute(
            "INSERT INTO project_tasks (project_id, title, assignee, sort_order)"
            " VALUES (%s,%s,%s,%s) RETURNING id",
            (pid, title, assignee, max_order + 1)
        )
        return cur.fetchone()[0]


def delete_project_task(task_id: int):
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("DELETE FROM project_tasks WHERE id=%s", (task_id,))


def reorder_project_task(task_id: int, new_sort_order: int):
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("UPDATE project_tasks SET sort_order=%s WHERE id=%s", (new_sort_order, task_id))


def get_project_members(pid: int) -> list[str]:
    from db_backup import get_connection
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("SELECT team_member FROM project_members WHERE project_id=%s", (pid,))
        return [r[0] for r in cur.fetchall()]
