"""
Email delivery failures are visible to the operator (ERROR log + email_failures row) while the user-facing
answer stays exactly the same (no hint whether the address exists or whether a message was sent).
"""
import logging
import smtplib

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.email_failure import EmailFailure
from app.services.email import EmailDeliveryError, SmtpEmailService, mask_emails_in_text
from helpers import new_email, register

REGISTER_MESSAGE_START = "Thanks! If this email address can be registered"


class FailingSmtp:
    """Stands in for smtplib.SMTP: the login is refused with a text that contains an address."""

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        raise smtplib.SMTPAuthenticationError(535, b"Authentication failed for noreply@salvexauction.in")

    def send_message(self, msg):  # pragma: no cover - never reached
        raise AssertionError("must not send after a failed login")


@pytest.fixture
def failing_smtp(monkeypatch):
    return _failing_smtp(monkeypatch)


@pytest.fixture
def failing_api(api, monkeypatch):
    """The API harness, with the real SMTP service (failing) instead of the capturing one."""
    _failing_smtp(monkeypatch)
    return api


def _failing_smtp(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USER", "noreply@salvexauction.in")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "not-the-real-password")
    monkeypatch.setattr("app.services.email.smtplib.SMTP", FailingSmtp)
    service = SmtpEmailService()
    monkeypatch.setattr("app.api.auth.get_email_service", lambda: service)
    return service


@pytest.fixture
def failures_in_test_transaction(failing_api, monkeypatch):
    """Failure rows are written on the test connection, so they are rolled back with everything else."""
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", failing_api.db)
    return failing_api


def test_addresses_in_error_text_are_masked():
    assert mask_emails_in_text("550 user john.doe@gmail.com unknown") == "550 user j***@gmail.com unknown"
    assert mask_emails_in_text("no address here") == "no address here"


async def test_failed_smtp_delivery_records_the_reason(failing_smtp):
    ok, message = await failing_smtp.send_verification_otp("someone@gmail.com", "123456", "Someone")
    assert ok is False and message == "Email delivery error: SMTPAuthenticationError"
    failure = failing_smtp.last_failure
    assert failure.error_class == "SMTPAuthenticationError"
    assert "n***@salvexauction.in" in failure.error_message
    assert "noreply@salvexauction.in" not in failure.error_message
    assert "123456" not in failure.error_message


async def test_send_test_email_raises_with_class_and_message(failing_smtp):
    with pytest.raises(EmailDeliveryError) as info:
        await failing_smtp.send_test_email("someone@gmail.com")
    assert info.value.error_class == "SMTPAuthenticationError"


async def test_register_answer_is_unchanged_but_failure_is_logged_and_stored(
        failures_in_test_transaction, caplog):
    api = failures_in_test_transaction
    email = new_email("smtpfail")
    with caplog.at_level(logging.ERROR, logger="salvex.email"):
        res = await register(api.client, email)
    assert res.status_code == 201
    assert res.json()["message"].startswith(REGISTER_MESSAGE_START)
    assert res.json()["success"] is True

    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("Email delivery failed")]
    assert len(lines) == 1
    line = lines[0]
    assert "purpose=register" in line and "recipient_domain=salvex-test.in" in line
    assert "smtp_host=smtp.example.test" in line and "smtp_port=587" in line
    assert "SMTPAuthenticationError" in line
    assert email not in line                                   # never the full address in the log
    assert "not-the-real-password" not in caplog.text          # never the password
    # the older search term still finds the failure
    assert any(r.getMessage().startswith("Email delivery to ") for r in caplog.records)

    async with api.db() as session:
        rows = (await session.execute(select(EmailFailure).where(EmailFailure.recipient_email == email))).scalars().all()
    assert len(rows) == 1
    assert rows[0].purpose == "register" and rows[0].error_class == "SMTPAuthenticationError"


async def test_forgot_password_failure_is_recorded_with_reset_purpose(failures_in_test_transaction):
    api = failures_in_test_transaction
    email = new_email("resetfail")
    await register(api.client, email)
    res = await api.client.post("/api/auth/forgot-password", json={"email": email})
    assert res.status_code == 200
    async with api.db() as session:
        purposes = sorted((await session.execute(
            select(EmailFailure.purpose).where(EmailFailure.recipient_email == email))).scalars().all())
    assert purposes == ["register", "reset"]


async def test_successful_delivery_records_nothing(api):
    email = new_email("ok")
    res = await register(api.client, email)
    assert res.status_code == 201
    async with api.db() as session:
        rows = (await session.execute(select(EmailFailure).where(EmailFailure.recipient_email == email))).scalars().all()
    assert rows == []


# ------------------------------------------------------------------ T2: python -m app.cli smtp-test
def test_smtp_test_command_reports_the_exact_failure_and_never_the_password(monkeypatch, capsys):
    from app import cli

    _failing_smtp(monkeypatch)
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "info@salvexauction.in")
    monkeypatch.setattr("app.services.email.smtplib.SMTP_SSL", FailingSmtp)
    code = cli.main(["smtp-test", "--to", "someone@gmail.com"])
    out = capsys.readouterr().out
    assert code == 1
    assert "SMTP_HOST:       smtp.example.test" in out and "SMTP_PORT:       465" in out
    assert "SMTP_USER:       noreply@salvexauction.in" in out and "SMTP_FROM_EMAIL: info@salvexauction.in" in out
    assert "SMTP_FROM_EMAIL differs from SMTP_USER" in out
    assert "port 465 is often blocked" in out
    assert "FAILED: SMTPAuthenticationError:" in out
    assert "not-the-real-password" not in out


def test_smtp_test_command_success(monkeypatch, capsys):
    from app import cli

    sent = []

    class OkSmtp(FailingSmtp):
        def login(self, user, password):
            pass

        def send_message(self, msg):
            sent.append(msg["To"])

    _failing_smtp(monkeypatch)
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "noreply@salvexauction.in")
    monkeypatch.setattr("app.services.email.smtplib.SMTP", OkSmtp)
    code = cli.main(["smtp-test", "--to", "someone@gmail.com"])
    out = capsys.readouterr().out
    assert code == 0 and sent == ["someone@gmail.com"]
    assert out.strip().splitlines()[-1].startswith("OK:")
    assert "WARNING: SMTP_FROM_EMAIL" not in out and "port 465" not in out
