# AGENTS.md

## Setup and verification
- Windows repo; run Django commands with ` .\.venv\Scripts\python.exe manage.py ...`; bare `python` resolves to incompatible system Python.
- `.env` required for `DJANGO_SECRET_KEY`, `MIDTRANS_SERVER_KEY`, `MIDTRANS_SNAP_SERVER_KEY`, and `MIDTRANS_CLIENT_KEY`. Never print or commit credentials. `DEBUG` defaults true; Midtrans production mode defaults false.
- `requirements.txt` is UTF-16LE (BOM `FF FE`); preserve encoding when editing.
- Verify with ` .\.venv\Scripts\python.exe manage.py check` and `migrate --check`. Focus tests: ` .\.venv\Scripts\python.exe manage.py test apps.payments.tests.<Class>[.<method>]`.
- No lint/typecheck/formatter config, CI, README, or git metadata found. `makemigrations --check` currently flags `CASH`→`TUNAI` choice migration; inspect before generating migrations.

## Project wiring
- Django settings and root URLs: `config/`; apps: `apps/{accounts,menus,orders,payments,kitchen,inventory,reports}`. Templates/static live at root `templates/` and `static/`.
- URL prefixes: `/` accounts, `/menu/`, `/kasir/`, `/pembayaran/`, `/dapur/`, `/inventory/`, `/laporan/`, `/admin-dashboard/`. Customer order/status routes are `/pelanggan/pesanan/...`.
- Custom user is `accounts.User` with roles `ADMIN/KASIR/DAPUR/GUDANG`; access is decorator-gated (`apps/accounts/decorators.py`), not middleware. Inventory has its own ADMIN/GUDANG gate.
- `orders` and `kitchen` use explicit AppConfigs; `OrdersConfig.ready()` loads signals. Time zone is `Asia/Makassar`; Indonesian naming/copy matches domain models.

## Business invariants
- `DetailPesanan.save()` derives unit price/subtotal from `Menu.harga` and `jumlah`; order signals recalculate `Pesanan.total_harga`. Do not write totals independently.
- Customer orders begin `MENUNGGU_KONFIRMASI` unclaimed. First kasir confirmation claims order; kitchen forwarding requires `DIKONFIRMASI` plus detail rows and creates one `ProsesDapur`. Only waiting-for-confirmation orders can be cancelled.
- Kasir views require active `ShiftKasir` linked to `JadwalShift` and scope orders by schedule; two kasir on same schedule share data. Login also requires linked `Karyawan` and active shift (or shift-start flow).
- Inventory ledger rows mutate `Barang.stok` on save/delete, including edit deltas. Never adjust stock again in views; `BarangKeluar` enforces available stock.
- `Pembayaran` is one-to-one with `Pesanan`; implemented methods are `TUNAI`, `QRIS`, `SNAP`. Cashier QRIS uses Midtrans Core key; customer SNAP uses SNAP key and accepts orders only in `DIKONFIRMASI`/`DIPROSES`/`SELESAI`; pending SNAP reuses its payment URL.
- Midtrans notifications verify SHA-512 signature using matching server key, re-fetch transaction, and validate order ID and exact amount against payment and order. Mapping: settlement/capture accepted → `BERHASIL`, pending → `MENUNGGU`, deny/expire/cancel/failure → `GAGAL`. Existing implementation has known missing persistence of notification status fields; payment tests capture intended behavior.

## Local data and config
- `db.sqlite3` is gitignored but contains real data. Never delete/reset it. `db_sebelum_*.sqlite3`, `menu/`, and `media_menu_backup_*` are backups.
- `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` include a hardcoded ngrok host in `config/settings.py`; media serving is enabled only with `DEBUG=True`.
- Kasir order codes use `Pesanan.objects.count()+1`; deletes/concurrent creates can collide. Customer order codes use UUIDs.
