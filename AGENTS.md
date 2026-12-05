# AGENTS.md - resto_dbesto

## Quick commands

- `.\.venv\Scripts\python.exe manage.py runserver` — start Django dev server
- `.\.venv\Scripts\python.exe manage.py check` — verify Django settings
- `.\.venv\Scripts\python.exe manage.py test` — run full suite (86 tests; 1 known failure in `apps.payments` see Testing)
- `.\.venv\Scripts\python.exe manage.py test apps.<name>` — run single app (e.g. `apps.orders`, `apps.payments`)
- `.\.venv\Scripts\python.exe manage.py migrate` — apply migrations

## Environment

- `.env` at repo root (gitignored); required vars: `DJANGO_SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `MIDTRANS_SERVER_KEY`, `MIDTRANS_SNAP_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_SIGNATURE_KEY`, `MIDTRANS_IS_PRODUCTION`
- Django settings module: `config.settings` (`manage.py` / `WSGI` / `ROOT_URLCONF` all point to `config.*`, not `resto_dbesto.*`)
- `AUTH_USER_MODEL = "accounts.User"` — custom user model with role choices (ADMIN/KASIR/DAPUR/GUDANG)
- `TIME_ZONE = Asia/Makassar`, `USE_TZ = True`; DB is SQLite `db.sqlite3`
- In DEBUG mode, ngrok hosts (`*.ngrok-free.app`, `*.ngrok.io`, `*.ngrok-free.dev`) auto-added to `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS`; production mode forces SSL/HSTS/cookie security settings

## Git safety — never touch these paths

- `db.sqlite3` — production database
- `db_sebelum_*.sqlite3` — backup databases
- `media/` — uploaded user/content files
- `media_menu_backup_*` — backup folders
- `.env` — secrets and config
- `.venv/` — virtual environment

Do **not** run `git reset --hard` or `git clean -fd` on any of the above; they will destroy data.

## Apps & architecture

- Django 6.1 multi-app under `apps/`: accounts, menus, orders, payments, kitchen, inventory, reports
- Payment integration via Midtrans (SNAP, QRIS, TUNAI); keys required from `.env`
- Each app has its own `models.py`, `views.py`, `urls.py`, `tests.py`
- `apps/orders` handles POS/cashier flow; `apps/kitchen` dapur/monitoring; `apps/payments` payment collection; `apps/inventory` gudang; `apps/reports` analytics; `apps/menus` menu/katalog; `apps/accounts` users/shifts

## Testing

- 86 test functions found across `apps/*/tests.py`; full suite via `manage.py test` (1 known failure: `test_status_page_shows_berhasil_and_no_buttons` in payments, caused by Midtrans sandbox token; stdout noise from Midtrans debug is expected)
- Per-app test: `manage.py test apps.<app>` — only `apps.orders` (12 tests) and `apps.payments` (74 tests) have tests; others run 0
- `count_tests.py` utility exists but paths are hardcoded to `D:\resto_dbesto` and currently broken

## Lint / format

- Trunk (`.trunk/trunk.yaml`) enforces: `black`, `isort`, `ruff`, `bandit`, `djlint`, `prettier`, `markdownlint`, `grype`, `osv-scanner`, `trufflehog`, `git-diff-check`
- Run checks via `trunk check` (requires Trunk CLI installed)
- Django-specific HTML linting supported via `djlint`