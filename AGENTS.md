# AGENTS.md — BloodBridge engineering guidelines

BloodBridge is a university Software Quality Engineering (SQE) project, originally developed by a teammate.
This fork is being improved milestone by milestone: repository organisation, defect identification,
code quality, Python automated testing, security, UI/UX refinement and continuous integration.

## Repository and Git

- `origin` = personal fork (`syedamahnoor-sm/BloodBridge`); `upstream` = original (`khansafayyaz/BloodBridge`).
- Push only to `origin`. Never push to `upstream`, and never push directly to `main`.
- Work on a feature branch; open pull requests against the fork's `main`. Never merge a PR without the owner's approval.
- Never force-push, rebase published commits or otherwise rewrite existing history.
- Use Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `ci:`, `style:`, `perf:`).

## Scope discipline

- Complete only the milestone currently assigned; stop and wait for approval before starting the next one.
- Preserve existing functionality and the teammate's contributions. Do not rewrite the application unnecessarily.
- Inspect the actual technology stack before making any architectural decision.

## Testing

- Automated tests are written in Python with `pytest`, plus suitable browser (e.g. Selenium/Playwright) and API tools.
- Run tests in isolated environments (virtualenv, local server, separate Supabase project or mocks) with synthetic data only.
- Do not run tests, seeders or migrations that write to the shared/production Supabase project.
- Never fabricate test results, defects or quality metrics. Report what actually ran, including failures and skips.
- Clearly distinguish confirmed defects (reproduced) from suspected issues (found by reading code).

## Security and privacy

- Never commit or print credentials, service-role keys, tokens, `.env` files or personal data.
- The Supabase anon/publishable key is browser-visible by design; the service-role key must never appear in the repo.
- Do not use real patient, donor or contact data.

## Key paths

- Deployable frontend (only published folder): `web/` (`index.html`, `css/`, `js/app.js`, `js/config.js`).
- Database schema and seeder: `supabase/schema.sql`, `supabase/seed/seed-demo.mjs`.
- Selenium tests: `tests/e2e/`; Python deps in `requirements-dev.txt`; config in `pytest.ini`.
- Run tests safely: serve `web/` on `http://127.0.0.1:5500/`, then `python -m pytest --headless`.
  `live_backend` tests stay skipped unless `BLOODBRIDGE_ALLOW_LIVE_BACKEND=1` with an isolated test project.
- Documentation: `docs/qa/`, `docs/academic/`, `docs/project-management/`.
