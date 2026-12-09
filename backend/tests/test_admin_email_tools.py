"""
Admin tools for users stuck without a sign-up code: mark verified, resend code, SMTP test, failure list.
(401/403 for these routes is covered by the deny-by-default sweep in test_admin_foundation.py.)
"""
import smtplib

from sqlalchemy import select

from app.core.config import settings
from app.models.audit_log import AuditLog
from app.models.email_failure import EmailFailure
from helpers import login, new_email, register, register_and_verify
from test_admin_foundation import bearer_headers, load_user, make_admin


async def _actions(api, action: str):
    async with api.db() as db:
        return (await db.execute(select(AuditLog).where(AuditLog.action == action))).scalars().all()


async def test_mark_email_verified_lets_the_user_sign_in_and_is_audited(api):
    _, headers = await make_admin(api)
    email = new_email("stuck")
    await register(api.client, email)
    assert (await login(api.client, email)).status_code == 403          # not verified yet
    user = await load_user(api, email)

    res = await api.client.post(f"/api/admin/users/{user.id}/verify-email", headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["is_email_verified"] is True
    assert any(a.target_id == str(user.id) for a in await _actions(api, "user.verify_email"))
    api.client.cookies.clear()
    assert (await login(api.client, email)).status_code == 200

    again = await api.client.post(f"/api/admin/users/{user.id}/verify-email", headers=headers)
    assert again.status_code == 409 and again.json()["code"] == "already_verified"


async def test_resend_code_sends_a_fresh_working_code(api, monkeypatch):
    monkeypatch.setattr("app.services.email.get_email_service", lambda: api.mail)
    _, headers = await make_admin(api)
    email = new_email("resend")
    await register(api.client, email)
    first = api.mail.last_otp("verification", email)
    user = await load_user(api, email)

    res = await api.client.post(f"/api/admin/users/{user.id}/resend-code", headers=headers)
    assert res.status_code == 200, res.text
    fresh = api.mail.last_otp("verification", email)
    assert len(api.mail.of_type("verification", email)) == 2
    assert any(a.target_id == str(user.id) for a in await _actions(api, "user.resend_code"))

    api.client.cookies.clear()
    if fresh != first:   # the older code no longer works
        assert (await api.client.post("/api/auth/verify-email", json={"email": email, "otp": first})).status_code == 400
    assert (await api.client.post("/api/auth/verify-email", json={"email": email, "otp": fresh})).status_code == 200


async def test_resend_code_for_a_verified_user_is_409(api):
    _, headers = await make_admin(api)
    email = new_email("done")
    await register_and_verify(api, email)
    user = await load_user(api, email)
    res = await api.client.post(f"/api/admin/users/{user.id}/resend-code", headers=headers)
    assert res.status_code == 409 and res.json()["code"] == "already_verified"


async def test_unknown_user_is_404(api):
    import uuid
    _, headers = await make_admin(api)
    for action in ("verify-email", "resend-code"):
        res = await api.client.post(f"/api/admin/users/{uuid.uuid4()}/{action}", headers=headers)
        assert res.status_code == 404


async def test_email_test_reports_failure_details_without_the_password(api, monkeypatch):
    class RefusingSmtp:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *e): return False
        def starttls(self, context=None): pass
        def login(self, u, p): raise smtplib.SMTPAuthenticationError(535, b"bad credentials")

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(settings, "SMTP_USER", "noreply@salvexauction.in")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "not-the-real-password")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "info@salvexauction.in")
    monkeypatch.setattr("app.services.email.smtplib.SMTP_SSL", RefusingSmtp)
    _, headers = await make_admin(api)

    res = await api.client.post("/api/admin/email/test", headers=headers, json={"to": "owner@gmail.com"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ok"] is False and body["error_class"] == "SMTPAuthenticationError"
    assert body["smtp_host"] == "smtp.example.test" and body["smtp_port"] == 465
    assert any("465" in w for w in body["warnings"]) and any("SMTP_FROM_EMAIL" in w for w in body["warnings"])
    assert "not-the-real-password" not in res.text
    entries = await _actions(api, "email.test")
    assert entries and entries[-1].details["ok"] is False

    bad = await api.client.post("/api/admin/email/test", headers=headers, json={"to": "not-an-address"})
    assert bad.status_code == 422


async def test_failure_list_shows_newest_first(api):
    _, headers = await make_admin(api)
    marker = new_email("listed")
    async with api.db() as db:
        db.add(EmailFailure(purpose="register", recipient_email=marker, error_class="TimeoutError",
                            error_message="timed out"))
        await db.commit()
    res = await api.client.get("/api/admin/email/failures", headers=headers)
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    assert items and items[0]["recipient_email"] == marker and items[0]["error_class"] == "TimeoutError"
