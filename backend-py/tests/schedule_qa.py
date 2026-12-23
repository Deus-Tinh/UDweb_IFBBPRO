"""HTTP fixtures shared by the scheduling suites. Only run on isolated QA databases."""
from __future__ import annotations

from typing import Any

from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json

from app.core.auth import issue_access_token
from app.db import create_connection, execute_stmt, query_one, query_scalar


class ScheduleQA(TestTracker):
    def __init__(self, script_name: str):
        super().__init__()
        self.api = enforce_isolated_qa_env(script_name)
        self.conn = create_connection()
        self.tokens: dict[str, str] = {}
        self.created: set[tuple[str, int]] = set()
        for role in ("admin", "staff", "teacher", "student"):
            row = query_one(
                self.conn,
                """SELECT id, email, role, session_version FROM users
                   WHERE role = %s AND is_active = 1 ORDER BY id LIMIT 1""",
                (role,),
            )
            assert row
            self.tokens[role] = issue_access_token(row)
            if role == "teacher":
                self.teacher_id = query_scalar(
                    self.conn, "SELECT id FROM teachers WHERE user_id = %s", (row["id"],)
                )

    def check(
        self, role: str, method: str, path: str, status: int,
        body: dict[str, Any] | None = None, code: str | None = None,
    ) -> dict[str, Any]:
        response = http_json(self.api, method, path, body, self.tokens.get(role))
        payload = response["body"]
        ok = response["status"] == status and (code is None or payload.get("code") == code)
        label = f"{role} {method} {path} -> {status} {code or ''}"
        self.assert_true(ok, label if ok else f"{label} (got {response['status']} {payload.get('code')})")
        data = payload.get("data", {})
        if method == "POST" and response["status"] == 201:
            self.created.add((path.rsplit("/", 1)[-1].replace("-", "_"), data["id"]))
        return data

    def cleanup(self) -> None:
        try:
            for table in (
                "schedules", "classes", "time_slots", "holidays", "room_closures", "rooms",
                "campuses", "teachers", "courses", "students",
            ):
                for target, target_id in self.created:
                    if table == target:
                        if table == "classes":
                            execute_stmt(
                                self.conn, """DELETE a FROM audit_logs a JOIN schedule_versions v
                                              ON a.target_id = v.id AND a.target_table = 'schedule_versions'
                                              WHERE v.class_id = %s""", (target_id,),
                            )
                            execute_stmt(self.conn, "DELETE FROM schedule_versions WHERE class_id=%s", (target_id,))
                        execute_stmt(self.conn, f"DELETE FROM {table} WHERE id = %s", (target_id,))
                        execute_stmt(
                            self.conn, "DELETE FROM audit_logs WHERE target_table = %s AND target_id = %s",
                            (table, target_id),
                        )
        finally:
            self.conn.close()
