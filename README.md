# React + Vite

This template provides a minimal setup to get React working in Vite with HMR and some Oxlint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend using TypeScript with type-aware lint rules enabled. Check out the [TS template](https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts) for information on how to integrate TypeScript and Oxlint's TypeScript related rules in your project.
"# beta-salvex" 

## Operations: testing outgoing email (SMTP)

Sign-up codes, resent codes and password resets are sent by email in the background, so a broken SMTP
setup is invisible to users. To check it, open a terminal in the **backend** container (Coolify:
`salvex-api` → Terminal) and run:

```bash
python -m app.cli smtp-test --to you@example.com
```

It uses exactly the settings and send code of the app (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`,
`SMTP_PASSWORD`, `SMTP_FROM_EMAIL`), prints which host/port/user/from it uses (never the password), and
ends with `OK: ...` or `FAILED: <ExceptionClass>: <message>`. It warns when `SMTP_FROM_EMAIL` differs from
`SMTP_USER`, and when the port is 465 (often blocked on Hetzner; use 587 with STARTTLS).

Failed deliveries are also logged as `Email delivery failed: ...` and listed in the admin panel
(Users → Email delivery).
