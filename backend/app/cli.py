"""
Operator commands. Run from the backend folder with the project's virtual environment:

    python -m app.cli create-admin --email boss@example.com --name "Boss Name"
    python -m app.cli create-admin --email existing@example.com --promote-existing
    python -m app.cli dev-last-code someone@example.com        (development/test only)
    python -m app.cli smtp-test --to someone@example.com        (sends one test email over SMTP)

The administrator password is typed at a hidden prompt and is never printed, logged or passed on
the command line. These commands use whichever database DATABASE_URL points at, so check
that first. They never run automatically.
"""
import argparse
import asyncio
import getpass
import sys

from app.core.config import settings


async def _create_admin(args: argparse.Namespace) -> int:
    from app.db.session import AsyncSessionLocal, engine
    from app.services.admin_provisioning import AdminProvisioningError, provision_admin

    password = None
    if not args.promote_existing:
        password = getpass.getpass("New administrator password (hidden): ")
        if password != getpass.getpass("Repeat the password: "):
            print("The passwords do not match. Nothing was changed.")
            return 1

    print(f"Environment: {settings.APP_ENV}")
    typed = input(f"Type the email address again ({args.email}) to confirm: ").strip().lower()
    if typed != args.email.strip().lower():
        print("Confirmation did not match. Nothing was changed.")
        return 1

    try:
        async with AsyncSessionLocal() as session:
            user = await provision_admin(
                session,
                email=args.email,
                name=args.name or "",
                password=password,
                promote_existing=args.promote_existing,
            )
            await session.commit()
            print(f"Done: {user.email} is now an administrator.")
        return 0
    except AdminProvisioningError as exc:
        print(f"Not done: {exc}")
        return 1
    finally:
        await engine.dispose()


def _dev_last_code(args: argparse.Namespace) -> int:
    from app.services.email import read_dev_outbox

    try:
        wanted = args.email.strip().lower()
        if "@" in wanted:
            messages = [m for m in read_dev_outbox() if m["to"].lower() == wanted]
        else:  # a mobile number: compare digits only, so "+91 98765 43210" and "9876543210" both match
            digits = "".join(c for c in wanted if c.isdigit())[-10:]
            messages = [m for m in read_dev_outbox()
                        if m.get("channel") == "sms" and "".join(c for c in m["to"] if c.isdigit()).endswith(digits)]
    except RuntimeError as exc:
        print(exc)
        return 1
    if not messages:
        print("No message found for that address in the developer outbox.")
        return 1
    last = messages[-1]
    print(f"{last['time']}  {last['subject']}\n\n{last['text']}")
    return 0


def _smtp_test(args: argparse.Namespace) -> int:
    """Send one test email with the app's own SMTP settings and send code; report the exact failure."""
    from app.services.email import EmailDeliveryError, SmtpEmailService

    print(f"Environment:     {settings.APP_ENV}")
    print(f"EMAIL_PROVIDER:  {settings.EMAIL_PROVIDER}")
    print(f"SMTP_HOST:       {settings.SMTP_HOST or '(empty)'}")
    print(f"SMTP_PORT:       {settings.SMTP_PORT}")
    print(f"SMTP_USER:       {settings.SMTP_USER or '(empty)'}")
    print(f"SMTP_FROM_EMAIL: {settings.SMTP_FROM_EMAIL or '(empty)'}")
    print(f"SMTP_PASSWORD:   {'(set)' if settings.SMTP_PASSWORD else '(empty)'}")   # never the value
    print(f"Sending to:      {args.to}")
    if settings.EMAIL_PROVIDER != "smtp":
        print("WARNING: EMAIL_PROVIDER is not 'smtp', so the app itself does not send email over SMTP.")
    if settings.SMTP_USER and settings.SMTP_FROM_EMAIL.strip().lower() != settings.SMTP_USER.strip().lower():
        print("WARNING: SMTP_FROM_EMAIL differs from SMTP_USER. Many providers (Zoho, Gmail) refuse to send "
              "from an address the login does not own.")
    if settings.SMTP_PORT == 465:
        print("WARNING: port 465 is often blocked for outgoing mail on Hetzner servers; "
              "use 587 (STARTTLS) if this test times out.")

    try:
        asyncio.run(SmtpEmailService().send_test_email(args.to))
    except EmailDeliveryError as exc:
        print(f"FAILED: {exc.error_class}: {exc.error_message}")
        return 1
    print("OK: the test email was accepted by the SMTP server. Check the inbox (and the spam folder).")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    admin = sub.add_parser("create-admin", help="Create (or explicitly promote) an administrator")
    admin.add_argument("--email", required=True)
    admin.add_argument("--name", default="")
    admin.add_argument("--promote-existing", action="store_true", help="Promote an existing verified user instead of creating one")

    code = sub.add_parser("dev-last-code", help="Show the newest developer-outbox email (or SMS) for an address or mobile")
    code.add_argument("email", help="email address, or mobile number for the SMS code")

    smtp = sub.add_parser("smtp-test", help="Send one test email with the configured SMTP settings")
    smtp.add_argument("--to", required=True, help="address that should receive the test email")

    args = parser.parse_args(argv)
    if args.command == "create-admin":
        return asyncio.run(_create_admin(args))
    if args.command == "smtp-test":
        return _smtp_test(args)
    return _dev_last_code(args)


if __name__ == "__main__":
    sys.exit(main())
