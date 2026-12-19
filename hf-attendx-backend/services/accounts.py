"""Accounts: who may use the system, and as what.

The standing of an account (its role and whether it is approved) is kept in the
Firebase Auth record itself, as custom claims. Only this backend can write
those, whatever the database rules are, so a visitor cannot approve themselves.

    no claims            -> a new account. With REQUIRE_APPROVAL it waits for an
                            admin; without it (a demo) it is let in as a teacher
    status: approved     -> may use the system, as `role` (teacher or admin)
    status: blocked      -> switched off by an admin

The first admin comes from ADMIN_EMAILS. When that is not set and nobody is an
admin yet, the oldest account of the project (the person who set it up) becomes
the admin, so the system can never be left without one.
"""

import logging
import threading
import time
from typing import Optional

from firebase_admin import auth

from config.firebase_admin import initialize_firebase
from core.config import settings

logger = logging.getLogger(__name__)

ADMIN = "admin"
TEACHER = "teacher"
ROLES = {ADMIN, TEACHER}

PENDING = "pending"
APPROVED = "approved"
BLOCKED = "blocked"
STATUSES = {PENDING, APPROVED, BLOCKED}

_TTL_SECONDS = 60
_cache: dict = {}
_lock = threading.Lock()
_an_admin_exists = False


def _listed_admin(record) -> bool:
    """True for an address in ADMIN_EMAILS that its owner has proven is theirs."""
    email = (record.email or "").strip().lower()
    return bool(email) and bool(record.email_verified) and email in settings.ADMIN_EMAILS


def _standing(record) -> dict:
    claims = record.custom_claims or {}
    status = claims.get("status")
    role = claims.get("role")
    reviewed = status in STATUSES and status != PENDING
    if not reviewed and not settings.REQUIRE_APPROVAL:
        # A demo: a new account is let in as a teacher without waiting.
        return {"role": TEACHER, "status": APPROVED, "reviewed": False}
    return {
        "role": role if role in ROLES else TEACHER,
        "status": status if reviewed else PENDING,
        "reviewed": reviewed,
    }


def _describe(record) -> dict:
    standing = _standing(record)
    created = getattr(record.user_metadata, "creation_timestamp", None)
    last_seen = getattr(record.user_metadata, "last_sign_in_timestamp", None)
    return {
        "uid": record.uid,
        "email": record.email or "",
        "name": record.display_name or "",
        "photo": record.photo_url or "",
        "emailVerified": bool(record.email_verified),
        "signsInWith": sorted({p.provider_id for p in (record.provider_data or [])}),
        "createdAt": created,
        "lastSeenAt": last_seen,
        "listedAdmin": _listed_admin(record),
        **standing,
    }


def _write(uid: str, role: str, status: str) -> None:
    claims = dict(auth.get_user(uid).custom_claims or {})
    if status == PENDING:
        claims.pop("role", None)
        claims.pop("status", None)
    else:
        claims["role"] = role
        claims["status"] = status
    auth.set_custom_user_claims(uid, claims or None)
    forget(uid)


def _is_first_owner(uid: str) -> bool:
    """With no admin anywhere, the oldest account of the project is its owner."""
    global _an_admin_exists
    if settings.ADMIN_EMAILS or _an_admin_exists:
        return False
    oldest_uid = None
    oldest_time = None
    for record in auth.list_users().iterate_all():
        standing = _standing(record)
        if standing["role"] == ADMIN and standing["status"] == APPROVED:
            _an_admin_exists = True
            return False
        created = getattr(record.user_metadata, "creation_timestamp", None) or 0
        if oldest_time is None or created < oldest_time:
            oldest_time, oldest_uid = created, record.uid
    return oldest_uid == uid


def forget(uid: Optional[str] = None) -> None:
    with _lock:
        if uid is None:
            _cache.clear()
        else:
            _cache.pop(uid, None)


def account_of(uid: str) -> dict:
    """The account behind a verified sign-in, with its role and status."""
    global _an_admin_exists
    now = time.time()
    with _lock:
        kept = _cache.get(uid)
        if kept and now - kept[0] < _TTL_SECONDS:
            return kept[1]

    initialize_firebase()
    record = auth.get_user(uid)
    if record.disabled:
        account = {**_describe(record), "status": BLOCKED}
    else:
        standing = _standing(record)
        is_admin = standing["role"] == ADMIN and standing["status"] == APPROVED
        if not is_admin and _listed_admin(record):
            _write(uid, ADMIN, APPROVED)
            record = auth.get_user(uid)
            logger.info("Admin from ADMIN_EMAILS: %s", record.uid)
        elif not standing["reviewed"] and _is_first_owner(uid):
            _write(uid, ADMIN, APPROVED)
            record = auth.get_user(uid)
            logger.info("First owner became admin: %s", record.uid)
        account = _describe(record)

    if account["role"] == ADMIN and account["status"] == APPROVED:
        _an_admin_exists = True
    with _lock:
        _cache[uid] = (now, account)
    return account


def list_accounts() -> list:
    initialize_firebase()
    order = {PENDING: 0, APPROVED: 1, BLOCKED: 2}
    accounts = [
        {**_describe(record), **({"status": BLOCKED} if record.disabled else {})}
        for record in auth.list_users().iterate_all()
    ]
    accounts.sort(key=lambda a: (order.get(a["status"], 3), -(a["createdAt"] or 0)))
    return accounts


def set_standing(uid: str, status: str, role: str, by_uid: str) -> dict:
    """An admin approves, blocks or changes the role of another account."""
    if status not in STATUSES:
        raise ValueError("Unknown status")
    if role not in ROLES:
        raise ValueError("Unknown role")
    if uid == by_uid:
        raise PermissionError("You cannot change your own account")
    initialize_firebase()
    record = auth.get_user(uid)
    if _listed_admin(record) and not (status == APPROVED and role == ADMIN):
        raise PermissionError("This admin is set in ADMIN_EMAILS; change it there")
    _write(uid, role, status)
    if status != APPROVED:
        # Signed-in sessions of this account stop being accepted for new sign-ins.
        auth.revoke_refresh_tokens(uid)
    return _describe(auth.get_user(uid))
