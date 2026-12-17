import csv
import io
import json
import re
from datetime import datetime
from typing import Any, Optional

from config import UPLOADS_DIR
from db import db_transaction, get_connection, local_today_iso, utc_now_iso
from pdf_export import SimplePDFBuilder


class ValidationError(Exception):
    pass


class NotFoundError(Exception):
    pass


def generate_code(conn, table: str, col: str, prefix: str, width: int = 3) -> str:
    rows = conn.execute(f"SELECT {col} FROM {table} WHERE {col} LIKE ?", (f"{prefix}%",)).fetchall()
    max_num = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for r in rows:
        m = pattern.match(r[col] or "")
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"


def _row_to_dict(row) -> dict[str, Any]:
    return dict(row) if row is not None else {}


def _calc_attendance_stats(records: list[dict[str, Any]]) -> dict[str, Any]:
    total_records = len(records)
    present = sum(1 for r in records if r["status"] == "Present")
    late = sum(1 for r in records if r["status"] == "Late")
    half_day = sum(1 for r in records if r["status"] == "Half-day")
    absent = sum(1 for r in records if r["status"] == "Absent")
    excused = sum(1 for r in records if r["status"] == "Excused")
    total_hours = round(sum(float(r["hours_attended"] or 0) for r in records), 2)
    countable_days = total_records - excused
    effective_present = present + late + (0.5 * half_day)
    if countable_days > 0:
        pct = round((effective_present / countable_days) * 100.0, 1)
    elif total_records > 0:
        pct = 100.0
    else:
        pct = 0.0
    return {
        "total_days": total_records,
        "countable_days": countable_days,
        "present_days": present,
        "late_days": late,
        "half_days": half_day,
        "absent_days": absent,
        "excused_days": excused,
        "days_attended": round(effective_present, 1),
        "total_hours": total_hours,
        "attendance_percentage": pct,
    }


def _check_batch_capacity(conn, batch_pk: int, exclude_trainee_pk: Optional[int] = None) -> None:
    batch = conn.execute(
        "SELECT id, batch_name, max_capacity, status FROM batches WHERE id = ?",
        (batch_pk,),
    ).fetchone()
    if not batch:
        raise ValidationError("Selected batch does not exist.")
    if batch["status"] == "Archived":
        raise ValidationError("Cannot assign trainees to an Archived batch.")

    if exclude_trainee_pk is not None:
        cnt_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM trainees
            WHERE batch_pk = ? AND status = 'Active' AND is_archived = 0 AND id != ?
            """,
            (batch_pk, exclude_trainee_pk),
        ).fetchone()
    else:
        cnt_row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM trainees
            WHERE batch_pk = ? AND status = 'Active' AND is_archived = 0
            """,
            (batch_pk,),
        ).fetchone()

    current_count = cnt_row["cnt"] if cnt_row else 0
    if current_count >= batch["max_capacity"]:
        raise ValidationError(
            f"Batch '{batch['batch_name']}' has reached its maximum capacity of {batch['max_capacity']} active trainees. "
            "Increase the batch capacity in Batches before adding more trainees."
        )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def get_dashboard_data() -> dict[str, Any]:
    conn = get_connection()
    try:
        total_trainees = conn.execute(
            "SELECT COUNT(*) AS c FROM trainees WHERE is_archived = 0"
        ).fetchone()["c"]
        active_trainees = conn.execute(
            "SELECT COUNT(*) AS c FROM trainees WHERE is_archived = 0 AND status = 'Active'"
        ).fetchone()["c"]
        active_batches = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE status = 'Active'"
        ).fetchone()["c"]
        total_trainers = conn.execute(
            "SELECT COUNT(*) AS c FROM trainers WHERE is_archived = 0 AND status = 'Active'"
        ).fetchone()["c"]

        att_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.status, a.hours_attended
                FROM attendance_records a
                JOIN trainees t ON t.id = a.trainee_pk
                WHERE t.is_archived = 0
                """
            ).fetchall()
        ]
        att_summary = _calc_attendance_stats(att_rows)

        assessments_completed = conn.execute("SELECT COUNT(*) AS c FROM assessments").fetchone()["c"]
        competent_task_count = conn.execute(
            """
            SELECT COUNT(DISTINCT trainee_pk || ':' || task_pk) AS c
            FROM assessments
            WHERE overall_result = 'Competent'
            """
        ).fetchone()["c"]
        assessments_awaiting_review = conn.execute(
            """
            SELECT COUNT(*) AS c FROM practice_attempts pa
            JOIN trainees t ON t.id = pa.trainee_pk
            WHERE t.is_archived = 0 AND pa.assessment_status IN ('Not assessed', 'Reassessment required')
            """
        ).fetchone()["c"]

        recent_trainees = [
            dict(r)
            for r in conn.execute(
                """
                SELECT t.id, t.trainee_id, t.full_name, t.age, t.education_qualification,
                       t.joining_date, t.status, t.is_demo, b.batch_name
                FROM trainees t
                LEFT JOIN batches b ON b.id = t.batch_pk
                WHERE t.is_archived = 0
                ORDER BY t.created_at DESC, t.id DESC
                LIMIT 6
                """
            ).fetchall()
        ]

        recent_attendance = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.id, a.attendance_date, a.status, a.hours_attended, a.remarks, a.is_demo,
                       t.trainee_id, t.full_name AS trainee_name, b.batch_name
                FROM attendance_records a
                JOIN trainees t ON t.id = a.trainee_pk
                JOIN batches b ON b.id = a.batch_pk
                ORDER BY a.attendance_date DESC, a.updated_at DESC
                LIMIT 8
                """
            ).fetchall()
        ]

        pending_assessments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT pa.id, pa.attempt_id, pa.attempt_number, pa.attempt_date, pa.assessment_status, pa.is_demo,
                       t.id AS trainee_pk, t.trainee_id, t.full_name AS trainee_name,
                       pt.id AS task_pk, pt.task_id, pt.title AS task_title,
                       tnr.full_name AS trainer_name, b.batch_name
                FROM practice_attempts pa
                JOIN trainees t ON t.id = pa.trainee_pk
                JOIN practical_tasks pt ON pt.id = pa.task_pk
                LEFT JOIN trainers tnr ON tnr.id = pa.trainer_pk
                LEFT JOIN batches b ON b.id = pa.batch_pk
                WHERE t.is_archived = 0 AND pa.assessment_status IN ('Not assessed', 'Reassessment required')
                ORDER BY pa.attempt_date DESC, pa.id DESC
                LIMIT 8
                """
            ).fetchall()
        ]

        # Module progress
        modules = conn.execute(
            """
            SELECT id, module_code, title, planned_hours, learn_hours, practise_hours, prove_hours, is_demo
            FROM modules WHERE is_archived = 0 ORDER BY sort_order, id
            """
        ).fetchall()
        module_progress = []
        total_learn_h = 0.0
        total_practise_h = 0.0
        total_prove_h = 0.0
        total_planned_h = 0.0
        for m in modules:
            total_planned_h += float(m["planned_hours"] or 0)
            total_learn_h += float(m["learn_hours"] or 0)
            total_practise_h += float(m["practise_hours"] or 0)
            total_prove_h += float(m["prove_hours"] or 0)
            total_lessons = conn.execute(
                "SELECT COUNT(*) AS c FROM lessons WHERE module_pk = ?", (m["id"],)
            ).fetchone()["c"]
            completions = conn.execute(
                """
                SELECT COUNT(*) AS c FROM lesson_completions lc
                JOIN lessons l ON l.id = lc.lesson_pk
                JOIN trainees t ON t.id = lc.trainee_pk
                WHERE l.module_pk = ? AND t.is_archived = 0 AND t.status = 'Active'
                """,
                (m["id"],),
            ).fetchone()["c"]
            expected_total = max(1, total_lessons * max(1, active_trainees))
            pct = round(min(100.0, (completions / expected_total) * 100.0), 1) if total_lessons > 0 and active_trainees > 0 else 0.0
            quiz_attempts_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM quiz_attempts WHERE module_pk = ?", (m["id"],)
            ).fetchone()["c"]
            module_progress.append(
                {
                    "id": m["id"],
                    "module_code": m["module_code"],
                    "title": m["title"],
                    "planned_hours": m["planned_hours"],
                    "learn_hours": m["learn_hours"],
                    "practise_hours": m["practise_hours"],
                    "prove_hours": m["prove_hours"],
                    "total_lessons": total_lessons,
                    "completions_count": completions,
                    "completion_percentage": pct,
                    "quiz_attempts_count": quiz_attempts_cnt,
                    "is_demo": m["is_demo"],
                }
            )

        # Competency status distribution across practice attempts
        comp_rows = conn.execute(
            """
            SELECT pa.assessment_status, COUNT(*) AS cnt
            FROM practice_attempts pa
            JOIN trainees t ON t.id = pa.trainee_pk
            WHERE t.is_archived = 0
            GROUP BY pa.assessment_status
            """
        ).fetchall()
        comp_map = {r["assessment_status"]: r["cnt"] for r in comp_rows}
        competency_distribution = [
            {"status": "Competent", "count": comp_map.get("Competent", 0)},
            {"status": "Needs practice", "count": comp_map.get("Needs practice", 0)},
            {"status": "Reassessment required", "count": comp_map.get("Reassessment required", 0)},
            {"status": "Not assessed", "count": comp_map.get("Not assessed", 0)},
        ]

        recent_practical_activity = [
            dict(r)
            for r in conn.execute(
                """
                SELECT pa.id, pa.attempt_id, pa.attempt_number, pa.attempt_date, pa.duration_minutes,
                       pa.assessment_status, pa.is_demo,
                       t.trainee_id, t.full_name AS trainee_name,
                       pt.task_id, pt.title AS task_title, pt.vehicle_type,
                       tnr.full_name AS trainer_name
                FROM practice_attempts pa
                JOIN trainees t ON t.id = pa.trainee_pk
                JOIN practical_tasks pt ON pt.id = pa.task_pk
                LEFT JOIN trainers tnr ON tnr.id = pa.trainer_pk
                WHERE t.is_archived = 0
                ORDER BY pa.attempt_date DESC, pa.id DESC
                LIMIT 8
                """
            ).fetchall()
        ]

        # Alerts for incomplete records
        alerts: list[dict[str, str]] = []
        unassigned_trainees = conn.execute(
            "SELECT COUNT(*) AS c FROM trainees WHERE is_archived = 0 AND status = 'Active' AND batch_pk IS NULL"
        ).fetchone()["c"]
        if unassigned_trainees > 0:
            alerts.append({
                "severity": "warning",
                "title": f"{unassigned_trainees} active trainee(s) not assigned to a batch",
                "action_page": "trainees",
            })

        batches_without_trainers = conn.execute(
            """
            SELECT COUNT(*) AS c FROM batches b
            WHERE b.status IN ('Planned', 'Active')
              AND NOT EXISTS (SELECT 1 FROM batch_trainers bt WHERE bt.batch_pk = b.id)
            """
        ).fetchone()["c"]
        if batches_without_trainers > 0:
            alerts.append({
                "severity": "warning",
                "title": f"{batches_without_trainers} active/planned batch(es) have no trainer assigned",
                "action_page": "batches",
            })

        if assessments_awaiting_review > 0:
            alerts.append({
                "severity": "info",
                "title": f"{assessments_awaiting_review} practical attempt(s) pending assessment or reassessment",
                "action_page": "assessments",
            })

        attempts_without_photos = conn.execute(
            """
            SELECT COUNT(*) AS c FROM practice_attempts pa
            JOIN trainees t ON t.id = pa.trainee_pk
            WHERE t.is_archived = 0
              AND NOT EXISTS (SELECT 1 FROM evidence_photos ep WHERE ep.attempt_pk = pa.id)
            """
        ).fetchone()["c"]
        if attempts_without_photos > 0:
            alerts.append({
                "severity": "info",
                "title": f"{attempts_without_photos} practical attempt(s) do not have photo evidence attached",
                "action_page": "gallery",
            })

        active_tr_rows = conn.execute(
            "SELECT id FROM trainees WHERE is_archived = 0 AND status = 'Active'"
        ).fetchall()
        low_att_count = 0
        for atr in active_tr_rows:
            t_att = [
                dict(r)
                for r in conn.execute(
                    "SELECT status, hours_attended FROM attendance_records WHERE trainee_pk = ?",
                    (atr["id"],),
                ).fetchall()
            ]
            if t_att and _calc_attendance_stats(t_att)["attendance_percentage"] < 75.0:
                low_att_count += 1
        if low_att_count > 0:
            alerts.append({
                "severity": "warning",
                "title": f"{low_att_count} active trainee(s) have attendance below 75%",
                "action_page": "attendance",
            })

        demo_count = conn.execute("SELECT COUNT(*) AS c FROM trainees WHERE is_demo = 1").fetchone()["c"]

        return {
            "summary": {
                "total_trainees": total_trainees,
                "active_trainees": active_trainees,
                "active_batches": active_batches,
                "total_trainers": total_trainers,
                "average_attendance": att_summary["attendance_percentage"],
                "training_hours_completed": att_summary["total_hours"],
                "practical_assessments_completed": assessments_completed,
                "competent_task_count": competent_task_count,
                "assessments_awaiting_review": assessments_awaiting_review,
            },
            "recent_trainees": recent_trainees,
            "recent_attendance": recent_attendance,
            "pending_assessments": pending_assessments,
            "module_progress": module_progress,
            "curriculum_stage_summary": {
                "total_hours": round(total_planned_h, 1),
                "learn_hours": round(total_learn_h, 1),
                "practise_hours": round(total_practise_h, 1),
                "prove_hours": round(total_prove_h, 1),
            },
            "competency_distribution": competency_distribution,
            "recent_practical_activity": recent_practical_activity,
            "alerts": alerts,
            "has_demo_data": demo_count > 0,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Trainers
# ---------------------------------------------------------------------------

def list_trainers(include_archived: bool = False) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        where = "" if include_archived else "WHERE t.is_archived = 0"
        rows = conn.execute(
            f"""
            SELECT t.* FROM trainers t
            {where}
            ORDER BY t.is_archived ASC, t.status ASC, t.full_name ASC
            """
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            batches = conn.execute(
                """
                SELECT b.id, b.batch_id, b.batch_name, b.status
                FROM batch_trainers bt
                JOIN batches b ON b.id = bt.batch_pk
                WHERE bt.trainer_pk = ?
                ORDER BY b.start_date DESC
                """,
                (r["id"],),
            ).fetchall()
            d["assigned_batches"] = [dict(b) for b in batches]
            result.append(d)
        return result
    finally:
        conn.close()


def create_trainer(data: dict[str, Any]) -> dict[str, Any]:
    full_name = (data.get("full_name") or "").strip()
    if not full_name:
        raise ValidationError("Trainer full name is required.")
    status = data.get("status") or "Active"
    if status not in ("Active", "Inactive"):
        raise ValidationError("Trainer status must be Active or Inactive.")
    now = utc_now_iso()
    with db_transaction() as conn:
        trainer_id = (data.get("trainer_id") or "").strip() or generate_code(conn, "trainers", "trainer_id", "TNR-", 3)
        cur = conn.execute(
            """
            INSERT INTO trainers (
                trainer_id, full_name, phone, email, specialisation,
                experience, status, notes, is_archived, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
            """,
            (
                trainer_id,
                full_name,
                (data.get("phone") or "").strip(),
                (data.get("email") or "").strip(),
                (data.get("specialisation") or "").strip(),
                (data.get("experience") or "").strip(),
                status,
                (data.get("notes") or "").strip(),
                now,
                now,
            ),
        )
        new_id = cur.lastrowid
    return next(t for t in list_trainers(include_archived=True) if t["id"] == new_id)


def update_trainer(trainer_pk: int, data: dict[str, Any]) -> dict[str, Any]:
    with db_transaction() as conn:
        existing = conn.execute("SELECT * FROM trainers WHERE id = ?", (trainer_pk,)).fetchone()
        if not existing:
            raise NotFoundError("Trainer not found.")
        full_name = (data.get("full_name") if "full_name" in data else existing["full_name"] or "").strip()
        if not full_name:
            raise ValidationError("Trainer full name is required.")
        status = data.get("status", existing["status"])
        if status not in ("Active", "Inactive"):
            raise ValidationError("Invalid trainer status.")
        is_archived = int(bool(data.get("is_archived", existing["is_archived"])))
        now = utc_now_iso()
        conn.execute(
            """
            UPDATE trainers SET
                full_name = ?, phone = ?, email = ?, specialisation = ?,
                experience = ?, status = ?, notes = ?, is_archived = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                full_name,
                (data.get("phone", existing["phone"]) or "").strip(),
                (data.get("email", existing["email"]) or "").strip(),
                (data.get("specialisation", existing["specialisation"]) or "").strip(),
                (data.get("experience", existing["experience"]) or "").strip(),
                status,
                (data.get("notes", existing["notes"]) or "").strip(),
                is_archived,
                now,
                trainer_pk,
            ),
        )
    return next(t for t in list_trainers(include_archived=True) if t["id"] == trainer_pk)


# ---------------------------------------------------------------------------
# Batches
# ---------------------------------------------------------------------------

def list_batches() -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM batches ORDER BY created_at DESC, id DESC").fetchall()
        batches = []
        for r in rows:
            b = dict(r)
            trainers = conn.execute(
                """
                SELECT tr.id, tr.trainer_id, tr.full_name, tr.specialisation, tr.status
                FROM batch_trainers bt
                JOIN trainers tr ON tr.id = bt.trainer_pk
                WHERE bt.batch_pk = ?
                ORDER BY tr.full_name
                """,
                (r["id"],),
            ).fetchall()
            b["trainers"] = [dict(t) for t in trainers]
            b["trainer_pks"] = [t["id"] for t in trainers]

            cnts = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_trainees,
                    SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) AS active_trainees
                FROM trainees
                WHERE batch_pk = ? AND is_archived = 0
                """,
                (r["id"],),
            ).fetchone()
            b["total_trainees"] = cnts["total_trainees"] or 0
            b["active_trainees"] = cnts["active_trainees"] or 0

            att_rows = [
                dict(a)
                for a in conn.execute(
                    "SELECT status, hours_attended FROM attendance_records WHERE batch_pk = ?",
                    (r["id"],),
                ).fetchall()
            ]
            att_stats = _calc_attendance_stats(att_rows)
            b["attendance_percentage"] = att_stats["attendance_percentage"]
            b["total_training_hours"] = att_stats["total_hours"]

            comp_cnt = conn.execute(
                """
                SELECT COUNT(*) AS c FROM assessments
                WHERE batch_pk = ? AND overall_result = 'Competent'
                """,
                (r["id"],),
            ).fetchone()["c"]
            b["competent_assessments"] = comp_cnt
            batches.append(b)
        return batches
    finally:
        conn.close()


def get_batch_detail(batch_pk: int) -> dict[str, Any]:
    batches = list_batches()
    batch = next((b for b in batches if b["id"] == batch_pk), None)
    if not batch:
        raise NotFoundError("Batch not found.")

    conn = get_connection()
    try:
        trainees = [
            dict(r)
            for r in conn.execute(
                """
                SELECT t.* FROM trainees t
                WHERE t.batch_pk = ? AND t.is_archived = 0
                ORDER BY t.full_name
                """,
                (batch_pk,),
            ).fetchall()
        ]
        total_lessons = conn.execute(
            "SELECT COUNT(*) AS c FROM lessons l JOIN modules m ON m.id = l.module_pk WHERE m.is_archived = 0"
        ).fetchone()["c"]

        for tr in trainees:
            att_recs = [
                dict(a)
                for a in conn.execute(
                    "SELECT status, hours_attended FROM attendance_records WHERE trainee_pk = ?",
                    (tr["id"],),
                ).fetchall()
            ]
            tr["attendance"] = _calc_attendance_stats(att_recs)
            tr["lessons_completed"] = conn.execute(
                "SELECT COUNT(*) AS c FROM lesson_completions WHERE trainee_pk = ?", (tr["id"],)
            ).fetchone()["c"]
            tr["total_lessons"] = total_lessons
            tr["competent_tasks"] = conn.execute(
                "SELECT COUNT(DISTINCT task_pk) AS c FROM assessments WHERE trainee_pk = ? AND overall_result = 'Competent'",
                (tr["id"],),
            ).fetchone()["c"]
            tr["attempts_count"] = conn.execute(
                "SELECT COUNT(*) AS c FROM practice_attempts WHERE trainee_pk = ?", (tr["id"],)
            ).fetchone()["c"]

        batch["trainees"] = trainees

        assessments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.id, a.assessment_id, a.assessment_date, a.overall_result, a.safety_passed,
                       a.mandatory_passed, a.is_demo,
                       t.trainee_id, t.full_name AS trainee_name,
                       pt.task_id, pt.title AS task_title,
                       tnr.full_name AS trainer_name
                FROM assessments a
                JOIN trainees t ON t.id = a.trainee_pk
                JOIN practical_tasks pt ON pt.id = a.task_pk
                JOIN trainers tnr ON tnr.id = a.trainer_pk
                WHERE a.batch_pk = ?
                ORDER BY a.assessment_date DESC, a.id DESC
                """,
                (batch_pk,),
            ).fetchall()
        ]
        batch["assessments"] = assessments

        daily_attendance = [
            dict(r)
            for r in conn.execute(
                """
                SELECT attendance_date,
                       COUNT(*) AS marked_count,
                       SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_count,
                       SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) AS late_count,
                       SUM(CASE WHEN status = 'Half-day' THEN 1 ELSE 0 END) AS half_day_count,
                       SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent_count,
                       SUM(CASE WHEN status = 'Excused' THEN 1 ELSE 0 END) AS excused_count,
                       ROUND(SUM(hours_attended), 1) AS total_hours
                FROM attendance_records
                WHERE batch_pk = ?
                GROUP BY attendance_date
                ORDER BY attendance_date DESC
                LIMIT 30
                """,
                (batch_pk,),
            ).fetchall()
        ]
        batch["daily_attendance"] = daily_attendance
        return batch
    finally:
        conn.close()


def create_batch(data: dict[str, Any]) -> dict[str, Any]:
    batch_name = (data.get("batch_name") or "").strip()
    start_date = (data.get("start_date") or "").strip()
    end_date = (data.get("end_date") or "").strip()
    if not batch_name or not start_date or not end_date:
        raise ValidationError("Batch name, start date, and end date are required.")
    if end_date < start_date:
        raise ValidationError("End date cannot be earlier than start date.")
    try:
        max_capacity = int(data.get("max_capacity", 20))
    except (TypeError, ValueError):
        raise ValidationError("Maximum capacity must be a valid integer.")
    if max_capacity < 1 or max_capacity > 200:
        raise ValidationError("Maximum capacity must be between 1 and 200.")

    status = data.get("status") or "Planned"
    if status not in ("Planned", "Active", "Completed", "Archived"):
        raise ValidationError("Invalid batch status.")
    trainer_pks = [int(x) for x in (data.get("trainer_pks") or []) if str(x).isdigit()]
    now = utc_now_iso()

    with db_transaction() as conn:
        year = start_date[:4] if len(start_date) >= 4 else local_today_iso()[:4]
        batch_id = (data.get("batch_id") or "").strip() or generate_code(conn, "batches", "batch_id", f"BAT-{year}-", 2)
        cur = conn.execute(
            """
            INSERT INTO batches (
                batch_id, batch_name, start_date, end_date, max_capacity,
                status, notes, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (batch_id, batch_name, start_date, end_date, max_capacity, status, (data.get("notes") or "").strip(), now, now),
        )
        batch_pk = cur.lastrowid
        for tpk in trainer_pks:
            conn.execute(
                "INSERT OR IGNORE INTO batch_trainers (batch_pk, trainer_pk, assigned_at) VALUES (?, ?, ?)",
                (batch_pk, tpk, now),
            )
    return get_batch_detail(batch_pk)


def update_batch(batch_pk: int, data: dict[str, Any]) -> dict[str, Any]:
    with db_transaction() as conn:
        existing = conn.execute("SELECT * FROM batches WHERE id = ?", (batch_pk,)).fetchone()
        if not existing:
            raise NotFoundError("Batch not found.")

        batch_name = (data.get("batch_name", existing["batch_name"]) or "").strip()
        start_date = (data.get("start_date", existing["start_date"]) or "").strip()
        end_date = (data.get("end_date", existing["end_date"]) or "").strip()
        if not batch_name or not start_date or not end_date:
            raise ValidationError("Batch name, start date, and end date are required.")
        if end_date < start_date:
            raise ValidationError("End date cannot be earlier than start date.")

        try:
            max_capacity = int(data.get("max_capacity", existing["max_capacity"]))
        except (TypeError, ValueError):
            raise ValidationError("Maximum capacity must be a valid integer.")
        active_cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM trainees WHERE batch_pk = ? AND status = 'Active' AND is_archived = 0",
            (batch_pk,),
        ).fetchone()["c"]
        if max_capacity < active_cnt:
            raise ValidationError(
                f"Cannot set maximum capacity to {max_capacity} because {active_cnt} active trainees are currently assigned."
            )

        status = data.get("status", existing["status"])
        if status not in ("Planned", "Active", "Completed", "Archived"):
            raise ValidationError("Invalid batch status.")

        now = utc_now_iso()
        conn.execute(
            """
            UPDATE batches SET
                batch_name = ?, start_date = ?, end_date = ?, max_capacity = ?,
                status = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (batch_name, start_date, end_date, max_capacity, status, (data.get("notes", existing["notes"]) or "").strip(), now, batch_pk),
        )

        if "trainer_pks" in data:
            conn.execute("DELETE FROM batch_trainers WHERE batch_pk = ?", (batch_pk,))
            for tpk in [int(x) for x in (data.get("trainer_pks") or []) if str(x).isdigit()]:
                conn.execute(
                    "INSERT OR IGNORE INTO batch_trainers (batch_pk, trainer_pk, assigned_at) VALUES (?, ?, ?)",
                    (batch_pk, tpk, now),
                )
    return get_batch_detail(batch_pk)


def assign_trainee_to_batch(batch_pk: int, trainee_pk: int, assign: bool = True) -> dict[str, Any]:
    with db_transaction() as conn:
        trainee = conn.execute("SELECT * FROM trainees WHERE id = ? AND is_archived = 0", (trainee_pk,)).fetchone()
        if not trainee:
            raise NotFoundError("Trainee not found.")
        if assign:
            if trainee["status"] == "Active":
                _check_batch_capacity(conn, batch_pk, exclude_trainee_pk=trainee_pk)
            conn.execute(
                "UPDATE trainees SET batch_pk = ?, updated_at = ? WHERE id = ?",
                (batch_pk, utc_now_iso(), trainee_pk),
            )
        else:
            conn.execute(
                "UPDATE trainees SET batch_pk = NULL, updated_at = ? WHERE id = ? AND batch_pk = ?",
                (utc_now_iso(), trainee_pk, batch_pk),
            )
    return get_batch_detail(batch_pk)


# ---------------------------------------------------------------------------
# Trainees & Individual 4-Pillar Progress
# ---------------------------------------------------------------------------

def list_trainees(
    search: str = "",
    batch_pk: Optional[int] = None,
    status: str = "",
    include_archived: bool = False,
    sort_by: str = "created_desc",
) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = []
        params: list[Any] = []
        if not include_archived:
            clauses.append("t.is_archived = 0")
        if batch_pk:
            clauses.append("t.batch_pk = ?")
            params.append(batch_pk)
        if status:
            clauses.append("t.status = ?")
            params.append(status)
        if search:
            clauses.append("(lower(t.full_name) LIKE ? OR lower(t.trainee_id) LIKE ? OR lower(t.phone) LIKE ?)")
            q = f"%{search.lower().strip()}%"
            params.extend([q, q, q])

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        order_map = {
            "name_asc": "t.full_name ASC",
            "name_desc": "t.full_name DESC",
            "id_asc": "t.trainee_id ASC",
            "joining_desc": "t.joining_date DESC",
            "joining_asc": "t.joining_date ASC",
            "created_desc": "t.created_at DESC, t.id DESC",
        }
        order_sql = order_map.get(sort_by, "t.created_at DESC, t.id DESC")

        rows = conn.execute(
            f"""
            SELECT t.*, b.batch_id, b.batch_name
            FROM trainees t
            LEFT JOIN batches b ON b.id = t.batch_pk
            {where_sql}
            ORDER BY {order_sql}
            """,
            params,
        ).fetchall()

        total_lessons = conn.execute(
            "SELECT COUNT(*) AS c FROM lessons l JOIN modules m ON m.id = l.module_pk WHERE m.is_archived = 0"
        ).fetchone()["c"]

        result = []
        for r in rows:
            d = dict(r)
            att_recs = [
                dict(a)
                for a in conn.execute(
                    "SELECT status, hours_attended FROM attendance_records WHERE trainee_pk = ?",
                    (r["id"],),
                ).fetchall()
            ]
            d["attendance_summary"] = _calc_attendance_stats(att_recs)
            d["lessons_completed"] = conn.execute(
                "SELECT COUNT(*) AS c FROM lesson_completions WHERE trainee_pk = ?", (r["id"],)
            ).fetchone()["c"]
            d["total_lessons"] = total_lessons
            d["competent_tasks"] = conn.execute(
                "SELECT COUNT(DISTINCT task_pk) AS c FROM assessments WHERE trainee_pk = ? AND overall_result = 'Competent'",
                (r["id"],),
            ).fetchone()["c"]
            d["attempts_count"] = conn.execute(
                "SELECT COUNT(*) AS c FROM practice_attempts WHERE trainee_pk = ?", (r["id"],)
            ).fetchone()["c"]
            result.append(d)
        return result
    finally:
        conn.close()


def create_trainee(data: dict[str, Any]) -> dict[str, Any]:
    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    if not full_name:
        raise ValidationError("Trainee full name is required.")
    if not phone:
        raise ValidationError("Phone number is required.")
    try:
        age = int(data.get("age", 0))
    except (TypeError, ValueError):
        raise ValidationError("Age must be a valid number.")
    if age < 15 or age > 60:
        raise ValidationError("Age must be between 15 and 60 (target programme cohort: 18-25).")

    education = (data.get("education_qualification") or "").strip()
    institution = (data.get("institution") or "").strip()
    specialisation = (data.get("specialisation") or "").strip()
    joining_date = (data.get("joining_date") or local_today_iso()).strip()
    status = data.get("status") or "Active"
    if status not in ("Active", "Completed", "Withdrawn"):
        raise ValidationError("Invalid trainee status.")

    batch_pk_raw = data.get("batch_pk")
    batch_pk = int(batch_pk_raw) if batch_pk_raw not in (None, "", "null") else None
    now = utc_now_iso()

    with db_transaction() as conn:
        if batch_pk is not None and status == "Active":
            _check_batch_capacity(conn, batch_pk)
        year = joining_date[:4] if len(joining_date) >= 4 else local_today_iso()[:4]
        trainee_id = (data.get("trainee_id") or "").strip() or generate_code(conn, "trainees", "trainee_id", f"TRN-{year}-", 3)
        cur = conn.execute(
            """
            INSERT INTO trainees (
                trainee_id, full_name, age, gender, phone, email,
                education_qualification, institution, specialisation, address,
                joining_date, batch_pk, emergency_contact, profile_photo_path,
                status, is_archived, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
            """,
            (
                trainee_id,
                full_name,
                age,
                (data.get("gender") or "").strip(),
                phone,
                (data.get("email") or "").strip(),
                education,
                institution,
                specialisation,
                (data.get("address") or "").strip(),
                joining_date,
                batch_pk,
                (data.get("emergency_contact") or "").strip(),
                (data.get("profile_photo_path") or "").strip(),
                status,
                now,
                now,
            ),
        )
        new_id = cur.lastrowid
    return get_trainee_profile(new_id)


def update_trainee(trainee_pk: int, data: dict[str, Any]) -> dict[str, Any]:
    with db_transaction() as conn:
        existing = conn.execute("SELECT * FROM trainees WHERE id = ?", (trainee_pk,)).fetchone()
        if not existing:
            raise NotFoundError("Trainee not found.")

        full_name = (data.get("full_name", existing["full_name"]) or "").strip()
        phone = (data.get("phone", existing["phone"]) or "").strip()
        if not full_name or not phone:
            raise ValidationError("Full name and phone number are required.")

        age = int(data.get("age", existing["age"]))
        if age < 15 or age > 60:
            raise ValidationError("Age must be between 15 and 60.")

        status = data.get("status", existing["status"])
        if status not in ("Active", "Completed", "Withdrawn"):
            raise ValidationError("Invalid trainee status.")

        if "batch_pk" in data:
            raw_b = data.get("batch_pk")
            batch_pk = int(raw_b) if raw_b not in (None, "", "null") else None
        else:
            batch_pk = existing["batch_pk"]

        is_archived = int(bool(data.get("is_archived", existing["is_archived"])))
        if batch_pk is not None and status == "Active" and is_archived == 0:
            if batch_pk != existing["batch_pk"] or existing["status"] != "Active" or existing["is_archived"] == 1:
                _check_batch_capacity(conn, batch_pk, exclude_trainee_pk=trainee_pk)

        now = utc_now_iso()
        conn.execute(
            """
            UPDATE trainees SET
                full_name = ?, age = ?, gender = ?, phone = ?, email = ?,
                education_qualification = ?, institution = ?, specialisation = ?, address = ?,
                joining_date = ?, batch_pk = ?, emergency_contact = ?,
                profile_photo_path = ?, status = ?, is_archived = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                full_name,
                age,
                (data.get("gender", existing["gender"]) or "").strip(),
                phone,
                (data.get("email", existing["email"]) or "").strip(),
                (data.get("education_qualification", existing["education_qualification"]) or "").strip(),
                (data.get("institution", existing["institution"]) or "").strip(),
                (data.get("specialisation", existing["specialisation"]) or "").strip(),
                (data.get("address", existing["address"]) or "").strip(),
                (data.get("joining_date", existing["joining_date"]) or "").strip(),
                batch_pk,
                (data.get("emergency_contact", existing["emergency_contact"]) or "").strip(),
                (data.get("profile_photo_path", existing["profile_photo_path"]) or "").strip(),
                status,
                is_archived,
                now,
                trainee_pk,
            ),
        )
    return get_trainee_profile(trainee_pk)


def get_trainee_profile(trainee_pk: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT t.*, b.batch_id, b.batch_name, b.start_date AS batch_start, b.end_date AS batch_end
            FROM trainees t
            LEFT JOIN batches b ON b.id = t.batch_pk
            WHERE t.id = ?
            """,
            (trainee_pk,),
        ).fetchone()
        if not row:
            raise NotFoundError("Trainee not found.")
        trainee = dict(row)

        # 1. Attendance pillar
        attendance_records = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.*, b.batch_name
                FROM attendance_records a
                LEFT JOIN batches b ON b.id = a.batch_pk
                WHERE a.trainee_pk = ?
                ORDER BY a.attendance_date DESC
                """,
                (trainee_pk,),
            ).fetchall()
        ]
        att_stats = _calc_attendance_stats(attendance_records)

        # 2. Learning pillar
        modules = [
            dict(m)
            for m in conn.execute(
                "SELECT id, module_code, title, planned_hours, is_demo FROM modules WHERE is_archived = 0 ORDER BY sort_order, id"
            ).fetchall()
        ]
        completed_lesson_ids = {
            r["lesson_pk"]: r["completed_at"]
            for r in conn.execute(
                "SELECT lesson_pk, completed_at FROM lesson_completions WHERE trainee_pk = ?",
                (trainee_pk,),
            ).fetchall()
        }
        total_lessons = 0
        completed_lessons = 0
        for m in modules:
            lessons = [
                dict(l)
                for l in conn.execute(
                    "SELECT id, title, duration_minutes, sort_order FROM lessons WHERE module_pk = ? ORDER BY sort_order, id",
                    (m["id"],),
                ).fetchall()
            ]
            for l in lessons:
                total_lessons += 1
                l["completed"] = l["id"] in completed_lesson_ids
                l["completed_at"] = completed_lesson_ids.get(l["id"], "")
                if l["completed"]:
                    completed_lessons += 1
            m["lessons"] = lessons
            m["completed_count"] = sum(1 for l in lessons if l["completed"])

        quiz_attempts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT qa.*, q.title AS quiz_title, q.passing_score, m.module_code, m.title AS module_title
                FROM quiz_attempts qa
                JOIN quizzes q ON q.id = qa.quiz_pk
                JOIN modules m ON m.id = qa.module_pk
                WHERE qa.trainee_pk = ?
                ORDER BY qa.attempt_date DESC, qa.id DESC
                """,
                (trainee_pk,),
            ).fetchall()
        ]
        for qa in quiz_attempts:
            qa["answers"] = json.loads(qa.get("answers_json") or "{}")
            q_rows = conn.execute(
                "SELECT id, question_text, correct_answer, explanation FROM quiz_questions WHERE quiz_pk = ? ORDER BY sort_order, id",
                (qa["quiz_pk"],),
            ).fetchall()
            qa["question_breakdown"] = [
                {
                    "question_text": qr["question_text"],
                    "given_answer": qa["answers"].get(str(qr["id"]), ""),
                    "correct_answer": qr["correct_answer"],
                    "is_correct": qa["answers"].get(str(qr["id"]), "") == qr["correct_answer"],
                    "explanation": qr["explanation"],
                }
                for qr in q_rows
            ]

        avg_quiz_score = (
            round(sum(float(q["score"]) for q in quiz_attempts) / len(quiz_attempts), 1)
            if quiz_attempts
            else 0.0
        )

        # 3. Practical exposure & 4. Competency pillars
        practice_attempts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT pa.*, pt.task_id, pt.title AS task_title, pt.vehicle_type, pt.category,
                       tnr.full_name AS trainer_name, b.batch_name
                FROM practice_attempts pa
                JOIN practical_tasks pt ON pt.id = pa.task_pk
                LEFT JOIN trainers tnr ON tnr.id = pa.trainer_pk
                LEFT JOIN batches b ON b.id = pa.batch_pk
                WHERE pa.trainee_pk = ?
                ORDER BY pa.attempt_date DESC, pa.id DESC
                """,
                (trainee_pk,),
            ).fetchall()
        ]
        for pa in practice_attempts:
            pa["photo_count"] = conn.execute(
                "SELECT COUNT(*) AS c FROM evidence_photos WHERE attempt_pk = ?", (pa["id"],)
            ).fetchone()["c"]

        assessments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.*, pt.task_id, pt.title AS task_title, pt.vehicle_type,
                       pa.attempt_id, pa.attempt_number,
                       tnr.full_name AS trainer_name
                FROM assessments a
                JOIN practical_tasks pt ON pt.id = a.task_pk
                JOIN practice_attempts pa ON pa.id = a.attempt_pk
                JOIN trainers tnr ON tnr.id = a.trainer_pk
                WHERE a.trainee_pk = ?
                ORDER BY a.assessment_date DESC, a.id DESC
                """,
                (trainee_pk,),
            ).fetchall()
        ]
        for a in assessments:
            a["criteria_results"] = [
                dict(c)
                for c in conn.execute(
                    "SELECT * FROM assessment_criterion_results WHERE assessment_pk = ? ORDER BY id",
                    (a["id"],),
                ).fetchall()
            ]
            fb = conn.execute(
                "SELECT * FROM trainer_feedback WHERE assessment_pk = ?", (a["id"],)
            ).fetchone()
            a["feedback"] = dict(fb) if fb else None
            a["audit_log"] = [
                dict(al)
                for al in conn.execute(
                    "SELECT * FROM assessment_audit_log WHERE assessment_pk = ? ORDER BY changed_at DESC",
                    (a["id"],),
                ).fetchall()
            ]

        feedback_history = [
            dict(r)
            for r in conn.execute(
                """
                SELECT tf.*, a.assessment_id, a.assessment_date, a.overall_result,
                       pt.task_id, pt.title AS task_title, tnr.full_name AS trainer_name
                FROM trainer_feedback tf
                JOIN assessments a ON a.id = tf.assessment_pk
                JOIN practical_tasks pt ON pt.id = a.task_pk
                JOIN trainers tnr ON tnr.id = tf.trainer_pk
                WHERE tf.trainee_pk = ?
                ORDER BY a.assessment_date DESC, tf.id DESC
                """,
                (trainee_pk,),
            ).fetchall()
        ]

        evidence_photos = [
            dict(r)
            for r in conn.execute(
                """
                SELECT ep.*, pt.task_id, pt.title AS task_title,
                       pa.attempt_id, pa.attempt_number, pa.assessment_status,
                       b.batch_name
                FROM evidence_photos ep
                LEFT JOIN practical_tasks pt ON pt.id = ep.task_pk
                LEFT JOIN practice_attempts pa ON pa.id = ep.attempt_pk
                LEFT JOIN batches b ON b.id = ep.batch_pk
                WHERE ep.trainee_pk = ?
                ORDER BY ep.upload_date DESC, ep.id DESC
                """,
                (trainee_pk,),
            ).fetchall()
        ]

        # Competency status per active practical task (using latest assessment/attempt)
        active_tasks = conn.execute(
            "SELECT id, task_id, title FROM practical_tasks WHERE status = 'Active'"
        ).fetchall()
        latest_status_by_task: dict[int, str] = {}
        for pa in practice_attempts:
            if pa["task_pk"] not in latest_status_by_task:
                latest_status_by_task[pa["task_pk"]] = pa["assessment_status"]

        competent_cnt = 0
        needs_practice_cnt = 0
        reassess_cnt = 0
        not_assessed_cnt = 0
        for tk in active_tasks:
            st = latest_status_by_task.get(tk["id"], "Not assessed")
            if st == "Competent":
                competent_cnt += 1
            elif st == "Needs practice":
                needs_practice_cnt += 1
            elif st == "Reassessment required":
                reassess_cnt += 1
            else:
                not_assessed_cnt += 1

        distinct_tasks_attempted = len({pa["task_pk"] for pa in practice_attempts})
        practice_hours = round(sum(float(pa["duration_minutes"] or 0) for pa in practice_attempts) / 60.0, 2)

        # Chronological activity timeline
        timeline: list[dict[str, Any]] = []
        for ar in attendance_records[:10]:
            timeline.append({
                "date": ar["attendance_date"],
                "type": "Attendance",
                "summary": f"{ar['status']} ({ar['hours_attended']}h)",
                "detail": ar["remarks"] or "",
            })
        for qa in quiz_attempts[:10]:
            timeline.append({
                "date": qa["attempt_date"],
                "type": "Quiz",
                "summary": f"{qa['quiz_title']} — {qa['score']}% ({'Passed' if qa['passed'] else 'Not Passed'})",
                "detail": f"Attempt #{qa['attempt_number']} · {qa['module_title']}",
            })
        for pa in practice_attempts[:10]:
            timeline.append({
                "date": pa["attempt_date"],
                "type": "Practical Attempt",
                "summary": f"{pa['task_title']} (Attempt #{pa['attempt_number']})",
                "detail": f"Status: {pa['assessment_status']} · {pa['duration_minutes']} min",
            })
        for asm in assessments[:10]:
            timeline.append({
                "date": asm["assessment_date"],
                "type": "Assessment",
                "summary": f"{asm['task_title']} — {asm['overall_result']}",
                "detail": f"Evaluated by {asm['trainer_name']}",
            })
        timeline.sort(key=lambda x: x["date"], reverse=True)

        trainee_alerts: list[str] = []
        if trainee["status"] == "Active" and not trainee["batch_pk"]:
            trainee_alerts.append("Trainee is Active but not assigned to any batch.")
        if att_stats["total_days"] > 0 and att_stats["attendance_percentage"] < 75.0:
            trainee_alerts.append(f"Attendance is {att_stats['attendance_percentage']}% (below 75%).")
        if reassess_cnt > 0:
            trainee_alerts.append(f"{reassess_cnt} practical task(s) require reassessment.")
        if any(pa["photo_count"] == 0 for pa in practice_attempts):
            trainee_alerts.append("One or more practical attempts do not yet have photo evidence attached.")

        return {
            "trainee": trainee,
            "alerts": trainee_alerts,
            "pillars": {
                "attendance": att_stats,
                "learning": {
                    "lessons_completed": completed_lessons,
                    "total_lessons": total_lessons,
                    "lesson_completion_pct": round((completed_lessons / total_lessons) * 100.0, 1) if total_lessons else 0.0,
                    "quizzes_attempted": len(quiz_attempts),
                    "quizzes_passed": sum(1 for q in quiz_attempts if q["passed"]),
                    "average_quiz_score": avg_quiz_score,
                },
                "practical_exposure": {
                    "tasks_attempted": distinct_tasks_attempted,
                    "total_attempts": len(practice_attempts),
                    "practice_hours": practice_hours,
                },
                "competency": {
                    "competent_tasks": competent_cnt,
                    "needs_practice_tasks": needs_practice_cnt,
                    "reassessment_required_tasks": reassess_cnt,
                    "not_assessed_tasks": not_assessed_cnt,
                    "total_active_tasks": len(active_tasks),
                },
            },
            "attendance_records": attendance_records,
            "modules_learning": modules,
            "quiz_attempts": quiz_attempts,
            "practice_attempts": practice_attempts,
            "assessments": assessments,
            "feedback_history": feedback_history,
            "evidence_photos": evidence_photos,
            "timeline": timeline[:25],
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Attendance
# ---------------------------------------------------------------------------

def get_batch_attendance_sheet(batch_pk: int, attendance_date: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        batch = conn.execute("SELECT * FROM batches WHERE id = ?", (batch_pk,)).fetchone()
        if not batch:
            raise NotFoundError("Batch not found.")

        trainees = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, trainee_id, full_name, status, is_demo
                FROM trainees
                WHERE batch_pk = ? AND is_archived = 0
                ORDER BY full_name ASC
                """,
                (batch_pk,),
            ).fetchall()
        ]
        existing_map = {
            r["trainee_pk"]: dict(r)
            for r in conn.execute(
                """
                SELECT * FROM attendance_records
                WHERE batch_pk = ? AND attendance_date = ?
                """,
                (batch_pk, attendance_date),
            ).fetchall()
        }
        rows = []
        for tr in trainees:
            rec = existing_map.get(tr["id"])
            rows.append({
                "trainee_pk": tr["id"],
                "trainee_id": tr["trainee_id"],
                "full_name": tr["full_name"],
                "trainee_status": tr["status"],
                "is_demo": tr["is_demo"],
                "record_id": rec["id"] if rec else None,
                "status": rec["status"] if rec else "Present",
                "hours_attended": rec["hours_attended"] if rec else 6.0,
                "remarks": rec["remarks"] if rec else "",
                "updated_at": rec["updated_at"] if rec else "",
                "already_recorded": rec is not None,
            })

        audit_logs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT l.*, t.trainee_id, t.full_name AS trainee_name
                FROM attendance_audit_log l
                JOIN trainees t ON t.id = l.trainee_pk
                WHERE l.batch_pk = ? AND l.attendance_date = ?
                ORDER BY l.changed_at DESC, l.id DESC
                """,
                (batch_pk, attendance_date),
            ).fetchall()
        ]

        # Batch overall summary
        all_att = [
            dict(r)
            for r in conn.execute(
                "SELECT status, hours_attended FROM attendance_records WHERE batch_pk = ?",
                (batch_pk,),
            ).fetchall()
        ]

        return {
            "batch": dict(batch),
            "attendance_date": attendance_date,
            "rows": rows,
            "audit_logs": audit_logs,
            "batch_summary": _calc_attendance_stats(all_att),
        }
    finally:
        conn.close()


def save_batch_attendance(batch_pk: int, attendance_date: str, entries: list[dict[str, Any]], changed_by: str) -> dict[str, Any]:
    if not attendance_date:
        raise ValidationError("Attendance date is required.")
    valid_statuses = {"Present", "Absent", "Late", "Half-day", "Excused"}
    now = utc_now_iso()

    with db_transaction() as conn:
        batch = conn.execute("SELECT id FROM batches WHERE id = ?", (batch_pk,)).fetchone()
        if not batch:
            raise NotFoundError("Batch not found.")

        for entry in entries:
            trainee_pk = int(entry["trainee_pk"])
            status = entry.get("status") or "Present"
            if status not in valid_statuses:
                raise ValidationError(f"Invalid attendance status: {status}")
            try:
                hours = float(entry.get("hours_attended", 0))
            except (TypeError, ValueError):
                raise ValidationError("Hours attended must be numeric.")
            if hours < 0 or hours > 24:
                raise ValidationError("Hours attended must be between 0 and 24.")
            remarks = (entry.get("remarks") or "").strip()

            existing = conn.execute(
                "SELECT * FROM attendance_records WHERE trainee_pk = ? AND attendance_date = ?",
                (trainee_pk, attendance_date),
            ).fetchone()

            if existing:
                changed = (
                    existing["status"] != status
                    or float(existing["hours_attended"]) != hours
                    or (existing["remarks"] or "") != remarks
                    or existing["batch_pk"] != batch_pk
                )
                if changed:
                    conn.execute(
                        """
                        UPDATE attendance_records SET
                            batch_pk = ?, status = ?, hours_attended = ?, remarks = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (batch_pk, status, hours, remarks, now, existing["id"]),
                    )
                    conn.execute(
                        """
                        INSERT INTO attendance_audit_log (
                            attendance_pk, trainee_pk, batch_pk, attendance_date, action,
                            previous_status, new_status, previous_hours, new_hours,
                            previous_remarks, new_remarks, changed_by, changed_at
                        ) VALUES (?, ?, ?, ?, 'UPDATE', ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            existing["id"], trainee_pk, batch_pk, attendance_date,
                            existing["status"], status, existing["hours_attended"], hours,
                            existing["remarks"] or "", remarks, changed_by, now,
                        ),
                    )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO attendance_records (
                        trainee_pk, batch_pk, attendance_date, status, hours_attended,
                        remarks, is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (trainee_pk, batch_pk, attendance_date, status, hours, remarks, now, now),
                )
                conn.execute(
                    """
                    INSERT INTO attendance_audit_log (
                        attendance_pk, trainee_pk, batch_pk, attendance_date, action,
                        previous_status, new_status, previous_hours, new_hours,
                        previous_remarks, new_remarks, changed_by, changed_at
                    ) VALUES (?, ?, ?, ?, 'CREATE', '', ?, 0, ?, '', ?, ?, ?)
                    """,
                    (cur.lastrowid, trainee_pk, batch_pk, attendance_date, status, hours, remarks, changed_by, now),
                )
    return get_batch_attendance_sheet(batch_pk, attendance_date)


# ---------------------------------------------------------------------------
# Learning Modules, Lessons & Quizzes
# ---------------------------------------------------------------------------

def list_modules(include_archived: bool = False) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        where = "" if include_archived else "WHERE is_archived = 0"
        rows = conn.execute(f"SELECT * FROM modules {where} ORDER BY sort_order ASC, id ASC").fetchall()
        modules = []
        for r in rows:
            m = dict(r)
            m["topics"] = json.loads(m.get("topics_json") or "[]")
            m["practical_activities"] = json.loads(m.get("practical_activities_json") or "[]")
            m["assessment_evidence"] = json.loads(m.get("assessment_evidence_json") or "[]")
            lessons = [
                dict(l)
                for l in conn.execute(
                    "SELECT * FROM lessons WHERE module_pk = ? ORDER BY sort_order ASC, id ASC",
                    (r["id"],),
                ).fetchall()
            ]
            for l in lessons:
                l["procedures"] = json.loads(l.get("procedures_json") or "[]")
                l["knowledge_checks"] = json.loads(l.get("knowledge_checks_json") or "[]")
                l["completions"] = [
                    dict(c)
                    for c in conn.execute(
                        """
                        SELECT lc.trainee_pk, lc.completed_at, t.trainee_id, t.full_name
                        FROM lesson_completions lc
                        JOIN trainees t ON t.id = lc.trainee_pk
                        WHERE lc.lesson_pk = ? AND t.is_archived = 0
                        """,
                        (l["id"],),
                    ).fetchall()
                ]
            m["lessons"] = lessons
            quizzes = [
                dict(q)
                for q in conn.execute(
                    "SELECT * FROM quizzes WHERE module_pk = ? ORDER BY id ASC", (r["id"],)
                ).fetchall()
            ]
            for q in quizzes:
                qs = [
                    dict(qq)
                    for qq in conn.execute(
                        "SELECT * FROM quiz_questions WHERE quiz_pk = ? ORDER BY sort_order ASC, id ASC",
                        (q["id"],),
                    ).fetchall()
                ]
                for qq in qs:
                    qq["options"] = json.loads(qq.get("options_json") or "[]")
                q["questions"] = qs
                q["attempts_count"] = conn.execute(
                    "SELECT COUNT(*) AS c FROM quiz_attempts WHERE quiz_pk = ?", (q["id"],)
                ).fetchone()["c"]
            m["quizzes"] = quizzes
            modules.append(m)
        return modules
    finally:
        conn.close()


def create_or_update_module(data: dict[str, Any], module_pk: Optional[int] = None) -> dict[str, Any]:
    title = (data.get("title") or "").strip()
    if not title:
        raise ValidationError("Module title is required.")
    try:
        planned_hours = float(data.get("planned_hours", 0))
    except (TypeError, ValueError):
        raise ValidationError("Planned hours must be a number.")
    if planned_hours < 0 or planned_hours > 500:
        raise ValidationError("Planned hours must be between 0 and 500.")

    topics = data.get("topics")
    if isinstance(topics, str):
        topics = [t.strip() for t in topics.split(",") if t.strip()]
    elif not isinstance(topics, list):
        topics = []

    learn_hours = float(data.get("learn_hours", 0) or 0)
    practise_hours = float(data.get("practise_hours", 0) or 0)
    prove_hours = float(data.get("prove_hours", 0) or 0)

    now = utc_now_iso()
    with db_transaction() as conn:
        if module_pk is None:
            code = (data.get("module_code") or "").strip() or generate_code(conn, "modules", "module_code", "MOD-", 2)
            sort_order = int(data.get("sort_order") or (conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM modules").fetchone()[0]))
            cur = conn.execute(
                """
                INSERT INTO modules (
                    module_code, title, description, learning_objectives, planned_hours,
                    learn_hours, practise_hours, prove_hours,
                    topics_json, safety_notes, safety_restrictions, sort_order, is_proposed_curriculum,
                    is_archived, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 0, ?, ?)
                """,
                (
                    code, title, (data.get("description") or "").strip(),
                    (data.get("learning_objectives") or "").strip(), planned_hours,
                    learn_hours, practise_hours, prove_hours,
                    json.dumps(topics), (data.get("safety_notes") or "").strip(),
                    (data.get("safety_restrictions") or "").strip(),
                    sort_order, now, now,
                ),
            )
            module_pk = cur.lastrowid
        else:
            existing = conn.execute("SELECT * FROM modules WHERE id = ?", (module_pk,)).fetchone()
            if not existing:
                raise NotFoundError("Module not found.")
            conn.execute(
                """
                UPDATE modules SET
                    title = ?, description = ?, learning_objectives = ?, planned_hours = ?,
                    learn_hours = ?, practise_hours = ?, prove_hours = ?,
                    topics_json = ?, safety_notes = ?, safety_restrictions = ?,
                    sort_order = ?, is_archived = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    title,
                    (data.get("description", existing["description"]) or "").strip(),
                    (data.get("learning_objectives", existing["learning_objectives"]) or "").strip(),
                    planned_hours,
                    float(data.get("learn_hours", existing["learn_hours"]) or 0),
                    float(data.get("practise_hours", existing["practise_hours"]) or 0),
                    float(data.get("prove_hours", existing["prove_hours"]) or 0),
                    json.dumps(topics) if "topics" in data else existing["topics_json"],
                    (data.get("safety_notes", existing["safety_notes"]) or "").strip(),
                    (data.get("safety_restrictions", existing["safety_restrictions"]) or "").strip(),
                    int(data.get("sort_order", existing["sort_order"])),
                    int(bool(data.get("is_archived", existing["is_archived"]))),
                    now,
                    module_pk,
                ),
            )
    return next(m for m in list_modules(include_archived=True) if m["id"] == module_pk)


def save_lesson(module_pk: int, data: dict[str, Any], lesson_pk: Optional[int] = None) -> dict[str, Any]:
    title = (data.get("title") or "").strip()
    if not title:
        raise ValidationError("Lesson title is required.")
    duration_minutes = max(5, int(data.get("duration_minutes", 30)))

    procedures = data.get("procedures")
    if isinstance(procedures, str):
        procedures = [s.strip() for s in procedures.splitlines() if s.strip()]
    elif not isinstance(procedures, list):
        procedures = None

    kchecks = data.get("knowledge_checks")
    if not isinstance(kchecks, list):
        kchecks = None

    now = utc_now_iso()
    with db_transaction() as conn:
        if not conn.execute("SELECT id FROM modules WHERE id = ?", (module_pk,)).fetchone():
            raise NotFoundError("Module not found.")
        if lesson_pk is None:
            sort_order = int(data.get("sort_order") or conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM lessons WHERE module_pk = ?", (module_pk,)).fetchone()[0])
            cur = conn.execute(
                """
                INSERT INTO lessons (
                    module_pk, title, learning_outcomes, content, procedures_json,
                    examples, common_mistakes, summary, knowledge_checks_json,
                    duration_minutes, diagram_url, video_url, safety_notes,
                    sort_order, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    module_pk, title,
                    (data.get("learning_outcomes") or "").strip(),
                    (data.get("content") or "").strip(),
                    json.dumps(procedures or []),
                    (data.get("examples") or "").strip(),
                    (data.get("common_mistakes") or "").strip(),
                    (data.get("summary") or "").strip(),
                    json.dumps(kchecks or []),
                    duration_minutes,
                    (data.get("diagram_url") or "").strip(), (data.get("video_url") or "").strip(),
                    (data.get("safety_notes") or "").strip(), sort_order, now, now,
                ),
            )
            lesson_pk = cur.lastrowid
        else:
            existing = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_pk,)).fetchone()
            if not existing:
                raise NotFoundError("Lesson not found.")
            conn.execute(
                """
                UPDATE lessons SET
                    title = ?, learning_outcomes = ?, content = ?, procedures_json = ?,
                    examples = ?, common_mistakes = ?, summary = ?, knowledge_checks_json = ?,
                    duration_minutes = ?, diagram_url = ?, video_url = ?,
                    safety_notes = ?, sort_order = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    title,
                    (data.get("learning_outcomes", existing["learning_outcomes"]) or "").strip(),
                    (data.get("content", existing["content"]) or "").strip(),
                    json.dumps(procedures) if procedures is not None else existing["procedures_json"],
                    (data.get("examples", existing["examples"]) or "").strip(),
                    (data.get("common_mistakes", existing["common_mistakes"]) or "").strip(),
                    (data.get("summary", existing["summary"]) or "").strip(),
                    json.dumps(kchecks) if kchecks is not None else existing["knowledge_checks_json"],
                    duration_minutes,
                    (data.get("diagram_url", existing["diagram_url"]) or "").strip(),
                    (data.get("video_url", existing["video_url"]) or "").strip(),
                    (data.get("safety_notes", existing["safety_notes"]) or "").strip(),
                    int(data.get("sort_order", existing["sort_order"])),
                    now,
                    lesson_pk,
                ),
            )
    return next(m for m in list_modules(include_archived=True) if m["id"] == module_pk)


def toggle_lesson_completion(trainee_pk: int, lesson_pk: int, completed: bool, recorded_by: str) -> dict[str, Any]:
    now = utc_now_iso()
    with db_transaction() as conn:
        if not conn.execute("SELECT id FROM trainees WHERE id = ?", (trainee_pk,)).fetchone():
            raise NotFoundError("Trainee not found.")
        if not conn.execute("SELECT id FROM lessons WHERE id = ?", (lesson_pk,)).fetchone():
            raise NotFoundError("Lesson not found.")
        if completed:
            conn.execute(
                """
                INSERT OR REPLACE INTO lesson_completions (
                    trainee_pk, lesson_pk, completed_at, recorded_by, notes, is_demo
                ) VALUES (?, ?, ?, ?, '', 0)
                """,
                (trainee_pk, lesson_pk, now, recorded_by),
            )
        else:
            conn.execute(
                "DELETE FROM lesson_completions WHERE trainee_pk = ? AND lesson_pk = ?",
                (trainee_pk, lesson_pk),
            )
    return {"trainee_pk": trainee_pk, "lesson_pk": lesson_pk, "completed": completed}


def save_quiz(module_pk: int, data: dict[str, Any], quiz_pk: Optional[int] = None) -> dict[str, Any]:
    title = (data.get("title") or "").strip()
    if not title:
        raise ValidationError("Quiz title is required.")
    passing_score = int(data.get("passing_score", 70))
    if passing_score < 1 or passing_score > 100:
        raise ValidationError("Passing score must be between 1 and 100.")
    now = utc_now_iso()
    with db_transaction() as conn:
        if quiz_pk is None:
            cur = conn.execute(
                """
                INSERT INTO quizzes (module_pk, title, description, passing_score, is_active, is_demo, created_at, updated_at)
                VALUES (?, ?, ?, ?, 1, 0, ?, ?)
                """,
                (module_pk, title, (data.get("description") or "").strip(), passing_score, now, now),
            )
            quiz_pk = cur.lastrowid
        else:
            conn.execute(
                """
                UPDATE quizzes SET title = ?, description = ?, passing_score = ?, is_active = ?, updated_at = ?
                WHERE id = ?
                """,
                (title, (data.get("description") or "").strip(), passing_score, int(bool(data.get("is_active", 1))), now, quiz_pk),
            )
    return next(m for m in list_modules(include_archived=True) if m["id"] == module_pk)


def add_quiz_question(quiz_pk: int, data: dict[str, Any]) -> dict[str, Any]:
    qtype = data.get("question_type") or "mcq"
    if qtype not in ("mcq", "tf"):
        raise ValidationError("Question type must be mcq or tf.")
    qtext = (data.get("question_text") or "").strip()
    correct_answer = (data.get("correct_answer") or "").strip()
    if not qtext or not correct_answer:
        raise ValidationError("Question text and correct answer are required.")
    options = data.get("options") or (["True", "False"] if qtype == "tf" else [])
    if qtype == "tf":
        options = ["True", "False"]
    elif len(options) < 2:
        raise ValidationError("MCQ questions require at least 2 options.")
    if correct_answer not in options:
        raise ValidationError("Correct answer must match one of the options.")

    with db_transaction() as conn:
        quiz = conn.execute("SELECT module_pk FROM quizzes WHERE id = ?", (quiz_pk,)).fetchone()
        if not quiz:
            raise NotFoundError("Quiz not found.")
        sort_order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM quiz_questions WHERE quiz_pk = ?", (quiz_pk,)).fetchone()[0]
        conn.execute(
            """
            INSERT INTO quiz_questions (
                quiz_pk, question_type, question_text, options_json,
                correct_answer, explanation, sort_order, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (quiz_pk, qtype, qtext, json.dumps(options), correct_answer, (data.get("explanation") or "").strip(), sort_order),
        )
        mpk = quiz["module_pk"]
    return next(m for m in list_modules(include_archived=True) if m["id"] == mpk)


def update_quiz_question(question_pk: int, data: dict[str, Any]) -> dict[str, Any]:
    with db_transaction() as conn:
        existing = conn.execute(
            """
            SELECT qq.*, q.module_pk FROM quiz_questions qq
            JOIN quizzes q ON q.id = qq.quiz_pk
            WHERE qq.id = ?
            """,
            (question_pk,),
        ).fetchone()
        if not existing:
            raise NotFoundError("Quiz question not found.")
        qtype = data.get("question_type", existing["question_type"])
        if qtype not in ("mcq", "tf"):
            raise ValidationError("Question type must be mcq or tf.")
        qtext = (data.get("question_text", existing["question_text"]) or "").strip()
        correct_answer = (data.get("correct_answer", existing["correct_answer"]) or "").strip()
        options = data.get("options") if "options" in data else json.loads(existing["options_json"] or "[]")
        if qtype == "tf":
            options = ["True", "False"]
        elif len(options) < 2:
            raise ValidationError("MCQ questions require at least 2 options.")
        if not qtext or correct_answer not in options:
            raise ValidationError("Question text is required and correct answer must match an option.")
        conn.execute(
            """
            UPDATE quiz_questions SET
                question_type = ?, question_text = ?, options_json = ?,
                correct_answer = ?, explanation = ?
            WHERE id = ?
            """,
            (qtype, qtext, json.dumps(options), correct_answer, (data.get("explanation", existing["explanation"]) or "").strip(), question_pk),
        )
        mpk = existing["module_pk"]
    return next(m for m in list_modules(include_archived=True) if m["id"] == mpk)


def delete_quiz_question(question_pk: int) -> dict[str, Any]:
    with db_transaction() as conn:
        row = conn.execute(
            """
            SELECT q.module_pk FROM quiz_questions qq
            JOIN quizzes q ON q.id = qq.quiz_pk
            WHERE qq.id = ?
            """,
            (question_pk,),
        ).fetchone()
        if not row:
            raise NotFoundError("Quiz question not found.")
        mpk = row["module_pk"]
        conn.execute("DELETE FROM quiz_questions WHERE id = ?", (question_pk,))
    return next(m for m in list_modules(include_archived=True) if m["id"] == mpk)


def record_quiz_attempt(quiz_pk: int, trainee_pk: int, answers: dict[str, str], attempt_date: str, recorded_by: str) -> dict[str, Any]:
    now = utc_now_iso()
    att_date = (attempt_date or local_today_iso()).strip()
    with db_transaction() as conn:
        quiz = conn.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_pk,)).fetchone()
        if not quiz:
            raise NotFoundError("Quiz not found.")
        if not conn.execute("SELECT id FROM trainees WHERE id = ?", (trainee_pk,)).fetchone():
            raise NotFoundError("Trainee not found.")
        questions = conn.execute(
            "SELECT * FROM quiz_questions WHERE quiz_pk = ? ORDER BY sort_order, id", (quiz_pk,)
        ).fetchall()
        if not questions:
            raise ValidationError("This quiz has no questions yet.")

        correct_count = 0
        breakdown = []
        for q in questions:
            qid_str = str(q["id"])
            given = (answers.get(qid_str) or "").strip()
            is_correct = given == q["correct_answer"]
            if is_correct:
                correct_count += 1
            breakdown.append({
                "question_id": q["id"],
                "question_text": q["question_text"],
                "given_answer": given,
                "correct_answer": q["correct_answer"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            })

        total_q = len(questions)
        score = round((correct_count / total_q) * 100.0, 1)
        passed = 1 if score >= quiz["passing_score"] else 0
        prev_cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM quiz_attempts WHERE quiz_pk = ? AND trainee_pk = ?",
            (quiz_pk, trainee_pk),
        ).fetchone()["c"]
        attempt_number = prev_cnt + 1
        year = att_date[:4] if len(att_date) >= 4 else local_today_iso()[:4]
        attempt_code = generate_code(conn, "quiz_attempts", "attempt_code", f"QZ-{year}-", 4)

        cur = conn.execute(
            """
            INSERT INTO quiz_attempts (
                attempt_code, trainee_pk, quiz_pk, module_pk, attempt_date,
                answers_json, score, correct_count, total_questions, passed,
                attempt_number, recorded_by, is_demo, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                attempt_code, trainee_pk, quiz_pk, quiz["module_pk"], att_date,
                json.dumps(answers), score, correct_count, total_q, passed,
                attempt_number, recorded_by, now,
            ),
        )
        attempt_pk = cur.lastrowid

    return {
        "id": attempt_pk,
        "attempt_code": attempt_code,
        "quiz_title": quiz["title"],
        "passing_score": quiz["passing_score"],
        "score": score,
        "correct_count": correct_count,
        "total_questions": total_q,
        "passed": bool(passed),
        "attempt_number": attempt_number,
        "breakdown": breakdown,
        "notice": "Knowledge quiz score recorded. Passing a quiz does NOT grant practical workshop competency.",
    }


def list_quiz_attempts(trainee_pk: Optional[int] = None, module_pk: Optional[int] = None) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = []
        params: list[Any] = []
        if trainee_pk:
            clauses.append("qa.trainee_pk = ?")
            params.append(trainee_pk)
        if module_pk:
            clauses.append("qa.module_pk = ?")
            params.append(module_pk)
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT qa.*, t.trainee_id, t.full_name AS trainee_name,
                   q.title AS quiz_title, q.passing_score,
                   m.module_code, m.title AS module_title
            FROM quiz_attempts qa
            JOIN trainees t ON t.id = qa.trainee_pk
            JOIN quizzes q ON q.id = qa.quiz_pk
            JOIN modules m ON m.id = qa.module_pk
            {where_sql}
            ORDER BY qa.attempt_date DESC, qa.id DESC
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Practical Tasks & Practice Attempts
# ---------------------------------------------------------------------------

def list_practical_tasks(vehicle_type: str = "", status: str = "", module_pk: Optional[int] = None) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = []
        params: list[Any] = []
        if vehicle_type:
            clauses.append("pt.vehicle_type = ?")
            params.append(vehicle_type)
        if status:
            clauses.append("pt.status = ?")
            params.append(status)
        if module_pk:
            clauses.append("pt.module_pk = ?")
            params.append(module_pk)
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT pt.*, m.module_code, m.title AS module_title
            FROM practical_tasks pt
            LEFT JOIN modules m ON m.id = pt.module_pk
            {where_sql}
            ORDER BY pt.task_id ASC, pt.id ASC
            """,
            params,
        ).fetchall()
        tasks = []
        for r in rows:
            t = dict(r)
            t["steps"] = json.loads(t.get("steps_json") or "[]")
            t["criteria"] = [
                dict(c)
                for c in conn.execute(
                    "SELECT * FROM task_criteria WHERE task_pk = ? ORDER BY sort_order ASC, id ASC",
                    (r["id"],),
                ).fetchall()
            ]
            t["attempts_count"] = conn.execute(
                "SELECT COUNT(*) AS c FROM practice_attempts WHERE task_pk = ?", (r["id"],)
            ).fetchone()["c"]
            tasks.append(t)
        return tasks
    finally:
        conn.close()


def save_practical_task(data: dict[str, Any], task_pk: Optional[int] = None) -> dict[str, Any]:
    title = (data.get("title") or "").strip()
    if not title:
        raise ValidationError("Task title is required.")
    vehicle_type = data.get("vehicle_type") or "General"
    if vehicle_type not in ("Petrol", "EV", "General"):
        raise ValidationError("Vehicle type must be Petrol, EV, or General.")
    difficulty = data.get("difficulty_level") or "Beginner"
    if difficulty not in ("Beginner", "Intermediate", "Supervised Advanced"):
        raise ValidationError("Invalid difficulty level.")
    status = data.get("status") or "Active"
    if status not in ("Active", "Inactive"):
        raise ValidationError("Invalid task status.")

    steps = data.get("steps")
    if isinstance(steps, str):
        steps = [s.strip() for s in steps.splitlines() if s.strip()]
    elif not isinstance(steps, list):
        steps = []

    raw_mpk = data.get("module_pk")
    module_pk = int(raw_mpk) if raw_mpk not in (None, "", "null") else None
    criteria = data.get("criteria")
    now = utc_now_iso()

    with db_transaction() as conn:
        if task_pk is None:
            task_id = (data.get("task_id") or "").strip() or generate_code(conn, "practical_tasks", "task_id", "PT-", 2)
            cur = conn.execute(
                """
                INSERT INTO practical_tasks (
                    task_id, module_pk, title, category, vehicle_type, difficulty_level,
                    description, learning_objectives, tools_equipment, safety_precautions,
                    required_prior_knowledge, steps_json, expected_outcome,
                    simulation_note, evidence_remarks_guidance,
                    estimated_duration_minutes, supervision_requirement, status,
                    is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    task_id, module_pk, title, (data.get("category") or "General Servicing").strip(),
                    vehicle_type, difficulty, (data.get("description") or "").strip(),
                    (data.get("learning_objectives") or "").strip(),
                    (data.get("tools_equipment") or "").strip(),
                    (data.get("safety_precautions") or "").strip(),
                    (data.get("required_prior_knowledge") or "").strip(),
                    json.dumps(steps),
                    (data.get("expected_outcome") or "").strip(),
                    (data.get("simulation_note") or "").strip(),
                    (data.get("evidence_remarks_guidance") or "").strip(),
                    max(5, int(data.get("estimated_duration_minutes", 45))),
                    (data.get("supervision_requirement") or "Trainer supervision required").strip(),
                    status, now, now,
                ),
            )
            task_pk = cur.lastrowid
        else:
            existing = conn.execute("SELECT * FROM practical_tasks WHERE id = ?", (task_pk,)).fetchone()
            if not existing:
                raise NotFoundError("Practical task not found.")
            conn.execute(
                """
                UPDATE practical_tasks SET
                    module_pk = ?, title = ?, category = ?, vehicle_type = ?, difficulty_level = ?,
                    description = ?, learning_objectives = ?, tools_equipment = ?,
                    safety_precautions = ?, required_prior_knowledge = ?, steps_json = ?,
                    expected_outcome = ?, simulation_note = ?, evidence_remarks_guidance = ?,
                    estimated_duration_minutes = ?, supervision_requirement = ?,
                    status = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    module_pk if "module_pk" in data else existing["module_pk"],
                    title,
                    (data.get("category", existing["category"]) or "").strip(),
                    vehicle_type,
                    difficulty,
                    (data.get("description", existing["description"]) or "").strip(),
                    (data.get("learning_objectives", existing["learning_objectives"]) or "").strip(),
                    (data.get("tools_equipment", existing["tools_equipment"]) or "").strip(),
                    (data.get("safety_precautions", existing["safety_precautions"]) or "").strip(),
                    (data.get("required_prior_knowledge", existing["required_prior_knowledge"]) or "").strip(),
                    json.dumps(steps) if "steps" in data else existing["steps_json"],
                    (data.get("expected_outcome", existing["expected_outcome"]) or "").strip(),
                    (data.get("simulation_note", existing["simulation_note"]) or "").strip(),
                    (data.get("evidence_remarks_guidance", existing["evidence_remarks_guidance"]) or "").strip(),
                    max(5, int(data.get("estimated_duration_minutes", existing["estimated_duration_minutes"]))),
                    (data.get("supervision_requirement", existing["supervision_requirement"]) or "").strip(),
                    status,
                    now,
                    task_pk,
                ),
            )

        if isinstance(criteria, list) and len(criteria) > 0:
            conn.execute("DELETE FROM task_criteria WHERE task_pk = ?", (task_pk,))
            for idx, c in enumerate(criteria, start=1):
                ctext = (c.get("criterion_text") or "").strip()
                if not ctext:
                    continue
                is_sc = int(bool(c.get("is_safety_critical", 0)))
                is_mand = 1 if is_sc else int(bool(c.get("is_mandatory", 1)))
                conn.execute(
                    """
                    INSERT INTO task_criteria (task_pk, criterion_text, is_safety_critical, is_mandatory, sort_order, is_demo)
                    VALUES (?, ?, ?, ?, ?, 0)
                    """,
                    (task_pk, ctext, is_sc, is_mand, idx),
                )
        elif task_pk and conn.execute("SELECT COUNT(*) AS c FROM task_criteria WHERE task_pk = ?", (task_pk,)).fetchone()["c"] == 0:
            from curriculum_data import STANDARD_ASSESSMENT_CRITERIA
            for idx, (ctext, is_sc, is_mand) in enumerate(STANDARD_ASSESSMENT_CRITERIA, start=1):
                conn.execute(
                    "INSERT INTO task_criteria (task_pk, criterion_text, is_safety_critical, is_mandatory, sort_order, is_demo) VALUES (?, ?, ?, ?, ?, 0)",
                    (task_pk, ctext, is_sc, is_mand, idx),
                )
    return next(t for t in list_practical_tasks() if t["id"] == task_pk)


def list_practice_attempts(
    trainee_pk: Optional[int] = None,
    task_pk: Optional[int] = None,
    batch_pk: Optional[int] = None,
    status: str = "",
) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = ["t.is_archived = 0"]
        params: list[Any] = []
        if trainee_pk:
            clauses.append("pa.trainee_pk = ?")
            params.append(trainee_pk)
        if task_pk:
            clauses.append("pa.task_pk = ?")
            params.append(task_pk)
        if batch_pk:
            clauses.append("pa.batch_pk = ?")
            params.append(batch_pk)
        if status:
            clauses.append("pa.assessment_status = ?")
            params.append(status)

        where_sql = "WHERE " + " AND ".join(clauses)
        rows = conn.execute(
            f"""
            SELECT pa.*, t.trainee_id, t.full_name AS trainee_name,
                   pt.task_id, pt.title AS task_title, pt.vehicle_type,
                   tnr.full_name AS trainer_name, b.batch_name
            FROM practice_attempts pa
            JOIN trainees t ON t.id = pa.trainee_pk
            JOIN practical_tasks pt ON pt.id = pa.task_pk
            LEFT JOIN trainers tnr ON tnr.id = pa.trainer_pk
            LEFT JOIN batches b ON b.id = pa.batch_pk
            {where_sql}
            ORDER BY pa.attempt_date DESC, pa.id DESC
            """,
            params,
        ).fetchall()
        attempts = []
        for r in rows:
            a = dict(r)
            a["photos"] = [
                dict(p)
                for p in conn.execute(
                    "SELECT id, photo_id, caption, upload_date, original_filename FROM evidence_photos WHERE attempt_pk = ? ORDER BY id DESC",
                    (r["id"],),
                ).fetchall()
            ]
            attempts.append(a)
        return attempts
    finally:
        conn.close()


def create_practice_attempt(data: dict[str, Any]) -> dict[str, Any]:
    trainee_pk = int(data.get("trainee_pk") or 0)
    task_pk = int(data.get("task_pk") or 0)
    trainer_pk = int(data.get("trainer_pk") or 0) if data.get("trainer_pk") else None
    if not trainee_pk or not task_pk:
        raise ValidationError("Trainee and practical task are required.")
    if not trainer_pk:
        raise ValidationError("Supervising trainer is required.")

    attempt_date = (data.get("attempt_date") or local_today_iso()).strip()
    duration_minutes = max(5, int(data.get("duration_minutes", 30)))
    now = utc_now_iso()

    with db_transaction() as conn:
        trainee = conn.execute("SELECT id, batch_pk FROM trainees WHERE id = ? AND is_archived = 0", (trainee_pk,)).fetchone()
        if not trainee:
            raise NotFoundError("Trainee not found.")
        if not conn.execute("SELECT id FROM practical_tasks WHERE id = ?", (task_pk,)).fetchone():
            raise NotFoundError("Practical task not found.")
        if not conn.execute("SELECT id FROM trainers WHERE id = ?", (trainer_pk,)).fetchone():
            raise NotFoundError("Supervising trainer not found.")

        prev = conn.execute(
            "SELECT COALESCE(MAX(attempt_number), 0) AS m FROM practice_attempts WHERE trainee_pk = ? AND task_pk = ?",
            (trainee_pk, task_pk),
        ).fetchone()["m"]
        attempt_number = prev + 1
        year = attempt_date[:4] if len(attempt_date) >= 4 else local_today_iso()[:4]
        attempt_id = generate_code(conn, "practice_attempts", "attempt_id", f"ATT-{year}-", 4)
        batch_pk = int(data["batch_pk"]) if data.get("batch_pk") else trainee["batch_pk"]

        cur = conn.execute(
            """
            INSERT INTO practice_attempts (
                attempt_id, trainee_pk, task_pk, batch_pk, trainer_pk,
                attempt_number, attempt_date, duration_minutes, work_performed,
                tools_used, observations, assessment_status, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Not assessed', 0, ?, ?)
            """,
            (
                attempt_id, trainee_pk, task_pk, batch_pk, trainer_pk,
                attempt_number, attempt_date, duration_minutes,
                (data.get("work_performed") or "").strip(),
                (data.get("tools_used") or "").strip(),
                (data.get("observations") or "").strip(),
                now, now,
            ),
        )
        new_id = cur.lastrowid
    return next(a for a in list_practice_attempts() if a["id"] == new_id)


# ---------------------------------------------------------------------------
# Practical Assessments & Trainer Feedback
# ---------------------------------------------------------------------------

def list_assessments(
    batch_pk: Optional[int] = None,
    trainee_pk: Optional[int] = None,
    task_pk: Optional[int] = None,
    result_filter: str = "",
) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = ["t.is_archived = 0"]
        params: list[Any] = []
        if batch_pk:
            clauses.append("a.batch_pk = ?")
            params.append(batch_pk)
        if trainee_pk:
            clauses.append("a.trainee_pk = ?")
            params.append(trainee_pk)
        if task_pk:
            clauses.append("a.task_pk = ?")
            params.append(task_pk)
        if result_filter:
            clauses.append("a.overall_result = ?")
            params.append(result_filter)
        where_sql = "WHERE " + " AND ".join(clauses)

        rows = conn.execute(
            f"""
            SELECT a.*, t.trainee_id, t.full_name AS trainee_name,
                   pt.task_id, pt.title AS task_title, pt.vehicle_type,
                   pa.attempt_id, pa.attempt_number,
                   tnr.full_name AS trainer_name, b.batch_name
            FROM assessments a
            JOIN trainees t ON t.id = a.trainee_pk
            JOIN practical_tasks pt ON pt.id = a.task_pk
            JOIN practice_attempts pa ON pa.id = a.attempt_pk
            JOIN trainers tnr ON tnr.id = a.trainer_pk
            LEFT JOIN batches b ON b.id = a.batch_pk
            {where_sql}
            ORDER BY a.assessment_date DESC, a.id DESC
            """,
            params,
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["criteria_results"] = [
                dict(c)
                for c in conn.execute(
                    "SELECT * FROM assessment_criterion_results WHERE assessment_pk = ? ORDER BY id",
                    (r["id"],),
                ).fetchall()
            ]
            fb = conn.execute(
                "SELECT * FROM trainer_feedback WHERE assessment_pk = ?", (r["id"],)
            ).fetchone()
            d["feedback"] = dict(fb) if fb else None
            d["photos"] = [
                dict(p)
                for p in conn.execute(
                    "SELECT id, photo_id, caption, upload_date FROM evidence_photos WHERE assessment_pk = ? OR attempt_pk = ?",
                    (r["id"], r["attempt_pk"]),
                ).fetchall()
            ]
            d["audit_log"] = [
                dict(al)
                for al in conn.execute(
                    "SELECT * FROM assessment_audit_log WHERE assessment_pk = ? ORDER BY changed_at DESC",
                    (r["id"],),
                ).fetchall()
            ]
            results.append(d)
        return results
    finally:
        conn.close()


def _validate_and_compute_competency(
    criteria_results: list[dict[str, Any]], requested_result: str
) -> tuple[str, int, int]:
    if not criteria_results:
        raise ValidationError("At least one assessment criterion result is required.")
    valid_crit = {"Pass", "Needs practice", "Not applicable"}
    valid_overall = {"Not assessed", "Needs practice", "Competent", "Reassessment required"}
    if requested_result not in valid_overall:
        raise ValidationError("Invalid overall competency status.")

    safety_passed = True
    mandatory_passed = True
    for cr in criteria_results:
        res = cr.get("result")
        if res not in valid_crit:
            raise ValidationError(f"Invalid criterion result: {res}")
        is_sc = bool(cr.get("is_safety_critical"))
        is_mand = bool(cr.get("is_mandatory")) or is_sc
        if is_mand and res == "Not applicable":
            raise ValidationError(
                f"Mandatory criterion '{cr.get('criterion_text')}' cannot be marked 'Not applicable'."
            )
        if is_sc and res != "Pass":
            safety_passed = False
        if is_mand and res != "Pass":
            mandatory_passed = False

    if requested_result == "Competent":
        if not safety_passed:
            raise ValidationError(
                "Competency rule violation: A safety-critical criterion failed. Cannot mark 'Competent'."
            )
        if not mandatory_passed:
            raise ValidationError(
                "Competency rule violation: All mandatory criteria must Pass to mark 'Competent'."
            )

    return requested_result, int(safety_passed), int(mandatory_passed)


def save_assessment(data: dict[str, Any], admin_name: str, assessment_pk: Optional[int] = None) -> dict[str, Any]:
    attempt_pk = int(data.get("attempt_pk") or 0)
    trainer_pk = int(data.get("trainer_pk") or 0)
    assessment_date = (data.get("assessment_date") or local_today_iso()).strip()
    requested_result = data.get("overall_result") or ""
    criteria_results = data.get("criteria_results") or []
    feedback = data.get("feedback") or {}

    if not trainer_pk:
        raise ValidationError("Evaluating trainer must be selected.")
    if not assessment_date:
        raise ValidationError("Assessment date is required.")
    if not (feedback.get("what_went_well") or "").strip() and not (feedback.get("needs_improvement") or "").strip():
        raise ValidationError("Trainer feedback (what went well / needs improvement) is required.")

    overall_result, safety_passed, mandatory_passed = _validate_and_compute_competency(
        criteria_results, requested_result
    )
    now = utc_now_iso()

    with db_transaction() as conn:
        trainer = conn.execute("SELECT id FROM trainers WHERE id = ?", (trainer_pk,)).fetchone()
        if not trainer:
            raise NotFoundError("Trainer not found.")

        if assessment_pk is None:
            if not attempt_pk:
                raise ValidationError("Practice attempt must be selected.")
            attempt = conn.execute("SELECT * FROM practice_attempts WHERE id = ?", (attempt_pk,)).fetchone()
            if not attempt:
                raise NotFoundError("Practice attempt not found.")

            year = assessment_date[:4] if len(assessment_date) >= 4 else local_today_iso()[:4]
            assessment_id = generate_code(conn, "assessments", "assessment_id", f"ASM-{year}-", 4)
            cur = conn.execute(
                """
                INSERT INTO assessments (
                    assessment_id, trainee_pk, task_pk, attempt_pk, batch_pk,
                    trainer_pk, assessment_date, overall_result, safety_passed,
                    mandatory_passed, recommended_next_action, evaluated_by_admin,
                    is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    assessment_id, attempt["trainee_pk"], attempt["task_pk"], attempt_pk, attempt["batch_pk"],
                    trainer_pk, assessment_date, overall_result, safety_passed, mandatory_passed,
                    (data.get("recommended_next_action") or "").strip(), admin_name, now, now,
                ),
            )
            assessment_pk = cur.lastrowid

            for cr in criteria_results:
                is_sc = int(bool(cr.get("is_safety_critical")))
                is_mand = 1 if is_sc else int(bool(cr.get("is_mandatory", 1)))
                conn.execute(
                    """
                    INSERT INTO assessment_criterion_results (
                        assessment_pk, criterion_pk, criterion_text,
                        is_safety_critical, is_mandatory, result, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        assessment_pk,
                        cr.get("criterion_pk"),
                        cr["criterion_text"],
                        is_sc,
                        is_mand,
                        cr["result"],
                        (cr.get("notes") or "").strip(),
                    ),
                )

            conn.execute(
                """
                INSERT INTO trainer_feedback (
                    assessment_pk, trainee_pk, trainer_pk,
                    what_went_well, needs_improvement, safety_observations,
                    mistakes_difficulties, recommended_practice,
                    next_assessment_recommendation, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    assessment_pk, attempt["trainee_pk"], trainer_pk,
                    (feedback.get("what_went_well") or "").strip(),
                    (feedback.get("needs_improvement") or "").strip(),
                    (feedback.get("safety_observations") or "").strip(),
                    (feedback.get("mistakes_difficulties") or "").strip(),
                    (feedback.get("recommended_practice") or "").strip(),
                    (feedback.get("next_assessment_recommendation") or "").strip(),
                    now, now,
                ),
            )
            conn.execute(
                "UPDATE practice_attempts SET assessment_status = ?, updated_at = ? WHERE id = ?",
                (overall_result, now, attempt_pk),
            )
            conn.execute(
                """
                INSERT INTO assessment_audit_log (
                    assessment_pk, action, previous_result, new_result,
                    changed_by, change_note, changed_at
                ) VALUES (?, 'CREATE', '', ?, ?, ?, ?)
                """,
                (assessment_pk, overall_result, admin_name, "Assessment recorded", now),
            )
        else:
            existing = conn.execute("SELECT * FROM assessments WHERE id = ?", (assessment_pk,)).fetchone()
            if not existing:
                raise NotFoundError("Assessment not found.")
            prev_result = existing["overall_result"]
            conn.execute(
                """
                UPDATE assessments SET
                    trainer_pk = ?, assessment_date = ?, overall_result = ?,
                    safety_passed = ?, mandatory_passed = ?,
                    recommended_next_action = ?, evaluated_by_admin = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    trainer_pk, assessment_date, overall_result, safety_passed, mandatory_passed,
                    (data.get("recommended_next_action") or "").strip(), admin_name, now, assessment_pk,
                ),
            )
            conn.execute("DELETE FROM assessment_criterion_results WHERE assessment_pk = ?", (assessment_pk,))
            for cr in criteria_results:
                is_sc = int(bool(cr.get("is_safety_critical")))
                is_mand = 1 if is_sc else int(bool(cr.get("is_mandatory", 1)))
                conn.execute(
                    """
                    INSERT INTO assessment_criterion_results (
                        assessment_pk, criterion_pk, criterion_text,
                        is_safety_critical, is_mandatory, result, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        assessment_pk, cr.get("criterion_pk"), cr["criterion_text"],
                        is_sc, is_mand, cr["result"], (cr.get("notes") or "").strip(),
                    ),
                )
            conn.execute(
                """
                UPDATE trainer_feedback SET
                    trainer_pk = ?, what_went_well = ?, needs_improvement = ?,
                    safety_observations = ?, mistakes_difficulties = ?,
                    recommended_practice = ?, next_assessment_recommendation = ?, updated_at = ?
                WHERE assessment_pk = ?
                """,
                (
                    trainer_pk,
                    (feedback.get("what_went_well") or "").strip(),
                    (feedback.get("needs_improvement") or "").strip(),
                    (feedback.get("safety_observations") or "").strip(),
                    (feedback.get("mistakes_difficulties") or "").strip(),
                    (feedback.get("recommended_practice") or "").strip(),
                    (feedback.get("next_assessment_recommendation") or "").strip(),
                    now,
                    assessment_pk,
                ),
            )
            conn.execute(
                "UPDATE practice_attempts SET assessment_status = ?, updated_at = ? WHERE id = ?",
                (overall_result, now, existing["attempt_pk"]),
            )
            conn.execute(
                """
                INSERT INTO assessment_audit_log (
                    assessment_pk, action, previous_result, new_result,
                    changed_by, change_note, changed_at
                ) VALUES (?, 'UPDATE', ?, ?, ?, ?, ?)
                """,
                (
                    assessment_pk, prev_result, overall_result, admin_name,
                    (data.get("change_note") or "Assessment updated").strip(), now,
                ),
            )

    return next(a for a in list_assessments() if a["id"] == assessment_pk)


# ---------------------------------------------------------------------------
# Evidence Photos
# ---------------------------------------------------------------------------

def list_evidence_photos(
    batch_pk: Optional[int] = None,
    trainee_pk: Optional[int] = None,
    task_pk: Optional[int] = None,
    date_from: str = "",
    date_to: str = "",
    search: str = "",
) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        clauses = ["t.is_archived = 0"]
        params: list[Any] = []
        if batch_pk:
            clauses.append("(ep.batch_pk = ? OR t.batch_pk = ?)")
            params.extend([batch_pk, batch_pk])
        if trainee_pk:
            clauses.append("ep.trainee_pk = ?")
            params.append(trainee_pk)
        if task_pk:
            clauses.append("ep.task_pk = ?")
            params.append(task_pk)
        if date_from:
            clauses.append("ep.upload_date >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("ep.upload_date <= ?")
            params.append(date_to)
        if search:
            clauses.append("(lower(ep.caption) LIKE ? OR lower(t.full_name) LIKE ? OR lower(pt.title) LIKE ?)")
            q = f"%{search.lower().strip()}%"
            params.extend([q, q, q])
        where_sql = "WHERE " + " AND ".join(clauses)
        rows = conn.execute(
            f"""
            SELECT ep.*,
                   t.trainee_id, t.full_name AS trainee_name,
                   COALESCE(b.batch_name, tb.batch_name, 'Unassigned') AS batch_name,
                   pt.task_id, pt.title AS task_title,
                   pa.attempt_id, pa.attempt_number, pa.assessment_status,
                   a.assessment_id, a.overall_result AS assessment_result
            FROM evidence_photos ep
            JOIN trainees t ON t.id = ep.trainee_pk
            LEFT JOIN batches b ON b.id = ep.batch_pk
            LEFT JOIN batches tb ON tb.id = t.batch_pk
            LEFT JOIN practical_tasks pt ON pt.id = ep.task_pk
            LEFT JOIN practice_attempts pa ON pa.id = ep.attempt_pk
            LEFT JOIN assessments a ON a.id = ep.assessment_pk
            {where_sql}
            ORDER BY ep.upload_date DESC, ep.id DESC
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Reports (All 10 reports + PDF & CSV export)
# ---------------------------------------------------------------------------

def _to_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def generate_report(report_type: str, filters: dict[str, Any]) -> dict[str, Any]:
    batch_pk = int(filters["batch_pk"]) if filters.get("batch_pk") else None
    trainee_pk = int(filters["trainee_pk"]) if filters.get("trainee_pk") else None
    module_pk = int(filters["module_pk"]) if filters.get("module_pk") else None
    date_from = (filters.get("date_from") or "").strip()
    date_to = (filters.get("date_to") or "").strip()

    conn = get_connection()
    try:
        generated_at = utc_now_iso()
        meta_lines = [f"Generated: {generated_at}"]
        if date_from or date_to:
            meta_lines.append(f"Date Filter: {date_from or 'Start'} to {date_to or 'Present'}")

        if report_type == "individual_trainee":
            if not trainee_pk:
                first_tr = conn.execute("SELECT id FROM trainees WHERE is_archived = 0 ORDER BY id LIMIT 1").fetchone()
                if not first_tr:
                    raise ValidationError("Select a trainee to generate the Individual Trainee Progress Report.")
                trainee_pk = first_tr["id"]
            profile = get_trainee_profile(trainee_pk)
            tr = profile["trainee"]
            pil = profile["pillars"]
            title = f"Individual Trainee Progress Report - {tr['full_name']}"
            subtitle = f"ID: {tr['trainee_id']} | Batch: {tr.get('batch_name') or 'Unassigned'} | Status: {tr['status']}"
            headers = ["Section", "Item", "Metric / Result", "Details"]
            rows = [
                ["Trainee Details", tr["full_name"], tr["trainee_id"], f"Age {tr['age']}, {tr['education_qualification']} ({tr['institution']})"],
                ["Attendance", "Attendance Percentage", f"{pil['attendance']['attendance_percentage']}%", f"{pil['attendance']['days_attended']} effective days of {pil['attendance']['total_days']} recorded"],
                ["Attendance", "Total Training Hours", f"{pil['attendance']['total_hours']} hrs", f"Present: {pil['attendance']['present_days']}, Late: {pil['attendance']['late_days']}, Half-day: {pil['attendance']['half_days']}, Absent: {pil['attendance']['absent_days']}"],
                ["Learning", "Lessons Completed", f"{pil['learning']['lessons_completed']} / {pil['learning']['total_lessons']}", f"{pil['learning']['lesson_completion_pct']}% completion"],
                ["Learning", "Quizzes Attempted", str(pil['learning']['quizzes_attempted']), f"Passed: {pil['learning']['quizzes_passed']} | Avg Score: {pil['learning']['average_quiz_score']}% (Knowledge only)"],
                ["Practical Exposure", "Tasks Attempted", str(pil['practical_exposure']['tasks_attempted']), f"Total Attempts: {pil['practical_exposure']['total_attempts']} | Practice Hours: {pil['practical_exposure']['practice_hours']}h"],
                ["Competency", "Tasks Marked Competent", str(pil['competency']['competent_tasks']), f"Needs Practice: {pil['competency']['needs_practice_tasks']} | Reassessment Required: {pil['competency']['reassessment_required_tasks']} | Not Assessed: {pil['competency']['not_assessed_tasks']}"],
            ]
            for qa in profile["quiz_attempts"]:
                rows.append(["Quiz History", qa["quiz_title"], f"{qa['score']}% ({'Pass' if qa['passed'] else 'Fail'})", f"Attempt #{qa['attempt_number']} on {qa['attempt_date']}"])
            for asm in profile["assessments"]:
                rows.append(["Competency Result", f"{asm['task_id']} {asm['task_title']}", asm["overall_result"], f"Date: {asm['assessment_date']} | Trainer: {asm['trainer_name']}"])
            for ep in profile["evidence_photos"]:
                rows.append(["Photo Evidence", ep["photo_id"], ep["upload_date"], f"{ep.get('task_title') or 'General'} - {ep.get('caption') or ep['original_filename']}"])
            for fb in profile["feedback_history"]:
                rows.append(["Trainer Feedback", fb["task_title"], fb["overall_result"], f"Well: {fb['what_went_well']} | Improve: {fb['needs_improvement']} | Rec: {fb['next_assessment_recommendation']}"])

            # Build rich multi-section PDF
            pdf = SimplePDFBuilder(title, subtitle, meta_lines + [
                "NOTE: Attendance, Learning/Quiz, Practical Exposure, and Competency are tracked independently.",
                "Passing a quiz or attendance hours never automatically confers practical competency.",
            ])
            pdf.add_section_heading("1. Trainee & Batch Information")
            pdf.add_key_value_grid([
                ("Trainee ID", tr["trainee_id"]),
                ("Full Name", tr["full_name"]),
                ("Age / Gender", f"{tr['age']} / {tr.get('gender') or '-'}"),
                ("Phone", tr["phone"]),
                ("Qualification", tr["education_qualification"]),
                ("Institution", tr["institution"]),
                ("Specialisation", tr["specialisation"]),
                ("Batch", tr.get("batch_name") or "Unassigned"),
                ("Joining Date", tr["joining_date"]),
                ("Status", tr["status"]),
            ])
            pdf.add_section_heading("2. Independent Progress Pillars")
            pdf.add_key_value_grid([
                ("Attendance %", f"{pil['attendance']['attendance_percentage']}%"),
                ("Total Training Hours", f"{pil['attendance']['total_hours']} hrs"),
                ("Lessons Completed", f"{pil['learning']['lessons_completed']} / {pil['learning']['total_lessons']}"),
                ("Quizzes Passed / Attempted", f"{pil['learning']['quizzes_passed']} / {pil['learning']['quizzes_attempted']} (Avg {pil['learning']['average_quiz_score']}%)"),
                ("Practical Tasks Attempted", f"{pil['practical_exposure']['tasks_attempted']} tasks ({pil['practical_exposure']['total_attempts']} attempts)"),
                ("Practical Hours", f"{pil['practical_exposure']['practice_hours']} hrs"),
                ("Competent Tasks", pil["competency"]["competent_tasks"]),
                ("Needs Practice / Reassess", f"{pil['competency']['needs_practice_tasks']} / {pil['competency']['reassessment_required_tasks']}"),
            ])
            pdf.add_section_heading("3. Quiz Results (Knowledge Only)")
            pdf.add_table(
                ["Date", "Module", "Quiz", "Attempt #", "Score", "Status"],
                [[q["attempt_date"], q["module_code"], q["quiz_title"], q["attempt_number"], f"{q['score']}%", "Passed" if q["passed"] else "Not Passed"] for q in profile["quiz_attempts"]],
                [1.1, 0.9, 2.3, 0.8, 0.8, 1.0],
            )
            pdf.add_section_heading("4. Practical Competency Assessments")
            pdf.add_table(
                ["Date", "Task", "Attempt", "Trainer", "Safety", "Result"],
                [[a["assessment_date"], f"{a['task_id']} {a['task_title']}", f"#{a['attempt_number']}", a["trainer_name"], "Pass" if a["safety_passed"] else "Fail", a["overall_result"]] for a in profile["assessments"]],
                [1.0, 2.3, 0.7, 1.4, 0.7, 1.2],
            )
            pdf.add_section_heading("5. Trainer Feedback & Areas for Improvement")
            pdf.add_table(
                ["Date", "Task", "What Went Well", "Needs Improvement / Safety", "Next Recommendation"],
                [[f["assessment_date"], f["task_title"], f["what_went_well"], f"{f['needs_improvement']} {f['safety_observations']}".strip(), f["next_assessment_recommendation"]] for f in profile["feedback_history"]],
                [0.9, 1.4, 1.7, 1.8, 1.5],
            )
            pdf.add_section_heading("6. Linked Photo Evidence Records")
            pdf.add_table(
                ["Photo ID", "Date", "Task", "Caption", "File"],
                [[p["photo_id"], p["upload_date"], p.get("task_title") or "General", p.get("caption") or "-", p["original_filename"]] for p in profile["evidence_photos"]],
                [1.1, 0.9, 1.5, 2.3, 1.4],
            )
            gallery_items: list[tuple[bytes, str, str]] = []
            for p in profile["evidence_photos"][:4]:
                fpath = (UPLOADS_DIR / (p.get("filename") or "")).resolve()
                if fpath.parent == UPLOADS_DIR.resolve() and fpath.is_file():
                    try:
                        gallery_items.append((
                            fpath.read_bytes(),
                            p["mime_type"],
                            f"{p['photo_id']} ({p['upload_date']}): {p.get('caption') or p.get('task_title') or p['original_filename']}",
                        ))
                    except OSError:
                        pass
            if gallery_items:
                pdf.add_image_gallery(gallery_items)
            pdf_bytes = pdf.build()
            return {
                "report_type": report_type,
                "title": title,
                "subtitle": subtitle,
                "headers": headers,
                "rows": rows,
                "csv_bytes": _to_csv_bytes(headers, rows),
                "pdf_bytes": pdf_bytes,
                "filename_base": f"sparkl_trainee_{tr['trainee_id']}",
            }

        # Filter helpers for tabular reports
        if report_type == "daily_attendance":
            clauses = ["t.is_archived = 0"]
            params: list[Any] = []
            if batch_pk:
                clauses.append("a.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("a.trainee_pk = ?")
                params.append(trainee_pk)
            if date_from:
                clauses.append("a.attendance_date >= ?")
                params.append(date_from)
            if date_to:
                clauses.append("a.attendance_date <= ?")
                params.append(date_to)
            rows_db = conn.execute(
                f"""
                SELECT a.attendance_date, b.batch_name, t.trainee_id, t.full_name,
                       a.status, a.hours_attended, a.remarks
                FROM attendance_records a
                JOIN trainees t ON t.id = a.trainee_pk
                JOIN batches b ON b.id = a.batch_pk
                WHERE {' AND '.join(clauses)}
                ORDER BY a.attendance_date DESC, b.batch_name, t.full_name
                """,
                params,
            ).fetchall()
            title = "Daily Attendance Register"
            headers = ["Date", "Batch", "Trainee ID", "Trainee Name", "Status", "Hours", "Remarks"]
            rows = [[r["attendance_date"], r["batch_name"], r["trainee_id"], r["full_name"], r["status"], r["hours_attended"], r["remarks"]] for r in rows_db]

        elif report_type == "batch_attendance":
            b_clause = "WHERE id = ?" if batch_pk else ""
            b_params = [batch_pk] if batch_pk else []
            batches = conn.execute(f"SELECT * FROM batches {b_clause} ORDER BY start_date DESC", b_params).fetchall()
            title = "Batch Attendance Summary Report"
            headers = ["Batch ID", "Batch Name", "Trainees", "Days Logged", "Present", "Late", "Half-day", "Absent", "Attendance %", "Total Hours"]
            rows = []
            for b in batches:
                recs = [dict(r) for r in conn.execute("SELECT status, hours_attended FROM attendance_records WHERE batch_pk = ?", (b["id"],)).fetchall()]
                st = _calc_attendance_stats(recs)
                tr_cnt = conn.execute("SELECT COUNT(*) AS c FROM trainees WHERE batch_pk = ? AND is_archived = 0", (b["id"],)).fetchone()["c"]
                rows.append([b["batch_id"], b["batch_name"], tr_cnt, st["total_days"], st["present_days"], st["late_days"], st["half_days"], st["absent_days"], f"{st['attendance_percentage']}%", st["total_hours"]])

        elif report_type == "training_hours":
            clauses = ["t.is_archived = 0"]
            params = []
            if batch_pk:
                clauses.append("t.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("t.id = ?")
                params.append(trainee_pk)
            trainees = conn.execute(
                f"SELECT t.id, t.trainee_id, t.full_name, b.batch_name FROM trainees t LEFT JOIN batches b ON b.id = t.batch_pk WHERE {' AND '.join(clauses)} ORDER BY t.full_name",
                params,
            ).fetchall()
            title = "Training Hours Report"
            headers = ["Trainee ID", "Trainee Name", "Batch", "Attendance Hours", "Practical Practice Hours", "Total Recorded Days"]
            rows = []
            for tr in trainees:
                att_q = "SELECT status, hours_attended FROM attendance_records WHERE trainee_pk = ?"
                att_p: list[Any] = [tr["id"]]
                if date_from:
                    att_q += " AND attendance_date >= ?"
                    att_p.append(date_from)
                if date_to:
                    att_q += " AND attendance_date <= ?"
                    att_p.append(date_to)
                att_st = _calc_attendance_stats([dict(r) for r in conn.execute(att_q, att_p).fetchall()])
                prac_mins = conn.execute("SELECT COALESCE(SUM(duration_minutes), 0) AS m FROM practice_attempts WHERE trainee_pk = ?", (tr["id"],)).fetchone()["m"]
                rows.append([tr["trainee_id"], tr["full_name"], tr["batch_name"] or "Unassigned", att_st["total_hours"], round(prac_mins / 60.0, 2), att_st["total_days"]])

        elif report_type == "learning_completion":
            clauses = ["t.is_archived = 0"]
            params = []
            if batch_pk:
                clauses.append("t.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("t.id = ?")
                params.append(trainee_pk)
            trainees = conn.execute(
                f"SELECT t.id, t.trainee_id, t.full_name, b.batch_name FROM trainees t LEFT JOIN batches b ON b.id = t.batch_pk WHERE {' AND '.join(clauses)} ORDER BY t.full_name",
                params,
            ).fetchall()
            l_clause = "WHERE m.is_archived = 0" + (" AND m.id = ?" if module_pk else "")
            l_params = [module_pk] if module_pk else []
            total_lessons = conn.execute(f"SELECT COUNT(*) AS c FROM lessons l JOIN modules m ON m.id = l.module_pk {l_clause}", l_params).fetchone()["c"]
            title = "Learning Completion Report"
            headers = ["Trainee ID", "Trainee Name", "Batch", "Lessons Completed", "Total Lessons", "Completion %"]
            rows = []
            for tr in trainees:
                c_q = "SELECT COUNT(*) AS c FROM lesson_completions lc JOIN lessons l ON l.id = lc.lesson_pk WHERE lc.trainee_pk = ?"
                c_p: list[Any] = [tr["id"]]
                if module_pk:
                    c_q += " AND l.module_pk = ?"
                    c_p.append(module_pk)
                comp = conn.execute(c_q, c_p).fetchone()["c"]
                pct = round((comp / total_lessons) * 100.0, 1) if total_lessons else 0.0
                rows.append([tr["trainee_id"], tr["full_name"], tr["batch_name"] or "Unassigned", comp, total_lessons, f"{pct}%"])

        elif report_type == "quiz_performance":
            clauses = ["t.is_archived = 0"]
            params = []
            if batch_pk:
                clauses.append("t.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("qa.trainee_pk = ?")
                params.append(trainee_pk)
            if module_pk:
                clauses.append("qa.module_pk = ?")
                params.append(module_pk)
            if date_from:
                clauses.append("qa.attempt_date >= ?")
                params.append(date_from)
            if date_to:
                clauses.append("qa.attempt_date <= ?")
                params.append(date_to)
            rows_db = conn.execute(
                f"""
                SELECT qa.attempt_code, qa.attempt_date, t.trainee_id, t.full_name,
                       m.module_code, q.title AS quiz_title, qa.attempt_number,
                       qa.score, qa.passed
                FROM quiz_attempts qa
                JOIN trainees t ON t.id = qa.trainee_pk
                JOIN modules m ON m.id = qa.module_pk
                JOIN quizzes q ON q.id = qa.quiz_pk
                WHERE {' AND '.join(clauses)}
                ORDER BY qa.attempt_date DESC, qa.id DESC
                """,
                params,
            ).fetchall()
            title = "Quiz Performance Report (Knowledge Check Only)"
            headers = ["Attempt Code", "Date", "Trainee ID", "Trainee Name", "Module", "Quiz", "Attempt #", "Score %", "Result"]
            rows = [[r["attempt_code"], r["attempt_date"], r["trainee_id"], r["full_name"], r["module_code"], r["quiz_title"], r["attempt_number"], f"{r['score']}%", "Passed" if r["passed"] else "Not Passed"] for r in rows_db]

        elif report_type == "practical_tasks":
            clauses = ["t.is_archived = 0"]
            params = []
            if batch_pk:
                clauses.append("pa.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("pa.trainee_pk = ?")
                params.append(trainee_pk)
            if date_from:
                clauses.append("pa.attempt_date >= ?")
                params.append(date_from)
            if date_to:
                clauses.append("pa.attempt_date <= ?")
                params.append(date_to)
            rows_db = conn.execute(
                f"""
                SELECT pa.attempt_id, pa.attempt_date, t.trainee_id, t.full_name,
                       pt.task_id, pt.title AS task_title, pt.vehicle_type,
                       pa.attempt_number, pa.duration_minutes, tnr.full_name AS trainer_name,
                       pa.assessment_status
                FROM practice_attempts pa
                JOIN trainees t ON t.id = pa.trainee_pk
                JOIN practical_tasks pt ON pt.id = pa.task_pk
                LEFT JOIN trainers tnr ON tnr.id = pa.trainer_pk
                WHERE {' AND '.join(clauses)}
                ORDER BY pa.attempt_date DESC, pa.id DESC
                """,
                params,
            ).fetchall()
            title = "Practical Task Completion Report"
            headers = ["Attempt ID", "Date", "Trainee ID", "Trainee", "Task", "Type", "Attempt #", "Duration (m)", "Trainer", "Status"]
            rows = [[r["attempt_id"], r["attempt_date"], r["trainee_id"], r["full_name"], f"{r['task_id']} {r['task_title']}", r["vehicle_type"], r["attempt_number"], r["duration_minutes"], r["trainer_name"] or "-", r["assessment_status"]] for r in rows_db]

        elif report_type == "competency_assessment":
            clauses = ["t.is_archived = 0"]
            params = []
            if batch_pk:
                clauses.append("a.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("a.trainee_pk = ?")
                params.append(trainee_pk)
            if date_from:
                clauses.append("a.assessment_date >= ?")
                params.append(date_from)
            if date_to:
                clauses.append("a.assessment_date <= ?")
                params.append(date_to)
            rows_db = conn.execute(
                f"""
                SELECT a.assessment_id, a.assessment_date, t.trainee_id, t.full_name,
                       pt.task_id, pt.title AS task_title, tnr.full_name AS trainer_name,
                       a.safety_passed, a.mandatory_passed, a.overall_result
                FROM assessments a
                JOIN trainees t ON t.id = a.trainee_pk
                JOIN practical_tasks pt ON pt.id = a.task_pk
                JOIN trainers tnr ON tnr.id = a.trainer_pk
                WHERE {' AND '.join(clauses)}
                ORDER BY a.assessment_date DESC, a.id DESC
                """,
                params,
            ).fetchall()
            title = "Competency Assessment Report"
            headers = ["Assessment ID", "Date", "Trainee ID", "Trainee", "Task", "Trainer", "Safety", "Mandatory", "Competency Result"]
            rows = [[r["assessment_id"], r["assessment_date"], r["trainee_id"], r["full_name"], f"{r['task_id']} {r['task_title']}", r["trainer_name"], "Pass" if r["safety_passed"] else "Fail", "Pass" if r["mandatory_passed"] else "Fail", r["overall_result"]] for r in rows_db]

        elif report_type == "trainer_feedback":
            clauses = ["t.is_archived = 0"]
            params = []
            if batch_pk:
                clauses.append("a.batch_pk = ?")
                params.append(batch_pk)
            if trainee_pk:
                clauses.append("tf.trainee_pk = ?")
                params.append(trainee_pk)
            if date_from:
                clauses.append("a.assessment_date >= ?")
                params.append(date_from)
            if date_to:
                clauses.append("a.assessment_date <= ?")
                params.append(date_to)
            rows_db = conn.execute(
                f"""
                SELECT a.assessment_date, t.trainee_id, t.full_name, pt.title AS task_title,
                       tnr.full_name AS trainer_name, a.overall_result,
                       tf.what_went_well, tf.needs_improvement, tf.safety_observations,
                       tf.next_assessment_recommendation
                FROM trainer_feedback tf
                JOIN assessments a ON a.id = tf.assessment_pk
                JOIN trainees t ON t.id = tf.trainee_pk
                JOIN practical_tasks pt ON pt.id = a.task_pk
                JOIN trainers tnr ON tnr.id = tf.trainer_pk
                WHERE {' AND '.join(clauses)}
                ORDER BY a.assessment_date DESC, tf.id DESC
                """,
                params,
            ).fetchall()
            title = "Trainer Feedback Report"
            headers = ["Date", "Trainee", "Task", "Trainer", "Result", "What Went Well", "Needs Improvement", "Safety Obs.", "Next Action"]
            rows = [[r["assessment_date"], f"{r['trainee_id']} {r['full_name']}", r["task_title"], r["trainer_name"], r["overall_result"], r["what_went_well"], r["needs_improvement"], r["safety_observations"], r["next_assessment_recommendation"]] for r in rows_db]

        elif report_type == "batch_summary":
            b_clause = "WHERE id = ?" if batch_pk else ""
            b_params = [batch_pk] if batch_pk else []
            batches = conn.execute(f"SELECT * FROM batches {b_clause} ORDER BY start_date DESC", b_params).fetchall()
            title = "Batch Summary Report"
            headers = ["Batch ID", "Batch Name", "Dates", "Status", "Enrolled / Cap", "Attendance %", "Training Hrs", "Practice Attempts", "Competent Assessments"]
            rows = []
            for b in batches:
                enrolled = conn.execute("SELECT COUNT(*) AS c FROM trainees WHERE batch_pk = ? AND is_archived = 0", (b["id"],)).fetchone()["c"]
                att_st = _calc_attendance_stats([dict(r) for r in conn.execute("SELECT status, hours_attended FROM attendance_records WHERE batch_pk = ?", (b["id"],)).fetchall()])
                attempts = conn.execute("SELECT COUNT(*) AS c FROM practice_attempts WHERE batch_pk = ?", (b["id"],)).fetchone()["c"]
                comp = conn.execute("SELECT COUNT(*) AS c FROM assessments WHERE batch_pk = ? AND overall_result = 'Competent'", (b["id"],)).fetchone()["c"]
                rows.append([b["batch_id"], b["batch_name"], f"{b['start_date']} to {b['end_date']}", b["status"], f"{enrolled} / {b['max_capacity']}", f"{att_st['attendance_percentage']}%", att_st["total_hours"], attempts, comp])

        else:
            raise ValidationError(f"Unknown report type: {report_type}")

        pdf = SimplePDFBuilder(title, "SparkL - Two-Wheeler Technician Training Management Platform", meta_lines)
        pdf.add_section_heading(title)
        pdf.add_table(headers, rows)
        pdf_bytes = pdf.build()

        return {
            "report_type": report_type,
            "title": title,
            "subtitle": "Filtered live report from saved SparkL records",
            "headers": headers,
            "rows": rows,
            "csv_bytes": _to_csv_bytes(headers, rows),
            "pdf_bytes": pdf_bytes,
            "filename_base": f"sparkl_{report_type}_{local_today_iso()}",
        }
    finally:
        conn.close()


def export_database_backup() -> dict[str, Any]:
    """Export all non-credential training records as a structured JSON snapshot."""
    conn = get_connection()
    try:
        tables = [
            "app_settings", "trainers", "batches", "batch_trainers", "trainees",
            "modules", "lessons", "lesson_completions", "quizzes", "quiz_questions",
            "quiz_attempts", "attendance_records", "attendance_audit_log",
            "practical_tasks", "task_criteria", "practice_attempts",
            "assessments", "assessment_criterion_results", "trainer_feedback",
            "assessment_audit_log", "evidence_photos",
        ]
        snapshot: dict[str, Any] = {
            "exported_at": utc_now_iso(),
            "platform": "SparkL - Two-Wheeler Technician Training Management Platform",
            "tables": {},
        }
        for tbl in tables:
            snapshot["tables"][tbl] = [dict(r) for r in conn.execute(f"SELECT * FROM {tbl}").fetchall()]
        return snapshot
    finally:
        conn.close()
