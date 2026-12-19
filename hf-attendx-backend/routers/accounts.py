from fastapi import APIRouter, Depends, HTTPException
from firebase_admin import auth
from pydantic import BaseModel
import logging

from core.config import settings
from core.security import require_admin, signed_in
from services.accounts import APPROVED, TEACHER, list_accounts, set_standing

router = APIRouter(tags=["Accounts"])
logger = logging.getLogger(__name__)


class Standing(BaseModel):
    status: str = APPROVED
    role: str = TEACHER


@router.get("/auth/me")
def who_am_i(account: dict = Depends(signed_in)):
    """The caller's own account: role, and whether it is approved yet."""
    return {**account, "approvalRequired": settings.REQUIRE_APPROVAL}


@router.get("/accounts")
def all_accounts(admin: dict = Depends(require_admin)):
    accounts = list_accounts()
    return {
        "accounts": accounts,
        "total": len(accounts),
        "waiting": len([a for a in accounts if a["status"] == "pending"]),
        "approvalRequired": settings.REQUIRE_APPROVAL,
    }


@router.put("/accounts/{uid}")
def change_account(uid: str, standing: Standing, admin: dict = Depends(require_admin)):
    """Approve, block, or change the role of an account."""
    try:
        account = set_standing(uid, standing.status, standing.role, by_uid=admin["uid"])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except auth.UserNotFoundError:
        raise HTTPException(status_code=404, detail="No such account")
    logger.info("Account %s set to %s/%s by %s", uid, standing.status, standing.role, admin["uid"])
    return {"status": "success", "account": account}
