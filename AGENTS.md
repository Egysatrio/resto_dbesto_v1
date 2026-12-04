# AGENTS.md - resto_dbesto

## Quick commands

- `.\.venv\Scripts\python.exe manage.py runserver` — start Django dev server
- `.\.venv\Scripts\python.exe manage.py check` — verify Django settings
- `.\.venv\Scripts\python.exe manage.py test` — runs 73 tests across all apps (all pass)
- `.\.venv\Scripts\python.exe manage.py migrate` — apply pending migrations
- `.\.venv\Scripts\python.exe manage.py test apps.<name>` — run tests for a single app

## Environment

- `.env` at repo root (gitignored); required vars: `DJANGO_SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `MIDTRANS_SERVER_KEY`, `MIDTRANS_SNAP_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_SIGNATURE_KEY`, `MIDTRANS_IS_PRODUCTION`
- `AUTH_USER_MODEL = "accounts.User"` — custom user model with role choices (ADMIN/KASIR/DAPUR/GUDANG)
- `TIME_ZONE = Asia/Makassar`, `USE_TZ = True`
- In DEBUG mode, ngrok hosts (`*.ngrok-free.app`, `*.ngrok.io`, `*.ngrok-free.dev`) are auto-added to ALLOWED_HOSTS/CSRF_TRUSTED_ORIGINS

## Git safety — never touch these paths

- `db.sqlite3` — production database
- `db_sebelum_*.sqlite3` — backup databases
- `media/` — uploaded user/content files
- `media_menu_backup_*` — backup folders
- `menu/` — point-of-sale/menu data
- `.env` — secrets and config
- `.venv/` — virtual environment

Do **not** run `git reset --hard` or `git clean -fd` on any of the above; they will destroy data.

## Apps & architecture

- Django 6.1 multi-app under `apps/`: accounts, menus, orders, payments, kitchen, inventory, reports
- Payment integration via Midtrans (SNAP, QRIS, TUNAI); keys required from `.env`
- Each app has its own `models.py`, `views.py`, `urls.py`, `tests.py`
- `apps/orders` handles POS/cashier flow; `apps/kitchen` dapur/monitoring; `apps/payments` payment collection; `apps/inventory` gudang; `apps/reports` analytics; `apps/menus` menu/katalog; `apps/accounts` users/shifts

## Testing

- 73 tests found; all pass via `manage.py test`
- Test noise: midtrans notification debug output printed to stdout (expected, harmless)
- Per-app test: `manage.py test apps.<app>` or full suite only
- `count_tests.py` utility exists to count `def test_` lines per module
- Individual test files are `apps/*/tests.py` (mostly `TestCase` boilerplate)

## Lint / format

- Trunk (.trunk/trunk.yaml) enforces: black, isort, ruff, bandit, djlint, prettier, markdownlint, grype, osv-scanner, trufflehog, git-diff-check
- Run: `trunk check` (if trunk CLI installed)
- `djlint` installed for HTML linting