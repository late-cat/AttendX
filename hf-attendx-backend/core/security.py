"""Who is calling.

Every request to the data carries the caller's Firebase sign-in in the
`Authorization: Bearer <ID token>` header. The token is checked with Firebase,
and the account behind it must be approved by an admin before it can read or
change anything.
"""

import logging

from fastapi import Depends, HTTPException, Request, status
from firebase_admin import auth

from config.firebase_admin import initialize_firebase
from services.accounts import ADMIN, APPROVED, BLOCKED, account_of

logger = logging.getLogger(__name__)


def _bearer(request: Request) -> str:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token.strip()


def signed_in(request: Request) -> dict:
    """Anyone with a valid sign-in, approved or not."""
    token = _bearer(request)
    try:
        initialize_firebase()
        decoded = auth.verify_id_token(token)
    except auth.CertificateFetchError:
        raise HTTPException(status_code=503, detail="Sign-in check is unavailable, try again")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your sign-in has expired. Sign in again",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return account_of(decoded["uid"])
    except auth.UserNotFoundError:
        raise HTTPException(status_code=401, detail="This account no longer exists")
    except Exception as error:
        logger.error("Could not read the account: %s", error)
        raise HTTPException(status_code=503, detail="Could not check the account, try again")


def require_user(account: dict = Depends(signed_in)) -> dict:
    """An account an admin has approved."""
    if account["status"] == BLOCKED:
        raise HTTPException(status_code=403, detail="This account has been switched off")
    if account["status"] != APPROVED:
        raise HTTPException(status_code=403, detail="This account is waiting for approval")
    return account


def require_admin(account: dict = Depends(require_user)) -> dict:
    if account["role"] != ADMIN:
        raise HTTPException(status_code=403, detail="Only an admin can do this")
    return account
