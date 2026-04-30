Mailer configuration for approval emails

Required environment variables:

- SMTP_HOST: SMTP server host (e.g., smtp.gmail.com)
- SMTP_PORT: SMTP server port (465 for SSL or 587 for STARTTLS)
- SMTP_USER: SMTP username (your Gmail address)
- SMTP_PASS: SMTP password or app-specific password
- MAIL_FROM: From address for approval emails
- APPROVAL_EMAIL_TO: Comma-separated approver email (used by evaluate to send approval)
- SURAKSHA_SIGNING_KEY: Secret key used to sign approval tokens
- APPROVAL_BASE_URL: Base URL for callback links (default http://localhost:8000)

Running tests:

- pytest -q
- Tests will use a sqlite file test_suraksha.db by default; set DATABASE_URL to point to a test database if needed.
