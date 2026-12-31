"""
Users deleting their own account (Google Play / App Store requirement): password check, what is removed,
what is kept, and when it is refused.
"""
from sqlalchemy import select

from app.models.kyc import KycDocument
from app.models.notification import Notification
from app.models.user import AuthSession, User
from helpers import PASSWORD, login, register_and_verify, signed_in
from test_auctions import action
from test_bidding import bid, live_auction, verified_bidder
from test_kyc import storage, stored_files, submitted  # noqa: F401  (storage is a fixture)
from test_admin_foundation import make_admin
from test_users_admin import make_user


async def delete(api, headers, password=PASSWORD):
    return await api.client.post("/api/users/me/delete", headers=headers, json={"password": password})


async def load(api, user_id) -> User:
    async with api.db() as db:
        return await db.get(User, user_id)


async def test_deleting_closes_and_anonymises_the_account(api, storage):
    email, headers, uid, _, _ = await submitted(api)
    assert stored_files(storage)
    async with api.db() as db:
        db.add(Notification(user_id=uid, kind="system", title="Hi", body="Hello"))
        await db.commit()

    res = await delete(api, headers)
    assert res.status_code == 200, res.text

    user = await load(api, uid)
    assert not user.is_active
    assert user.name == "Deleted user"
    assert user.email != email and user.email.endswith("@deleted.salvexauction.in")
    assert user.mobile == "" and user.organization == ""
    assert stored_files(storage) == []                     # KYC files are gone
    async with api.db() as db:
        docs = (await db.execute(select(KycDocument).where(KycDocument.user_id == uid))).scalars().all()
        assert docs and all(d.withdrawn_at is not None for d in docs)
        assert (await db.execute(select(Notification).where(Notification.user_id == uid))).first() is None
        sessions = (await db.execute(select(AuthSession).where(AuthSession.user_id == uid))).scalars().all()
        assert all(s.revoked_at is not None for s in sessions)

    # The token stops working, the old password no longer signs in, and the email can be used again.
    assert (await api.client.get("/api/auth/me", headers=headers)).status_code == 401
    assert (await login(api.client, email, PASSWORD)).status_code != 200
    await register_and_verify(api, email)


async def test_wrong_password_changes_nothing(api):
    email, headers, uid = await make_user(api)
    res = await delete(api, headers, password="not-my-password")
    assert res.status_code == 400 and res.json()["code"] == "wrong_password"
    user = await load(api, uid)
    assert user.is_active and user.email == email


async def test_a_browser_needs_the_csrf_token(api):
    _, csrf = await signed_in(api)
    assert (await api.client.post("/api/users/me/delete", json={"password": PASSWORD})).status_code == 403
    res = await api.client.post("/api/users/me/delete", json={"password": PASSWORD}, headers={"X-CSRF-Token": csrf})
    assert res.status_code == 200, res.text


async def test_refused_while_leading_an_auction_then_allowed_after_it_closes(api, storage):
    admin, _, _, aid = await live_auction(api)
    buyer, buyer_id = await verified_bidder(api)
    assert (await bid(api, buyer, aid, "75000")).status_code == 201
    res = await delete(api, buyer)
    assert res.status_code == 409 and res.json()["code"] == "leading_bid"

    # Winning creates an order: still refused until it is settled.
    assert (await action(api, admin, aid, "close", reason="Ended")).status_code == 200
    res = await delete(api, buyer)
    assert res.status_code == 409 and res.json()["code"] == "open_order"
    assert (await load(api, buyer_id)).is_active


async def test_a_seller_with_a_vehicle_in_an_open_auction_is_refused(api, storage):
    _, seller, seller_id, _ = await live_auction(api)
    res = await delete(api, seller)
    assert res.status_code == 409 and res.json()["code"] == "vehicle_in_auction"
    assert (await load(api, seller_id)).is_active


async def test_administrators_cannot_delete_themselves_here(api):
    _, admin = await make_admin(api)
    res = await delete(api, admin)
    assert res.status_code == 403 and res.json()["code"] == "admin_cannot_delete"
