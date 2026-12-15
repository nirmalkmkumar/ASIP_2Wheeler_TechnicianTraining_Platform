import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from http import cookies
from typing import Any, Optional

from config import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_ADMIN_NAME,
    DEFAULT_ADMIN_PASSWORD,
    SESSION_COOKIE_NAME,
    SESSION_DURATION_HOURS,
    get_secret_key,
)
from db import db_transaction, get_connection, utc_now_iso


PBKDF2_ITERATIONS = 200_000


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    if not salt:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return dk.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    computed_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(computed_hash, stored_hash)


def hash_session_token(raw_token: str) -> str:
    secret = get_secret_key()
    return hmac.new(secret, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def ensure_default_admin() -> None:
    with db_transaction() as conn:
        row = conn.execute("SELECT id FROM administrators LIMIT 1").fetchone()
        if row is not None:
            return
        pw_hash, salt = hash_password(DEFAULT_ADMIN_PASSWORD)
        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO administrators (
                admin_code, email, full_name, password_hash, password_salt,
                is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                "ADM-001",
                DEFAULT_ADMIN_EMAIL.lower().strip(),
                DEFAULT_ADMIN_NAME,
                pw_hash,
                salt,
                now,
                now,
            ),
        )


def authenticate_admin(email: str, password: str, user_agent: str = "") -> Optional[dict[str, Any]]:
    normalized_email = (email or "").lower().strip()
    if not normalized_email or not password:
        return None

    conn = get_connection()
    try:
        admin = conn.execute(
            """
            SELECT id, admin_code, email, full_name, password_hash, password_salt, is_active
            FROM administrators
            WHERE lower(email) = ?
            """,
            (normalized_email,),
        ).fetchone()
        if not admin or not admin["is_active"]:
            return None
        if not verify_password(password, admin["password_hash"], admin["password_salt"]):
            return None

        raw_token = secrets.token_urlsafe(32)
        token_hash = hash_session_token(raw_token)
        now_dt = datetime.now(timezone.utc)
        expires_dt = now_dt + timedelta(hours=SESSION_DURATION_HOURS)

        with db_transaction() as tx:
            tx.execute(
                "DELETE FROM sessions WHERE expires_at <= ?",
                (now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),),
            )
            tx.execute(
                """
                INSERT INTO sessions (token_hash, admin_id, expires_at, created_at, user_agent)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    token_hash,
                    admin["id"],
                    expires_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    user_agent[:250],
                ),
            )

        return {
            "token": raw_token,
            "expires_at": expires_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "admin": {
                "id": admin["id"],
                "admin_code": admin["admin_code"],
                "email": admin["email"],
                "full_name": admin["full_name"],
            },
        }
    finally:
        conn.close()


def extract_session_token(cookie_header: str, auth_header: str = "") -> Optional[str]:
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    if cookie_header:
        c = cookies.SimpleCookie()
        try:
            c.load(cookie_header)
        except Exception:
            return None
        if SESSION_COOKIE_NAME in c:
            return c[SESSION_COOKIE_NAME].value
    return None


def get_admin_by_token(raw_token: Optional[str]) -> Optional[dict[str, Any]]:
    if not raw_token:
        return None
    token_hash = hash_session_token(raw_token)
    now_iso = utc_now_iso()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT a.id, a.admin_code, a.email, a.full_name, a.is_active, s.expires_at
            FROM sessions s
            JOIN administrators a ON a.id = s.admin_id
            WHERE s.token_hash = ? AND s.expires_at > ? AND a.is_active = 1
            """,
            (token_hash, now_iso),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "admin_code": row["admin_code"],
            "email": row["email"],
            "full_name": row["full_name"],
            "expires_at": row["expires_at"],
        }
    finally:
        conn.close()


def revoke_session(raw_token: Optional[str]) -> None:
    if not raw_token:
        return
    token_hash = hash_session_token(raw_token)
    with db_transaction() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def change_admin_password(
    admin_id: int, current_password: str, new_password: str, full_name: Optional[str] = None
) -> tuple[bool, str]:
    if not new_password or len(new_password) < 8:
        return False, "New password must be at least 8 characters long."

    conn = get_connection()
    try:
        admin = conn.execute(
            "SELECT id, password_hash, password_salt FROM administrators WHERE id = ?",
            (admin_id,),
        ).fetchone()
        if not admin:
            return False, "Administrator account not found."
        if not verify_password(current_password, admin["password_hash"], admin["password_salt"]):
            return False, "Current password is incorrect."
    finally:
        conn.close()

    pw_hash, salt = hash_password(new_password)
    now = utc_now_iso()
    with db_transaction() as tx:
        if full_name and full_name.strip():
            tx.execute(
                """
                UPDATE administrators
                SET password_hash = ?, password_salt = ?, full_name = ?, updated_at = ?
                WHERE id = ?
                """,
                (pw_hash, salt, full_name.strip(), now, admin_id),
            )
        else:
            tx.execute(
                """
                UPDATE administrators
                SET password_hash = ?, password_salt = ?, updated_at = ?
                WHERE id = ?
                """,
                (pw_hash, salt, now, admin_id),
            )
    return True, "Administrator credentials updated."
