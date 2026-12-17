import base64
import json
import mimetypes
import re
import uuid
from email.parser import BytesParser
from email.policy import default as email_default_policy
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

from auth import (
    authenticate_admin,
    change_admin_password,
    ensure_default_admin,
    extract_session_token,
    get_admin_by_token,
    revoke_session,
)
from config import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_IMAGE_MIMES,
    DEFAULT_HOST,
    DEFAULT_PORT,
    MAX_UPLOAD_BYTES,
    SESSION_COOKIE_NAME,
    SESSION_DURATION_HOURS,
    STATIC_DIR,
    UPLOADS_DIR,
    ensure_directories,
)
from db import db_transaction, get_connection, init_db, local_today_iso, utc_now_iso
from curriculum_data import sync_proposed_curriculum
from seed_data import clear_demo_data, has_any_demo_data, seed_demo_data
from services import (
    NotFoundError,
    ValidationError,
    add_quiz_question,
    assign_trainee_to_batch,
    create_batch,
    create_or_update_module,
    create_practice_attempt,
    create_trainee,
    create_trainer,
    delete_quiz_question,
    export_database_backup,
    generate_code,
    generate_report,
    get_batch_attendance_sheet,
    get_batch_detail,
    get_dashboard_data,
    get_trainee_profile,
    list_assessments,
    list_batches,
    list_evidence_photos,
    list_modules,
    list_practical_tasks,
    list_practice_attempts,
    list_quiz_attempts,
    list_trainees,
    list_trainers,
    record_quiz_attempt,
    save_assessment,
    save_batch_attendance,
    save_lesson,
    save_practical_task,
    save_quiz,
    toggle_lesson_completion,
    update_batch,
    update_quiz_question,
    update_trainee,
    update_trainer,
)


def _detect_image_magic(raw: bytes) -> Optional[tuple[str, str]]:
    if len(raw) >= 8 and raw[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png", "image/png"
    if len(raw) >= 3 and raw[:3] == b"\xff\xd8\xff":
        return ".jpg", "image/jpeg"
    return None


def _validate_and_save_image(raw: bytes, original_filename: str, prefix: str = "ev") -> tuple[str, str, str, int]:
    if not raw:
        raise ValidationError("No image data received.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValidationError(f"Image exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    detected = _detect_image_magic(raw)
    if not detected:
        raise ValidationError("Unsupported or invalid image file. Only JPG, JPEG, and PNG images are allowed.")

    ext_magic, mime_magic = detected
    orig_ext = Path(original_filename or f"upload{ext_magic}").suffix.lower()
    if orig_ext and orig_ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Only .jpg, .jpeg, and .png file extensions are allowed.")

    ensure_directories()
    safe_name = f"{prefix}_{uuid.uuid4().hex}{ext_magic}"
    target = (UPLOADS_DIR / safe_name).resolve()
    if target.parent != UPLOADS_DIR.resolve():
        raise ValidationError("Invalid upload path.")
    target.write_bytes(raw)
    safe_orig = re.sub(r"[^A-Za-z0-9._-]", "_", Path(original_filename or safe_name).name)[:100]
    return safe_name, safe_orig, mime_magic, len(raw)


def _parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    raw_msg = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
    msg = BytesParser(policy=email_default_policy).parsebytes(raw_msg)
    fields: dict[str, str] = {}
    files: dict[str, dict[str, Any]] = {}
    if not msg.is_multipart():
        return fields, files
    for part in msg.iter_parts():
        disp = part.get("Content-Disposition", "")
        if not disp:
            continue
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            files[name] = {
                "filename": filename,
                "content_type": part.get_content_type(),
                "data": payload,
            }
        else:
            fields[name] = payload.decode("utf-8", errors="replace")
    return fields, files


class SparkLRequestHandler(BaseHTTPRequestHandler):
    server_version = "SparkL/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")

    def _send_json(self, status: int, payload: Any, headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self._send_security_headers()
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(
        self,
        status: int,
        data: bytes,
        content_type: str,
        filename: str = "",
        cache_control: str = "no-store",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_control)
        self._send_security_headers()
        if filename:
            safe_fn = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
            self.send_header("Content-Disposition", f'attachment; filename="{safe_fn}"')
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self, max_bytes: int = 12 * 1024 * 1024) -> bytes:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length < 0 or length > max_bytes:
            raise ValidationError("Request payload too large.")
        return self.rfile.read(length) if length > 0 else b""

    def _read_json(self) -> dict[str, Any]:
        raw = self._read_body()
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValidationError("JSON body must be an object.")
            return data
        except json.JSONDecodeError:
            raise ValidationError("Invalid JSON payload.")

    def _require_admin(self) -> Optional[dict[str, Any]]:
        token = extract_session_token(
            self.headers.get("Cookie", ""),
            self.headers.get("Authorization", ""),
        )
        admin = get_admin_by_token(token)
        if not admin:
            self._send_json(401, {"error": "Authentication required."})
            return None
        return admin

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (STATIC_DIR / clean).resolve()
        static_root = STATIC_DIR.resolve()
        if not str(target).startswith(str(static_root)) or not target.is_file():
            self._send_json(404, {"error": "Not found"})
            return
        ctype, _ = mimetypes.guess_type(str(target))
        if clean.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        elif clean.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif clean.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        elif clean.endswith(".svg"):
            ctype = "image/svg+xml; charset=utf-8"
        self._send_bytes(200, target.read_bytes(), ctype or "application/octet-stream", cache_control="no-cache")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        q = lambda k, default="": (qs.get(k, [default])[0] or "").strip()

        try:
            if path == "/" or path == "/index.html":
                self._serve_static("index.html")
                return
            if path.startswith("/static/"):
                self._serve_static(path[len("/static/"):])
                return

            if path == "/api/health":
                self._send_json(200, {"status": "ok", "app": "SparkL"})
                return

            if path == "/api/auth/me":
                token = extract_session_token(
                    self.headers.get("Cookie", ""),
                    self.headers.get("Authorization", ""),
                )
                admin = get_admin_by_token(token)
                if not admin:
                    self._send_json(200, {"authenticated": False, "admin": None})
                else:
                    self._send_json(200, {"authenticated": True, "admin": admin})
                return

            # All other /api/* routes require authenticated administrator
            if not path.startswith("/api/"):
                self._serve_static("index.html")
                return

            admin = self._require_admin()
            if not admin:
                return

            if path == "/api/dashboard":
                self._send_json(200, get_dashboard_data())
                return

            if path == "/api/trainers":
                inc_arch = q("include_archived") == "1"
                self._send_json(200, {"trainers": list_trainers(include_archived=inc_arch)})
                return

            if path == "/api/batches":
                self._send_json(200, {"batches": list_batches()})
                return

            m = re.fullmatch(r"/api/batches/(\d+)", path)
            if m:
                self._send_json(200, get_batch_detail(int(m.group(1))))
                return

            if path == "/api/trainees":
                b_pk = int(q("batch_pk")) if q("batch_pk").isdigit() else None
                self._send_json(
                    200,
                    {
                        "trainees": list_trainees(
                            search=q("search"),
                            batch_pk=b_pk,
                            status=q("status"),
                            include_archived=q("include_archived") == "1",
                            sort_by=q("sort", "created_desc"),
                        )
                    },
                )
                return

            m = re.fullmatch(r"/api/trainees/(\d+)", path)
            if m:
                self._send_json(200, get_trainee_profile(int(m.group(1))))
                return

            m = re.fullmatch(r"/api/trainees/(\d+)/photo", path)
            if m:
                conn = get_connection()
                try:
                    row = conn.execute(
                        "SELECT profile_photo_path FROM trainees WHERE id = ?", (int(m.group(1)),)
                    ).fetchone()
                    if not row or not row["profile_photo_path"]:
                        self._send_json(404, {"error": "No profile photo."})
                        return
                    fpath = (UPLOADS_DIR / row["profile_photo_path"]).resolve()
                    if fpath.parent != UPLOADS_DIR.resolve() or not fpath.is_file():
                        self._send_json(404, {"error": "Photo file not found."})
                        return
                    ctype = "image/png" if fpath.suffix.lower() == ".png" else "image/jpeg"
                    self._send_bytes(200, fpath.read_bytes(), ctype)
                    return
                finally:
                    conn.close()

            if path == "/api/attendance":
                b_pk_str = q("batch_pk")
                att_date = q("date") or local_today_iso()
                if not b_pk_str.isdigit():
                    batches = list_batches()
                    if not batches:
                        self._send_json(200, {"batch": None, "attendance_date": att_date, "rows": [], "audit_logs": [], "batch_summary": {}})
                        return
                    b_pk = batches[0]["id"]
                else:
                    b_pk = int(b_pk_str)
                self._send_json(200, get_batch_attendance_sheet(b_pk, att_date))
                return

            if path == "/api/modules":
                self._send_json(200, {"modules": list_modules(include_archived=q("include_archived") == "1")})
                return

            if path == "/api/quiz-attempts":
                tr_pk = int(q("trainee_pk")) if q("trainee_pk").isdigit() else None
                m_pk = int(q("module_pk")) if q("module_pk").isdigit() else None
                self._send_json(200, {"attempts": list_quiz_attempts(tr_pk, m_pk)})
                return

            if path == "/api/tasks":
                m_pk = int(q("module_pk")) if q("module_pk").isdigit() else None
                self._send_json(200, {"tasks": list_practical_tasks(vehicle_type=q("vehicle_type"), status=q("status"), module_pk=m_pk)})
                return

            if path == "/api/attempts":
                tr_pk = int(q("trainee_pk")) if q("trainee_pk").isdigit() else None
                tk_pk = int(q("task_pk")) if q("task_pk").isdigit() else None
                b_pk = int(q("batch_pk")) if q("batch_pk").isdigit() else None
                self._send_json(200, {"attempts": list_practice_attempts(tr_pk, tk_pk, b_pk, status=q("status"))})
                return

            if path == "/api/assessments":
                b_pk = int(q("batch_pk")) if q("batch_pk").isdigit() else None
                tr_pk = int(q("trainee_pk")) if q("trainee_pk").isdigit() else None
                tk_pk = int(q("task_pk")) if q("task_pk").isdigit() else None
                self._send_json(200, {"assessments": list_assessments(b_pk, tr_pk, tk_pk, result_filter=q("result"))})
                return

            if path == "/api/photos":
                b_pk = int(q("batch_pk")) if q("batch_pk").isdigit() else None
                tr_pk = int(q("trainee_pk")) if q("trainee_pk").isdigit() else None
                tk_pk = int(q("task_pk")) if q("task_pk").isdigit() else None
                self._send_json(
                    200,
                    {
                        "photos": list_evidence_photos(
                            batch_pk=b_pk,
                            trainee_pk=tr_pk,
                            task_pk=tk_pk,
                            date_from=q("date_from"),
                            date_to=q("date_to"),
                            search=q("search"),
                        )
                    },
                )
                return

            m = re.fullmatch(r"/api/photos/(\d+)/file", path)
            if m:
                conn = get_connection()
                try:
                    row = conn.execute(
                        "SELECT filename, mime_type FROM evidence_photos WHERE id = ?", (int(m.group(1)),)
                    ).fetchone()
                    if not row:
                        self._send_json(404, {"error": "Photo not found."})
                        return
                    fpath = (UPLOADS_DIR / row["filename"]).resolve()
                    if fpath.parent != UPLOADS_DIR.resolve() or not fpath.is_file():
                        self._send_json(404, {"error": "Photo file missing from storage."})
                        return
                    self._send_bytes(200, fpath.read_bytes(), row["mime_type"])
                    return
                finally:
                    conn.close()

            if path == "/api/reports":
                rtype = q("type", "batch_summary")
                fmt = q("format", "json").lower()
                rep = generate_report(
                    rtype,
                    {
                        "batch_pk": q("batch_pk"),
                        "trainee_pk": q("trainee_pk"),
                        "module_pk": q("module_pk"),
                        "date_from": q("date_from"),
                        "date_to": q("date_to"),
                    },
                )
                if fmt == "csv":
                    self._send_bytes(
                        200,
                        rep["csv_bytes"],
                        "text/csv; charset=utf-8",
                        filename=f"{rep['filename_base']}.csv",
                    )
                    return
                if fmt == "pdf":
                    self._send_bytes(
                        200,
                        rep["pdf_bytes"],
                        "application/pdf",
                        filename=f"{rep['filename_base']}.pdf",
                    )
                    return
                self._send_json(
                    200,
                    {
                        "report_type": rep["report_type"],
                        "title": rep["title"],
                        "subtitle": rep["subtitle"],
                        "headers": rep["headers"],
                        "rows": rep["rows"],
                    },
                )
                return

            if path == "/api/settings/backup":
                snap = export_database_backup()
                self._send_bytes(
                    200,
                    json.dumps(snap, indent=2).encode("utf-8"),
                    "application/json; charset=utf-8",
                    filename=f"sparkl_backup_{local_today_iso()}.json",
                )
                return

            m = re.fullmatch(r"/api/lessons/diagram/([A-Za-z0-9_.-]+)", path)
            if m:
                fname = m.group(1)
                fpath = (UPLOADS_DIR / fname).resolve()
                if fpath.parent != UPLOADS_DIR.resolve() or not fpath.is_file():
                    self._send_json(404, {"error": "Diagram not found."})
                    return
                ctype = "image/png" if fpath.suffix.lower() == ".png" else "image/jpeg"
                self._send_bytes(200, fpath.read_bytes(), ctype)
                return

            if path == "/api/settings":
                conn = get_connection()
                try:
                    settings = {
                        r["key"]: r["value"]
                        for r in conn.execute("SELECT key, value FROM app_settings").fetchall()
                    }
                    counts = {
                        "demo_trainees": conn.execute("SELECT COUNT(*) AS c FROM trainees WHERE is_demo = 1").fetchone()["c"],
                        "real_trainees": conn.execute("SELECT COUNT(*) AS c FROM trainees WHERE is_demo = 0").fetchone()["c"],
                        "demo_batches": conn.execute("SELECT COUNT(*) AS c FROM batches WHERE is_demo = 1").fetchone()["c"],
                        "real_batches": conn.execute("SELECT COUNT(*) AS c FROM batches WHERE is_demo = 0").fetchone()["c"],
                        "demo_assessments": conn.execute("SELECT COUNT(*) AS c FROM assessments WHERE is_demo = 1").fetchone()["c"],
                        "real_assessments": conn.execute("SELECT COUNT(*) AS c FROM assessments WHERE is_demo = 0").fetchone()["c"],
                    }
                    self._send_json(
                        200,
                        {
                            "admin": admin,
                            "settings": settings,
                            "has_demo_data": has_any_demo_data(),
                            "record_counts": counts,
                        },
                    )
                    return
                finally:
                    conn.close()

            self._send_json(404, {"error": "Endpoint not found."})

        except ValidationError as e:
            self._send_json(400, {"error": str(e)})
        except NotFoundError as e:
            self._send_json(404, {"error": str(e)})
        except Exception as e:
            self._send_json(500, {"error": f"Server error: {e}"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/auth/login":
                data = self._read_json()
                result = authenticate_admin(
                    data.get("email", ""),
                    data.get("password", ""),
                    self.headers.get("User-Agent", ""),
                )
                if not result:
                    self._send_json(401, {"error": "Invalid administrator email or password."})
                    return
                c = cookies.SimpleCookie()
                c[SESSION_COOKIE_NAME] = result["token"]
                c[SESSION_COOKIE_NAME]["path"] = "/"
                c[SESSION_COOKIE_NAME]["httponly"] = True
                c[SESSION_COOKIE_NAME]["samesite"] = "Lax"
                c[SESSION_COOKIE_NAME]["max-age"] = SESSION_DURATION_HOURS * 3600
                if self.headers.get("X-Forwarded-Proto", "").lower() == "https":
                    c[SESSION_COOKIE_NAME]["secure"] = True
                self._send_json(
                    200,
                    {"authenticated": True, "admin": result["admin"]},
                    headers={"Set-Cookie": c.output(header="").strip()},
                )
                return

            if path == "/api/auth/logout":
                token = extract_session_token(
                    self.headers.get("Cookie", ""),
                    self.headers.get("Authorization", ""),
                )
                revoke_session(token)
                c = cookies.SimpleCookie()
                c[SESSION_COOKIE_NAME] = ""
                c[SESSION_COOKIE_NAME]["path"] = "/"
                c[SESSION_COOKIE_NAME]["httponly"] = True
                c[SESSION_COOKIE_NAME]["max-age"] = 0
                self._send_json(
                    200,
                    {"authenticated": False},
                    headers={"Set-Cookie": c.output(header="").strip()},
                )
                return

            admin = self._require_admin()
            if not admin:
                return

            if path == "/api/trainers":
                self._send_json(201, {"trainer": create_trainer(self._read_json())})
                return

            if path == "/api/batches":
                self._send_json(201, {"batch": create_batch(self._read_json())})
                return

            m = re.fullmatch(r"/api/batches/(\d+)/trainees", path)
            if m:
                data = self._read_json()
                trainee_pk = int(data.get("trainee_pk") or 0)
                assign = bool(data.get("assign", True))
                self._send_json(200, {"batch": assign_trainee_to_batch(int(m.group(1)), trainee_pk, assign=assign)})
                return

            if path == "/api/trainees":
                self._send_json(201, {"profile": create_trainee(self._read_json())})
                return

            m = re.fullmatch(r"/api/trainees/(\d+)/photo", path)
            if m:
                trainee_pk = int(m.group(1))
                ctype = self.headers.get("Content-Type", "")
                raw_body = self._read_body()
                if "multipart/form-data" in ctype:
                    _, files = _parse_multipart(ctype, raw_body)
                    f = files.get("photo") or next(iter(files.values()), None)
                    if not f:
                        raise ValidationError("No photo file provided.")
                    img_bytes = f["data"]
                    orig_name = f["filename"]
                else:
                    payload = json.loads(raw_body.decode("utf-8"))
                    b64 = payload.get("image_base64", "")
                    if "," in b64:
                        b64 = b64.split(",", 1)[1]
                    img_bytes = base64.b64decode(b64)
                    orig_name = payload.get("filename", "profile.jpg")

                stored_name, _, _, _ = _validate_and_save_image(img_bytes, orig_name, prefix="profile")
                with db_transaction() as conn:
                    old = conn.execute("SELECT profile_photo_path FROM trainees WHERE id = ?", (trainee_pk,)).fetchone()
                    if not old:
                        raise NotFoundError("Trainee not found.")
                    old_path = old["profile_photo_path"]
                    conn.execute(
                        "UPDATE trainees SET profile_photo_path = ?, updated_at = ? WHERE id = ?",
                        (stored_name, utc_now_iso(), trainee_pk),
                    )
                    if old_path:
                        op = (UPLOADS_DIR / old_path).resolve()
                        if op.parent == UPLOADS_DIR.resolve() and op.is_file():
                            try:
                                op.unlink()
                            except OSError:
                                pass
                self._send_json(200, {"profile_photo_path": stored_name})
                return

            if path == "/api/attendance":
                data = self._read_json()
                batch_pk = int(data.get("batch_pk") or 0)
                att_date = (data.get("attendance_date") or "").strip()
                entries = data.get("entries") or []
                self._send_json(
                    200,
                    save_batch_attendance(batch_pk, att_date, entries, admin["full_name"]),
                )
                return

            if path == "/api/modules":
                self._send_json(201, {"module": create_or_update_module(self._read_json())})
                return

            m = re.fullmatch(r"/api/modules/(\d+)/lessons", path)
            if m:
                self._send_json(201, {"module": save_lesson(int(m.group(1)), self._read_json())})
                return

            m = re.fullmatch(r"/api/lessons/(\d+)/complete", path)
            if m:
                data = self._read_json()
                res = toggle_lesson_completion(
                    int(data.get("trainee_pk") or 0),
                    int(m.group(1)),
                    bool(data.get("completed", True)),
                    admin["full_name"],
                )
                self._send_json(200, res)
                return

            m = re.fullmatch(r"/api/modules/(\d+)/quizzes", path)
            if m:
                self._send_json(201, {"module": save_quiz(int(m.group(1)), self._read_json())})
                return

            m = re.fullmatch(r"/api/quizzes/(\d+)/questions", path)
            if m:
                self._send_json(201, {"module": add_quiz_question(int(m.group(1)), self._read_json())})
                return

            m = re.fullmatch(r"/api/quizzes/(\d+)/attempts", path)
            if m:
                data = self._read_json()
                res = record_quiz_attempt(
                    int(m.group(1)),
                    int(data.get("trainee_pk") or 0),
                    data.get("answers") or {},
                    data.get("attempt_date") or local_today_iso(),
                    admin["full_name"],
                )
                self._send_json(201, res)
                return

            if path == "/api/tasks":
                self._send_json(201, {"task": save_practical_task(self._read_json())})
                return

            if path == "/api/attempts":
                self._send_json(201, {"attempt": create_practice_attempt(self._read_json())})
                return

            if path == "/api/assessments":
                self._send_json(201, {"assessment": save_assessment(self._read_json(), admin["full_name"])})
                return

            if path == "/api/photos":
                ctype = self.headers.get("Content-Type", "")
                raw_body = self._read_body()
                if "multipart/form-data" in ctype:
                    fields, files = _parse_multipart(ctype, raw_body)
                    f = files.get("photo") or next(iter(files.values()), None)
                    if not f:
                        raise ValidationError("No photo file provided.")
                    img_bytes = f["data"]
                    orig_name = f["filename"]
                    trainee_pk = int(fields.get("trainee_pk") or 0)
                    attempt_pk = int(fields["attempt_pk"]) if (fields.get("attempt_pk") or "").isdigit() else None
                    assessment_pk = int(fields["assessment_pk"]) if (fields.get("assessment_pk") or "").isdigit() else None
                    task_pk = int(fields["task_pk"]) if (fields.get("task_pk") or "").isdigit() else None
                    caption = (fields.get("caption") or "").strip()
                    upload_date = (fields.get("upload_date") or local_today_iso()).strip()
                else:
                    payload = json.loads(raw_body.decode("utf-8"))
                    b64 = payload.get("image_base64", "")
                    if "," in b64:
                        b64 = b64.split(",", 1)[1]
                    try:
                        img_bytes = base64.b64decode(b64)
                    except Exception:
                        raise ValidationError("Invalid image data.")
                    orig_name = payload.get("filename", "camera_capture.jpg")
                    trainee_pk = int(payload.get("trainee_pk") or 0)
                    attempt_pk = int(payload["attempt_pk"]) if payload.get("attempt_pk") else None
                    assessment_pk = int(payload["assessment_pk"]) if payload.get("assessment_pk") else None
                    task_pk = int(payload["task_pk"]) if payload.get("task_pk") else None
                    caption = (payload.get("caption") or "").strip()
                    upload_date = (payload.get("upload_date") or local_today_iso()).strip()

                if not trainee_pk:
                    raise ValidationError("Trainee must be selected when uploading photo evidence.")

                stored_name, safe_orig, mime_type, fsize = _validate_and_save_image(img_bytes, orig_name, prefix="ev")
                now = utc_now_iso()
                with db_transaction() as conn:
                    tr = conn.execute("SELECT id, batch_pk FROM trainees WHERE id = ? AND is_archived = 0", (trainee_pk,)).fetchone()
                    if not tr:
                        raise NotFoundError("Trainee not found.")
                    batch_pk = tr["batch_pk"]
                    if attempt_pk:
                        att = conn.execute("SELECT task_pk, batch_pk FROM practice_attempts WHERE id = ?", (attempt_pk,)).fetchone()
                        if att:
                            task_pk = task_pk or att["task_pk"]
                            batch_pk = att["batch_pk"] or batch_pk
                    year = upload_date[:4] if len(upload_date) >= 4 else local_today_iso()[:4]
                    photo_id = generate_code(conn, "evidence_photos", "photo_id", f"PHO-{year}-", 4)
                    cur = conn.execute(
                        """
                        INSERT INTO evidence_photos (
                            photo_id, trainee_pk, attempt_pk, assessment_pk, batch_pk, task_pk,
                            filename, original_filename, mime_type, file_size, caption,
                            upload_date, uploaded_by, is_demo, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                        """,
                        (
                            photo_id, trainee_pk, attempt_pk, assessment_pk, batch_pk, task_pk,
                            stored_name, safe_orig, mime_type, fsize, caption,
                            upload_date, admin["full_name"], now,
                        ),
                    )
                    new_id = cur.lastrowid
                photo = next(p for p in list_evidence_photos() if p["id"] == new_id)
                self._send_json(201, {"photo": photo})
                return

            if path == "/api/settings/password":
                data = self._read_json()
                ok, msg = change_admin_password(
                    admin["id"],
                    data.get("current_password", ""),
                    data.get("new_password", ""),
                    data.get("full_name"),
                )
                if not ok:
                    self._send_json(400, {"error": msg})
                    return
                self._send_json(200, {"message": msg})
                return

            if path == "/api/settings/demo/clear":
                counts = clear_demo_data()
                self._send_json(200, {"message": "Demonstration data cleared. Real records remain intact.", "deleted": counts})
                return

            if path == "/api/settings/demo/reset":
                seed_demo_data(force=True)
                self._send_json(200, {"message": "Demonstration data reset cleanly. Real records remain intact."})
                return

            if path == "/api/lessons/diagram":
                ctype = self.headers.get("Content-Type", "")
                raw_body = self._read_body()
                if "multipart/form-data" not in ctype:
                    raise ValidationError("Multipart form upload required for diagram image.")
                _, files = _parse_multipart(ctype, raw_body)
                f = files.get("diagram") or next(iter(files.values()), None)
                if not f:
                    raise ValidationError("No diagram file provided.")
                stored_name, _, _, _ = _validate_and_save_image(f["data"], f["filename"], prefix="diag")
                self._send_json(201, {"diagram_url": f"/api/lessons/diagram/{stored_name}"})
                return

            self._send_json(404, {"error": "Endpoint not found."})

        except ValidationError as e:
            self._send_json(400, {"error": str(e)})
        except NotFoundError as e:
            self._send_json(404, {"error": str(e)})
        except Exception as e:
            self._send_json(500, {"error": f"Server error: {e}"})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            admin = self._require_admin()
            if not admin:
                return
            data = self._read_json()

            m = re.fullmatch(r"/api/trainers/(\d+)", path)
            if m:
                self._send_json(200, {"trainer": update_trainer(int(m.group(1)), data)})
                return

            m = re.fullmatch(r"/api/batches/(\d+)", path)
            if m:
                self._send_json(200, {"batch": update_batch(int(m.group(1)), data)})
                return

            m = re.fullmatch(r"/api/trainees/(\d+)", path)
            if m:
                self._send_json(200, {"profile": update_trainee(int(m.group(1)), data)})
                return

            m = re.fullmatch(r"/api/modules/(\d+)", path)
            if m:
                self._send_json(200, {"module": create_or_update_module(data, module_pk=int(m.group(1)))})
                return

            m = re.fullmatch(r"/api/lessons/(\d+)", path)
            if m:
                lpk = int(m.group(1))
                conn = get_connection()
                try:
                    row = conn.execute("SELECT module_pk FROM lessons WHERE id = ?", (lpk,)).fetchone()
                    if not row:
                        raise NotFoundError("Lesson not found.")
                    mpk = row["module_pk"]
                finally:
                    conn.close()
                self._send_json(200, {"module": save_lesson(mpk, data, lesson_pk=lpk)})
                return

            m = re.fullmatch(r"/api/quizzes/(\d+)", path)
            if m:
                qpk = int(m.group(1))
                conn = get_connection()
                try:
                    row = conn.execute("SELECT module_pk FROM quizzes WHERE id = ?", (qpk,)).fetchone()
                    if not row:
                        raise NotFoundError("Quiz not found.")
                    mpk = row["module_pk"]
                finally:
                    conn.close()
                self._send_json(200, {"module": save_quiz(mpk, data, quiz_pk=qpk)})
                return

            m = re.fullmatch(r"/api/questions/(\d+)", path)
            if m:
                self._send_json(200, {"module": update_quiz_question(int(m.group(1)), data)})
                return

            m = re.fullmatch(r"/api/tasks/(\d+)", path)
            if m:
                self._send_json(200, {"task": save_practical_task(data, task_pk=int(m.group(1)))})
                return

            m = re.fullmatch(r"/api/assessments/(\d+)", path)
            if m:
                self._send_json(200, {"assessment": save_assessment(data, admin["full_name"], assessment_pk=int(m.group(1)))})
                return

            m = re.fullmatch(r"/api/photos/(\d+)", path)
            if m:
                pid = int(m.group(1))
                with db_transaction() as conn:
                    if not conn.execute("SELECT id FROM evidence_photos WHERE id = ?", (pid,)).fetchone():
                        raise NotFoundError("Photo not found.")
                    conn.execute(
                        "UPDATE evidence_photos SET caption = ? WHERE id = ?",
                        ((data.get("caption") or "").strip(), pid),
                    )
                self._send_json(200, {"photo": next(p for p in list_evidence_photos() if p["id"] == pid)})
                return

            if path == "/api/settings/backup":
                snap = export_database_backup()
                self._send_bytes(
                    200,
                    json.dumps(snap, indent=2).encode("utf-8"),
                    "application/json; charset=utf-8",
                    filename=f"sparkl_backup_{local_today_iso()}.json",
                )
                return

            m = re.fullmatch(r"/api/lessons/diagram/([A-Za-z0-9_.-]+)", path)
            if m:
                fname = m.group(1)
                fpath = (UPLOADS_DIR / fname).resolve()
                if fpath.parent != UPLOADS_DIR.resolve() or not fpath.is_file():
                    self._send_json(404, {"error": "Diagram not found."})
                    return
                ctype = "image/png" if fpath.suffix.lower() == ".png" else "image/jpeg"
                self._send_bytes(200, fpath.read_bytes(), ctype)
                return

            if path == "/api/settings":
                now = utc_now_iso()
                with db_transaction() as conn:
                    for k in ("centre_name", "default_daily_hours"):
                        if k in data:
                            conn.execute(
                                "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
                                (k, str(data[k]).strip(), now),
                            )
                self._send_json(200, {"message": "Settings saved."})
                return

            self._send_json(404, {"error": "Endpoint not found."})

        except ValidationError as e:
            self._send_json(400, {"error": str(e)})
        except NotFoundError as e:
            self._send_json(404, {"error": str(e)})
        except Exception as e:
            self._send_json(500, {"error": f"Server error: {e}"})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            admin = self._require_admin()
            if not admin:
                return
            m = re.fullmatch(r"/api/photos/(\d+)", path)
            if m:
                pid = int(m.group(1))
                with db_transaction() as conn:
                    row = conn.execute("SELECT filename FROM evidence_photos WHERE id = ?", (pid,)).fetchone()
                    if not row:
                        raise NotFoundError("Photo not found.")
                    fname = row["filename"]
                    conn.execute("DELETE FROM evidence_photos WHERE id = ?", (pid,))
                p = (UPLOADS_DIR / fname).resolve()
                if p.parent == UPLOADS_DIR.resolve() and p.is_file():
                    try:
                        p.unlink()
                    except OSError:
                        pass
                self._send_json(200, {"deleted": True})
                return
            m = re.fullmatch(r"/api/questions/(\d+)", path)
            if m:
                self._send_json(200, {"module": delete_quiz_question(int(m.group(1)))})
                return
            self._send_json(404, {"error": "Endpoint not found."})
        except NotFoundError as e:
            self._send_json(404, {"error": str(e)})
        except Exception as e:
            self._send_json(500, {"error": f"Server error: {e}"})


def bootstrap_application() -> None:
    ensure_directories()
    init_db()
    ensure_default_admin()
    seed_demo_data(force=False)
    sync_proposed_curriculum(force=False)


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    bootstrap_application()
    httpd = ThreadingHTTPServer((host, port), SparkLRequestHandler)
    print(f"SparkL Training Management Platform running at http://{host}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down SparkL server...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    run_server()
