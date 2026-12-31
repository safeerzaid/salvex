"""
Routes for the signed-in user's own profile. Only the fields in `UpdateProfileRequest` can be changed;
role, account status, KYC status and email are never editable here.
"""
import logging

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import _clear_auth_cookie
from app.api.deps import AuthContext, get_auth_context, require_csrf
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.schemas.auth import GenericMessageResponse, UserResponse
from app.schemas.users import DeleteAccountRequest, UpdateProfileRequest
from app.services.account_deletion import delete_own_account
from app.services.storage import PrivateStorage, get_private_storage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, summary="The signed-in user's profile")
async def get_my_profile(request: Request, ctx: AuthContext = Depends(get_auth_context)):
    enforce_rate_limit("session", request)
    return UserResponse.model_validate(ctx.user)


@router.patch("/me", response_model=UserResponse, summary="Update your own name, mobile or organization")
async def update_my_profile(
    request: Request,
    body: UpdateProfileRequest,
    ctx: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    enforce_rate_limit("session", request)
    user = ctx.user
    old_mobile = user.mobile
    for field in body.model_fields_set:          # only the fields the caller actually sent
        setattr(user, field, getattr(body, field))
    if user.mobile != old_mobile:
        user.is_mobile_verified = False          # a new number is confirmed again with an SMS code
    await db.commit()
    return UserResponse.model_validate(user)


@router.post("/me/delete", response_model=GenericMessageResponse,
             summary="Delete your own account (confirm with your password)")
async def delete_my_account(
    request: Request,
    response: Response,
    body: DeleteAccountRequest,
    ctx: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
    storage: PrivateStorage = Depends(get_private_storage),
):
    # Same limits as signing in: the password is checked here.
    enforce_rate_limit("login", request, ctx.user.email)
    keys = await delete_own_account(db, ctx.user, body.password)
    await db.commit()
    for key in keys:                      # only after the commit: never lose files of an account that still exists
        try:
            storage.delete(key)
        except Exception:                 # a missing file must not undo a finished deletion
            logger.warning("Could not delete a KYC file of a deleted account")
    _clear_auth_cookie(response)
    return GenericMessageResponse(message="Your account has been deleted.")
