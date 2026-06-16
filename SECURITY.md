# Security Overview & Hardening Checklist

This system handles **patient health information**, so security is a first-class
concern. This document describes what is implemented and what to verify before
production use.

## Implemented controls

| Area | Control |
|---|---|
| Authentication | bcrypt password hashing (cost 12, per-password salt) |
| Sessions | Signed JWT in **HttpOnly + SameSite=Lax** cookie; short expiry; Bearer tokens for API |
| Authorization | Central role hierarchy (admin ⊇ doctor ⊇ receptionist); enforced on API **and** web |
| CSRF | Signed double-submit token on every state-changing web form |
| Transport headers | CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`; HSTS in production |
| Brute-force / abuse | Per-IP rate limits on login and AI/messaging endpoints (slowapi) |
| Uploads | Content-type allow-list, size cap, path-traversal-proof storage keys |
| Auditing | `audit_logs` table records logins (success & failure) and all create/update/delete with user + IP |
| Input validation | Pydantic schemas validate every request body/query |
| Secrets | Loaded from environment; `.env` is git-ignored; default secret refuses to be "safe" in production (logged warning) |
| Attack surface | Interactive API docs disabled when `ENVIRONMENT=production`; container runs as non-root |
| Data integrity | Money stored as fixed-precision `Numeric`; foreign keys with sensible cascade rules |

## Before going to production — checklist

- [ ] Set a strong `SECRET_KEY` (`python -c "import secrets;print(secrets.token_urlsafe(64))"`).
- [ ] Set `ENVIRONMENT=production` and `COOKIE_SECURE=true`.
- [ ] Terminate **TLS/HTTPS** at a reverse proxy or load balancer.
- [ ] Change all seeded default passwords.
- [ ] Use **PostgreSQL** with least-privilege credentials and automated backups.
- [ ] Restrict who can reach the server (firewall / VPN / IP allow-list as appropriate).
- [ ] Set `CORS_ORIGINS` only if you expose the API to a separate frontend.
- [ ] Review file-storage location and access (local disk perms or S3 bucket policy).
- [ ] Consider adding DB migrations (Alembic) before the schema is in heavy use.
- [ ] Arrange an independent security review and a data-retention/privacy policy
      consistent with your local healthcare regulations.

## Reporting a vulnerability

Please contact the clinic's technical owner directly and avoid filing public
issues that disclose exploit details.
