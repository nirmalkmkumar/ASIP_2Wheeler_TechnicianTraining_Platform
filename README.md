# SparkL – Two-Wheeler Technician Training Management Platform

**Tagline:** Learn. Practise. Prove.

SparkL is a functional, responsive web application built to support supervised petrol and electric two-wheeler workshop training for young learners (aged 18–25) from ITI and Polytechnic backgrounds.

## Architecture, Database & Storage Approach

- **Backend:** Pure Python 3 standard library (`http.server.ThreadingHTTPServer`, `sqlite3`, `hashlib`, `hmac`, `email.parser`, `csv`, `zlib`/`struct`). Zero external runtime dependencies are required.
- **Database:** Relational SQLite database (`data/sparkl.db`) in WAL mode with foreign keys enabled (`PRAGMA foreign_keys = ON`) across 19 normalized tables (`administrators`, `sessions`, `trainers`, `batches`, `batch_trainers`, `trainees`, `modules`, `lessons`, `lesson_completions`, `quizzes`, `quiz_questions`, `quiz_attempts`, `attendance_records`, `attendance_audit_log`, `practical_tasks`, `task_criteria`, `practice_attempts`, `assessments`, `assessment_criterion_results`, `trainer_feedback`, `assessment_audit_log`, `evidence_photos`, `app_settings`).
- **Persistent Image Storage:** Uploaded device photos and live camera captures are validated by size (max 5 MB), extension, and binary magic bytes (JPG/JPEG/PNG), stored persistently on disk under `data/uploads/` with randomized filenames, and served only to authenticated administrator sessions.
- **Reports:** Generates live JSON previews, Excel-compatible UTF-8 BOM `.csv` exports, and native multi-page `.pdf` downloads (`pdf_export.py`) for all 10 report types.
- **Security:** PBKDF2-HMAC-SHA256 password hashing (200,000 iterations with per-user salt), `HttpOnly; SameSite=Lax` session cookies hashed with HMAC-SHA256 in the database. All `/api/*` data endpoints reject unauthenticated requests with `401`.

## Running the Application

```powershell
python server.py
```

By default, SparkL listens on `http://127.0.0.1:8080`.

### Default Administrator Login (Change in Settings after first sign-in)
- **Email:** `admin@sparkl.local`
- **Password:** `SparkL@2026`

## Demonstration Data

On initial startup, SparkL populates clearly labelled fictional **Demo Data** (`is_demo = 1`):
- 1 demo batch (capacity 20), 9 fictional trainees, 2 fictional trainers, 5 days of sample attendance, the proposed 60-hour 6-module curriculum, quizzes, 12 practical tasks, sample attempts/assessments/feedback, and 2 demo diagram images.
- In **Settings**, administrators can click **Clear Demo Data** to remove fictional records without touching real records (`is_demo = 0`), or **Reset / Restore Demo Data**.

## Running Automated Tests

```powershell
python tests/test_sparkl.py
```
