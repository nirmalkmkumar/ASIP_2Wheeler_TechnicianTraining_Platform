import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from config import DB_PATH, ensure_directories


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_today_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def get_connection() -> sqlite3.Connection:
    ensure_directories()
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db_transaction() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS administrators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_code TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT UNIQUE NOT NULL,
    admin_id INTEGER NOT NULL REFERENCES administrators(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    user_agent TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trainers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trainer_id TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    email TEXT DEFAULT '',
    specialisation TEXT DEFAULT '',
    experience TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    notes TEXT DEFAULT '',
    is_archived INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT UNIQUE NOT NULL,
    batch_name TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    max_capacity INTEGER NOT NULL DEFAULT 20 CHECK (max_capacity >= 1),
    status TEXT NOT NULL DEFAULT 'Planned' CHECK (status IN ('Planned', 'Active', 'Completed', 'Archived')),
    notes TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS batch_trainers (
    batch_pk INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    trainer_pk INTEGER NOT NULL REFERENCES trainers(id) ON DELETE CASCADE,
    assigned_at TEXT NOT NULL,
    PRIMARY KEY (batch_pk, trainer_pk)
);

CREATE TABLE IF NOT EXISTS trainees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trainee_id TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    age INTEGER NOT NULL CHECK (age >= 15 AND age <= 60),
    gender TEXT DEFAULT '',
    phone TEXT NOT NULL,
    email TEXT DEFAULT '',
    education_qualification TEXT NOT NULL DEFAULT '',
    institution TEXT NOT NULL DEFAULT '',
    specialisation TEXT NOT NULL DEFAULT '',
    address TEXT DEFAULT '',
    joining_date TEXT NOT NULL,
    batch_pk INTEGER REFERENCES batches(id) ON DELETE SET NULL,
    emergency_contact TEXT DEFAULT '',
    profile_photo_path TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Completed', 'Withdrawn')),
    is_archived INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_code TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    learning_objectives TEXT DEFAULT '',
    planned_hours REAL NOT NULL DEFAULT 0,
    learn_hours REAL NOT NULL DEFAULT 0,
    practise_hours REAL NOT NULL DEFAULT 0,
    prove_hours REAL NOT NULL DEFAULT 0,
    topics_json TEXT NOT NULL DEFAULT '[]',
    practical_activities_json TEXT NOT NULL DEFAULT '[]',
    assessment_evidence_json TEXT NOT NULL DEFAULT '[]',
    safety_notes TEXT DEFAULT '',
    safety_restrictions TEXT DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_proposed_curriculum INTEGER NOT NULL DEFAULT 1,
    is_archived INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_pk INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    learning_outcomes TEXT DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    procedures_json TEXT NOT NULL DEFAULT '[]',
    examples TEXT DEFAULT '',
    common_mistakes TEXT DEFAULT '',
    summary TEXT DEFAULT '',
    knowledge_checks_json TEXT NOT NULL DEFAULT '[]',
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    diagram_url TEXT DEFAULT '',
    video_url TEXT DEFAULT '',
    safety_notes TEXT DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lesson_completions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    lesson_pk INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    completed_at TEXT NOT NULL,
    recorded_by TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trainee_pk, lesson_pk)
);

CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_pk INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    passing_score INTEGER NOT NULL DEFAULT 70 CHECK (passing_score >= 1 AND passing_score <= 100),
    is_active INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_pk INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    question_type TEXT NOT NULL CHECK (question_type IN ('mcq', 'tf')),
    question_text TEXT NOT NULL,
    options_json TEXT NOT NULL DEFAULT '[]',
    correct_answer TEXT NOT NULL,
    explanation TEXT DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_code TEXT UNIQUE NOT NULL,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    quiz_pk INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    module_pk INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    attempt_date TEXT NOT NULL,
    answers_json TEXT NOT NULL DEFAULT '{}',
    score REAL NOT NULL DEFAULT 0,
    correct_count INTEGER NOT NULL DEFAULT 0,
    total_questions INTEGER NOT NULL DEFAULT 0,
    passed INTEGER NOT NULL DEFAULT 0,
    attempt_number INTEGER NOT NULL DEFAULT 1,
    recorded_by TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS attendance_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    batch_pk INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    attendance_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Present', 'Absent', 'Late', 'Half-day', 'Excused')),
    hours_attended REAL NOT NULL DEFAULT 0 CHECK (hours_attended >= 0 AND hours_attended <= 24),
    remarks TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (trainee_pk, attendance_date)
);

CREATE TABLE IF NOT EXISTS attendance_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attendance_pk INTEGER NOT NULL REFERENCES attendance_records(id) ON DELETE CASCADE,
    trainee_pk INTEGER NOT NULL,
    batch_pk INTEGER NOT NULL,
    attendance_date TEXT NOT NULL,
    action TEXT NOT NULL,
    previous_status TEXT DEFAULT '',
    new_status TEXT NOT NULL,
    previous_hours REAL DEFAULT 0,
    new_hours REAL NOT NULL,
    previous_remarks TEXT DEFAULT '',
    new_remarks TEXT DEFAULT '',
    changed_by TEXT NOT NULL,
    changed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS practical_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT UNIQUE NOT NULL,
    module_pk INTEGER REFERENCES modules(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'General Servicing',
    vehicle_type TEXT NOT NULL DEFAULT 'General' CHECK (vehicle_type IN ('Petrol', 'EV', 'General')),
    difficulty_level TEXT NOT NULL DEFAULT 'Beginner' CHECK (difficulty_level IN ('Beginner', 'Intermediate', 'Supervised Advanced')),
    description TEXT NOT NULL DEFAULT '',
    learning_objectives TEXT DEFAULT '',
    tools_equipment TEXT DEFAULT '',
    safety_precautions TEXT DEFAULT '',
    required_prior_knowledge TEXT DEFAULT '',
    steps_json TEXT NOT NULL DEFAULT '[]',
    expected_outcome TEXT DEFAULT '',
    simulation_note TEXT DEFAULT '',
    evidence_remarks_guidance TEXT DEFAULT '',
    estimated_duration_minutes INTEGER NOT NULL DEFAULT 45,
    supervision_requirement TEXT NOT NULL DEFAULT 'Trainer supervision required',
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS task_criteria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_pk INTEGER NOT NULL REFERENCES practical_tasks(id) ON DELETE CASCADE,
    criterion_text TEXT NOT NULL,
    is_safety_critical INTEGER NOT NULL DEFAULT 0,
    is_mandatory INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS practice_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id TEXT UNIQUE NOT NULL,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    task_pk INTEGER NOT NULL REFERENCES practical_tasks(id) ON DELETE CASCADE,
    batch_pk INTEGER REFERENCES batches(id) ON DELETE SET NULL,
    trainer_pk INTEGER REFERENCES trainers(id) ON DELETE SET NULL,
    attempt_number INTEGER NOT NULL DEFAULT 1,
    attempt_date TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    work_performed TEXT DEFAULT '',
    tools_used TEXT DEFAULT '',
    observations TEXT DEFAULT '',
    assessment_status TEXT NOT NULL DEFAULT 'Not assessed' CHECK (assessment_status IN ('Not assessed', 'Needs practice', 'Competent', 'Reassessment required')),
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_id TEXT UNIQUE NOT NULL,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    task_pk INTEGER NOT NULL REFERENCES practical_tasks(id) ON DELETE CASCADE,
    attempt_pk INTEGER NOT NULL REFERENCES practice_attempts(id) ON DELETE CASCADE,
    batch_pk INTEGER REFERENCES batches(id) ON DELETE SET NULL,
    trainer_pk INTEGER NOT NULL REFERENCES trainers(id) ON DELETE RESTRICT,
    assessment_date TEXT NOT NULL,
    overall_result TEXT NOT NULL CHECK (overall_result IN ('Not assessed', 'Needs practice', 'Competent', 'Reassessment required')),
    safety_passed INTEGER NOT NULL DEFAULT 0,
    mandatory_passed INTEGER NOT NULL DEFAULT 0,
    recommended_next_action TEXT DEFAULT '',
    evaluated_by_admin TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment_criterion_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_pk INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    criterion_pk INTEGER REFERENCES task_criteria(id) ON DELETE SET NULL,
    criterion_text TEXT NOT NULL,
    is_safety_critical INTEGER NOT NULL DEFAULT 0,
    is_mandatory INTEGER NOT NULL DEFAULT 1,
    result TEXT NOT NULL CHECK (result IN ('Pass', 'Needs practice', 'Not applicable')),
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS trainer_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_pk INTEGER UNIQUE NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    trainer_pk INTEGER NOT NULL REFERENCES trainers(id) ON DELETE RESTRICT,
    what_went_well TEXT DEFAULT '',
    needs_improvement TEXT DEFAULT '',
    safety_observations TEXT DEFAULT '',
    mistakes_difficulties TEXT DEFAULT '',
    recommended_practice TEXT DEFAULT '',
    next_assessment_recommendation TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_pk INTEGER NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    previous_result TEXT DEFAULT '',
    new_result TEXT NOT NULL,
    changed_by TEXT NOT NULL,
    change_note TEXT DEFAULT '',
    changed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence_photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    photo_id TEXT UNIQUE NOT NULL,
    trainee_pk INTEGER NOT NULL REFERENCES trainees(id) ON DELETE CASCADE,
    attempt_pk INTEGER REFERENCES practice_attempts(id) ON DELETE SET NULL,
    assessment_pk INTEGER REFERENCES assessments(id) ON DELETE SET NULL,
    batch_pk INTEGER REFERENCES batches(id) ON DELETE SET NULL,
    task_pk INTEGER REFERENCES practical_tasks(id) ON DELETE SET NULL,
    filename TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    caption TEXT DEFAULT '',
    upload_date TEXT NOT NULL,
    uploaded_by TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_trainees_batch ON trainees(batch_pk);
CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance_records(attendance_date);
CREATE INDEX IF NOT EXISTS idx_attendance_batch_date ON attendance_records(batch_pk, attendance_date);
CREATE INDEX IF NOT EXISTS idx_attempts_trainee ON practice_attempts(trainee_pk);
CREATE INDEX IF NOT EXISTS idx_assessments_trainee ON assessments(trainee_pk);
CREATE INDEX IF NOT EXISTS idx_photos_trainee ON evidence_photos(trainee_pk);
CREATE INDEX IF NOT EXISTS idx_photos_attempt ON evidence_photos(attempt_pk);
"""


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    with db_transaction() as conn:
        conn.executescript(SCHEMA_SQL)
        _ensure_column(conn, "modules", "learn_hours", "REAL NOT NULL DEFAULT 0")
        _ensure_column(conn, "modules", "practise_hours", "REAL NOT NULL DEFAULT 0")
        _ensure_column(conn, "modules", "prove_hours", "REAL NOT NULL DEFAULT 0")
        _ensure_column(conn, "modules", "practical_activities_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "modules", "assessment_evidence_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "modules", "safety_restrictions", "TEXT DEFAULT ''")

        _ensure_column(conn, "lessons", "learning_outcomes", "TEXT DEFAULT ''")
        _ensure_column(conn, "lessons", "procedures_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "lessons", "examples", "TEXT DEFAULT ''")
        _ensure_column(conn, "lessons", "common_mistakes", "TEXT DEFAULT ''")
        _ensure_column(conn, "lessons", "summary", "TEXT DEFAULT ''")
        _ensure_column(conn, "lessons", "knowledge_checks_json", "TEXT NOT NULL DEFAULT '[]'")

        _ensure_column(conn, "practical_tasks", "module_pk", "INTEGER REFERENCES modules(id) ON DELETE SET NULL")
        _ensure_column(conn, "practical_tasks", "simulation_note", "TEXT DEFAULT ''")
        _ensure_column(conn, "practical_tasks", "evidence_remarks_guidance", "TEXT DEFAULT ''")
