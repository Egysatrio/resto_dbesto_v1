# AGENTS.md — Resto D'Besto (Django)

## Run commands
- **Windows:** always run Django commands with `.\.venv\Scripts\python.exe manage.py ...`; bare `python` resolves to the system interpreter and will fail.
- **Verify:** `.\.venv\Scripts\python.exe manage.py check` then `.\.venv\Scripts\python.exe manage.py migrate --check`.
- **Tests:** `.\.venv\Scripts\python.exe manage.py test`. Target one app/class: `.\.venv\Scripts\python.exe manage.py test apps.payments.tests.<Class>[.<method>]`.
- **No CI, lint, formatter, or typecheck config is wired up.** Trunk (`trunk.yaml`) declares linters (black, ruff, isort, prettier, markdownlint, etc.) but they are not enforced locally. `black` config exists but formatting is optional.
- `requirements.txt` is UTF-16LE (BOM `FF FE`); preserve encoding if editing.

## Environment
- `.env` is required for `DJANGO_SECRET_KEY`, `MIDTRANS_SERVER_KEY`, `MIDTRANS_SNAP_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_SIGNATURE_KEY`. **Never print, log, or commit `.env`.**
- `DEBUG` defaults `True`; `MIDTRANS_IS_PRODUCTION` defaults `False`.
- `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` include the hardcoded ngrok host `gangly-buggy-composer.ngrok-free.dev`. Media is served only when `DEBUG=True`.
- Time zone: `Asia/Makassar` (`USE_TZ=True`). Code and UI copy use Indonesian.

## Project layout
- Django settings + root URLs: `config/`. Apps: `apps/{accounts,menus,orders,payments,kitchen,inventory,reports,api}`.
- Root templates/static: `templates/` and `static/`.
- URL prefixes: `/` accounts, `/menu/`, `/kasir/` (orders kasir), `/pembayaran/` (payments), `/dapur/` (kitchen), `/inventory/`, `/laporan/` (reports), `/admin-dashboard/`, `/pelanggan/pesanan/...` (customer orders, no login).
- Custom user: `accounts.User` with roles `ADMIN/KASIR/DAPUR/GUDANG`. Access control via decorators in `apps/accounts/decorators.py`, not middleware.
- `orders` and `kitchen` use explicit AppConfigs; `OrdersConfig.ready()` loads signals.

## Business invariants
- `DetailPesanan.save()` derives unit price/subtotal from `Menu.harga` × `jumlah`; order signals recalculate `Pesanan.total_harga`. **Never compute totals independently in views.**
- Customer orders start `MENUNGGU_KONFIRMASI` unclaimed. First kasir confirmation claims the order; kitchen forwarding requires `DIKONFIRMASI` plus detail rows and creates one `ProsesDapur`. Only waiting-for-confirmation orders can be cancelled.
- Kasir views require active `ShiftKasir` linked to `JadwalShift`; orders are scoped by shift schedule. Two kasirs on the same schedule share data. Login requires linked `Karyawan` and an active shift (or shift-start flow). Uncommitted working tree adds multi-kasir quota (max 2 kasirs per `JadwalShift`) via `ShiftKasir`.
- Inventory ledger rows (`BarangMasuk`, `BarangKeluar`, opname) mutate `Barang.stok` on `save()`/`delete()`, including edit deltas. **Never adjust `Barang.stok` again in views.** `BarangKeluar` enforces available stock. No auto raw-material deduction tied to sales.
- `Pembayaran` is one-to-one with `Pesanan`. Allowed methods: `TUNAI`, `QRIS`, `SNAP` only — no GoPay/DANA/ShopeePay or tax components. Cashier QRIS uses Midtrans Core key; customer SNAP uses SNAP key and accepts orders in `DIKONFIRMASI`/`DIPROSES`/`SELESAI`; pending SNAP reuses its existing payment URL.
- Midtrans notifications verify SHA-512 signature with matching server key, re-fetch transaction, validate order ID and exact amount. Status mapping: `settlement`/`capture` → `BERHASIL`, `pending` → `MENUNGGU`, `deny`/`expire`/`cancel`/`failure` → `GAGAL`. **Do not touch the payment state machine, webhook, or `_status_midtrans_terverifikasi()` without proof of a bug; do not add a Midtrans Cancel API.** Use mocks for all Midtrans tests.
- Order codes: kasir uses `Pesanan.objects.count()+1` (collision risk on deletes/concurrency); customer orders use UUID.

## Frontend / templates
- **djLint mandatory:** no inline CSS (`style="..."`); use Bootstrap 5 utility classes or a dedicated class in `static/`. No HTML entities (`&nbsp;`, `&amp;`, ...); use raw UTF-8 characters.
- Extend `base.html`; consistent layout, responsive, strict role-separated navigation. Keep the red Resto D'Besto brand color.
- CSS/JS modular per feature under `static/`; avoid monolithic files, cross-role CSS conflicts, 404 assets, or console errors.
- Use **SweetAlert2** (Indonesian) for all action notifications (incl. Django `messages`) and confirmations (delete, cancel order, start/end shift). No `alert()`/`confirm()` browser dialogs. Success only after backend save; no duplicate notifications; no XSS from raw user input.

## Protected data (never delete/reset)
- `db.sqlite3`: gitignored but holds real operational data. Never `flush`, delete, or reset it.
- `db_sebelum_*.sqlite3`, `menu/`, `media_menu_backup_*`: local backups, preserve them.
- Migrations: **do not delete old migrations.** `makemigrations --check` currently flags a `CASH`→`TUNAI` choice migration — inspect before generating new ones.

## Working tree state
- Uncommitted changes: `apps/orders/views.py` (multi-kasir shift sync, `get_shift_kasir_aktif`, QR URL via `settings.SITE_BASE_URL`) and `templates/kasir/*.html`.
- `apps/orders/views.py` imports `from apps.payments.midtrans_service import sinkronkan_status_snap_midtrans`, but that function **does not exist** in `midtrans_service.py` yet — `manage.py check` will fail with `ImportError` until implemented.