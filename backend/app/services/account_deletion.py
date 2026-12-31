"""
A user deleting their own account (required by Google Play and the App Store for apps with sign-up).

What happens:
- The account is closed for good: it can no longer sign in, and every session ends.
- Personal details are removed: name, email, mobile and organization are replaced, the password is
  replaced with a random one, KYC documents are withdrawn and their files deleted, the Aadhaar digits
  and hash are cleared, notifications are deleted, and the contact details on spare-part requests are
  cleared.
- Bids, won auctions, orders and payments stay (the company needs them for its accounts), but they now
  point to an account without a name, email or phone.

It is refused while the person still has business open with the company: an unpaid or unconfirmed
order, the highest bid in an auction that has not closed, or (sellers) a vehicle in such an auction.
Administrators cannot delete their own account this way.

The caller commits, then deletes the returned KYC files (files are removed only once the database
change is saved, so a failed commit never loses documents of a live account).
"""
import secrets
from datetime import datetime, timezone

from sqlalchemy import delete, exists, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.errors import ApiError
from app.core.security import hash_password, verify_password
from app.models.auction import Auction
from app.models.kyc import KycDocument, KycSubmission
from app.models.notification import Notification
from app.models.order import OPEN_ORDER_STATUSES, Order
from app.models.spare_part import PartRequest
from app.models.user import AuthToken, User
from app.models.vehicle import Vehicle
from app.services.user_management import revoke_sessions

DELETED_NAME = "Deleted user"
OPEN_AUCTION_STATUSES = ("scheduled", "paused")


def deleted_email(user: User) -> str:
    # A real-looking domain the company owns, so every email check still accepts it, and unique per account.
    return f"deleted-{user.id.hex}@deleted.salvexauction.in"


async def _refusal(db: AsyncSession, user: User) -> ApiError | None:
    open_order = (await db.execute(select(exists().where(
        Order.buyer_id == user.id, Order.status.in_(OPEN_ORDER_STATUSES))))).scalar()
    if open_order:
        return ApiError(409, "You have a won auction that is not settled yet. Please complete it with our "
                             "team first, then delete your account.", "open_order")
    leading = (await db.execute(select(exists().where(
        Auction.status.in_(OPEN_AUCTION_STATUSES),
        or_(Auction.current_winner_id == user.id, Auction.current_winner_without_rc_id == user.id),
    )))).scalar()
    if leading:
        return ApiError(409, "You have the highest bid in an auction that has not ended. You can delete your "
                             "account after it ends.", "leading_bid")
    selling = (await db.execute(select(exists().where(
        Auction.status.in_(OPEN_AUCTION_STATUSES), Auction.vehicle_id == Vehicle.id, Vehicle.owner_id == user.id,
    )))).scalar()
    if selling:
        return ApiError(409, "One of your vehicles is in an auction that has not ended. You can delete your "
                             "account after it ends.", "vehicle_in_auction")
    return None


async def delete_own_account(db: AsyncSession, user: User, password: str) -> list[str]:
    """Close and anonymise `user`. Returns the storage keys of KYC files to delete after the commit."""
    # Lock the row and read it fresh, so two requests (two devices) cannot both run this.
    user = (await db.execute(
        select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True)
    )).scalar_one()
    if not user.is_active:
        raise ApiError(403, "This account is no longer active.", "account_inactive")
    if user.role == "admin":
        raise ApiError(403, "Administrator accounts cannot be deleted here. Ask another administrator.",
                       "admin_cannot_delete")
    if not verify_password(password, user.password_hash):
        raise ApiError(400, "The password is not correct.", "wrong_password")
    refusal = await _refusal(db, user)
    if refusal is not None:
        raise refusal

    now = datetime.now(timezone.utc)
    docs = (await db.execute(
        select(KycDocument).where(KycDocument.user_id == user.id, KycDocument.withdrawn_at.is_(None))
    )).scalars().all()
    keys = [doc.storage_key for doc in docs]
    for doc in docs:
        doc.withdrawn_at = now
    await db.execute(update(KycSubmission).where(KycSubmission.user_id == user.id)
                     .values(aadhaar_last4=None, aadhaar_hash=None))
    await db.execute(delete(Notification).where(Notification.user_id == user.id))
    await db.execute(update(PartRequest).where(PartRequest.user_id == user.id)
                     .values(contact_name="", contact_phone=""))
    await db.execute(delete(AuthToken).where(AuthToken.user_id == user.id))
    await revoke_sessions(db, user.id, "account_deleted")

    user.name = DELETED_NAME
    user.email = deleted_email(user)
    user.mobile = ""
    user.organization = ""
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    user.is_active = False
    user.is_email_verified = False
    user.is_mobile_verified = False
    user.suspended_at = now
    user.suspension_reason = "Account deleted by the user"

    await record_audit(db, actor=user, action="user.delete_self", target_type="user", target_id=user.id,
                       details={"kyc_files_deleted": len(keys)})
    return keys
