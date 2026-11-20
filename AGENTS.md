# AGENTS.md — Sistem Informasi Manajemen Restoran Resto D'Besto

## 1. Setup, Environment, & Verification
- **Windows Repo:** Selalu jalankan perintah Python/Django menggunakan `.\.venv\Scripts\python.exe manage.py ...`; perintah `python` polos mengarah ke Python sistem yang tidak kompatibel.
- **Environment Variables:** `.env` wajib tersedia untuk `DJANGO_SECRET_KEY`, `MIDTRANS_SERVER_KEY`, `MIDTRANS_SNAP_SERVER_KEY`, dan `MIDTRANS_CLIENT_KEY`. **DILARANG** mencetak, membaca/menampilkan ke output, atau melakukan commit kredensial/isi `.env`. `DEBUG` default `True`; mode produksi Midtrans default `False`.
- **File Encoding:** `requirements.txt` menggunakan encoding **UTF-16LE (BOM `FF FE`)**; pertahankan encoding ini saat mengeditnya.
- **Verifikasi Wajib:**
  - Cek konfigurasi: `.\.venv\Scripts\python.exe manage.py check` dan `.\.venv\Scripts\python.exe manage.py migrate --check`
  - Jalankan test: `.\.venv\Scripts\python.exe manage.py test` (atau spesifik: `.\.venv\Scripts\python.exe manage.py test apps.payments.tests.<Class>[.<method>]`)
- **Catatan Migrations:** `makemigrations --check` saat ini menandai perubahan choice `CASH`→`TUNAI`; periksa dengan teliti sebelum membuat migration baru dan **DILARANG** menghapus migrations lama.

## 2. Project Wiring & Architecture
- **Konfigurasi & Apps:** Settings dan root URLs berada di `config/`; aplikasi modular berada di `apps/{accounts,menus,orders,payments,kitchen,inventory,reports}`. Templates dan static files berada di root `templates/` dan `static/`.
- **URL Prefixes:**
  - `/` (`accounts`), `/menu/` (`menus`), `/kasir/` (`orders`/kasir), `/pembayaran/` (`payments`), `/dapur/` (`kitchen`), `/inventory/` (`inventory`), `/laporan/` (`reports`), `/admin-dashboard/` (admin monitoring).
  - Rute pemesanan & pantau status pelanggan (tanpa login): `/pelanggan/pesanan/...`.
- **Autentikasi & Hak Akses:** Custom user `accounts.User` dengan role `ADMIN`, `KASIR`, `DAPUR`, dan `GUDANG`. Hak akses dikontrol melalui decorator (`apps/accounts/decorators.py`), bukan middleware. Modul `inventory` memiliki gate `ADMIN`/`GUDANG` tersendiri.
- **AppConfigs & Locale:** `orders` dan `kitchen` menggunakan AppConfig eksplisit (`OrdersConfig.ready()` memuat signals). Timezone adalah `Asia/Makassar`; penamaan kode dan teks UI menggunakan Bahasa Indonesia.
- **Integrasi Mobile (Flutter):** Aplikasi mobile untuk role **Admin** dan **Kepala Gudang** harus menggunakan REST API backend yang sama agar data web dan mobile konsisten.

## 3. Business Invariants (Aturan Logika Bisnis Inti)
- **Kalkulasi Harga Pesanan:** `DetailPesanan.save()` otomatis menghitung harga satuan dan subtotal dari `Menu.harga` dan `jumlah`; signal pada `orders` menghitung ulang `Pesanan.total_harga`. **Jangan** menimpa atau menghitung `total_harga` secara terpisah di views.
- **Alur Pesanan & Dapur:** Pesanan pelanggan dimulai dengan status `MENUNGGU_KONFIRMASI` (belum diklaim). Konfirmasi pertama oleh kasir mengklaim pesanan; meneruskan ke dapur mewajibkan status `DIKONFIRMASI` beserta item `DetailPesanan` dan membuat satu record `ProsesDapur`. Hanya pesanan berstatus `MENUNGGU_KONFIRMASI` yang dapat dibatalkan.
- **Shift Kasir:** View kasir mewajibkan `ShiftKasir` aktif yang terhubung ke `JadwalShift` dan memfilter pesanan berdasarkan jadwal tersebut; dua kasir pada jadwal shift yang sama berbagi data pesanan. Login kasir mewajibkan relasi ke `Karyawan` dan shift aktif (atau alur mulai shift).
- **Mutasi Stok Gudang:** Record ledger inventaris (`BarangMasuk`, `BarangKeluar`, penyesuaian/opname) otomatis memutasi `Barang.stok` saat `save()` maupun `delete()`, termasuk selisih saat edit. **Jangan** mengubah `Barang.stok` lagi di dalam views; `BarangKeluar` sudah memvalidasi ketersediaan stok. **Jangan** menghubungkan pengurangan stok bahan baku secara otomatis dengan transaksi penjualan.
- **Pembayaran (Midtrans & Tunai):** `Pembayaran` berelasi *one-to-one* dengan `Pesanan`. Metode yang diizinkan hanya `TUNAI`, `QRIS`, dan `SNAP` (dilarang menambah GoPay, DANA, ShopeePay, maupun komponen pajak). QRIS kasir menggunakan Midtrans Core key; SNAP pelanggan menggunakan SNAP key dan hanya menerima pesanan berstatus `DIKONFIRMASI`/`DIPROSES`/`SELESAI` (SNAP yang masih pending menggunakan ulang `url_pembayaran` yang ada).
- **Webhook & Verifikasi Midtrans:** Notifikasi Midtrans memverifikasi signature SHA-512 dengan server key yang sesuai, melakukan re-fetch transaksi, dan memvalidasi order ID serta nominal persis. Mapping status: `settlement`/`capture` diterima → `BERHASIL`, `pending` → `MENUNGGU`, `deny`/`expire`/`cancel`/`failure` → `GAGAL`. **DILARANG** mengubah state machine pembayaran, CAS, webhook, dan helper `_status_midtrans_terverifikasi()` tanpa bukti bug yang jelas, serta **DILARANG** menambah Cancel API Midtrans. Gunakan **mock** untuk seluruh pengujian Midtrans.

## 4. Local Data & Security Constraints
- **Proteksi Data Lokal:** `db.sqlite3` berisi data operasional penting. **DILARANG KERAS** menghapus, mereset, atau melakukan `flush` pada `db.sqlite3`. File `db_sebelum_*.sqlite3`, `menu/`, dan `media_menu_backup_*` adalah backup lokal yang harus dipertahankan.
- **Histori & Backup:** Jangan mengurangi histori transaksi maupun histori pergerakan stok. Jika Git tersedia, gunakan perintah read-only (`git status`, `git diff`) untuk inspeksi; jangan membuat repository baru atau menghapus perubahan pengguna.
- **Konfigurasi Server:** `ALLOWED_HOSTS` dan `CSRF_TRUSTED_ORIGINS` memuat host ngrok di `config/settings.py`; penyajian file media lokal aktif saat `DEBUG=True`.
- **Catatan Kode Pesanan:** Kode pesanan kasir saat ini memakai `Pesanan.objects.count()+1` (rawan tabrakan jika ada penghapusan/transaksi bersamaan), sedangkan pesanan pelanggan memakai UUID.

## 5. Frontend, Templates, Static Files, & SweetAlert2 Standards
1. **Kepatuhan djLint (WAJIB):**
   - **DILARANG menggunakan inline CSS (`style="..."`)** di seluruh template HTML. Gunakan class utility Bootstrap 5 (misalnya `d-none`, `mt-3`, `text-danger`) atau buat class khusus di file CSS terpisah di folder `static/`.
   - **DILARANG menggunakan HTML entity references** (seperti `&nbsp;`, `&amp;`, `&rarr;`) di dalam template HTML; gunakan karakter UTF-8 langsung.
2. **Templates & Identitas Visual:**
   - Gunakan struktur layout konsisten (`base.html` dan `{% extends %}`), responsif untuk desktop, laptop, tablet, dan smartphone, dengan pemisahan menu navigasi ketat per role.
   - Pertahankan identitas warna utama **merah Resto D'Besto** serta karakter antarmuka per modul (Admin informatif, Kasir cepat transaksi, Dapur kontras tinggi mudah dibaca jarak jauh, Gudang fokus stok, Pelanggan sederhana via QR).
3. **Struktur Static Files:**
   - Pisahkan file CSS dan JS secara modular per fitur/halaman di dalam `static/` (hindari file monolitik raksasa, konflik CSS antar-role, pemanggilan aset 404, maupun error di browser console).
4. **Standar SweetAlert2:**
   - Gunakan **SweetAlert2** berbahasa Indonesia yang jelas untuk semua notifikasi hasil aksi (termasuk menampilkan Django `messages`) dan dialog konfirmasi tindakan penting (hapus data, batalkan pesanan, mulai/akhiri shift).
   - **DILARANG** memakai `alert()` atau `confirm()` bawaan browser.
   - Notifikasi sukses hanya muncul setelah backend benar-benar berhasil menyimpan perubahan, tidak memicu notifikasi ganda, tidak mengganggu submit form/AJAX/redirect, dan aman dari XSS (jangan merender input user sebagai HTML mentah).

## 6. Execution Workflow (Tahapan Pengerjaan Agen)
- **Tahap 1 (Audit):** Inventarisasi seluruh modul (Admin, Pelanggan, Kasir, Dapur, Gudang, Mobile API, Integrasi, Templates, Static) dan klasifikasikan sebagai `SELESAI`, `PARSIAL`, `RUSAK`, atau `BELUM ADA` beserta dependency/blocker-nya.
- **Tahap 2 (Implementasi):** Selesaikan fitur yang belum selesai, perbaiki bug terbukti (termasuk persistensi status notifikasi Midtrans jika terverifikasi di test), dan sambungkan integrasi antarmodul tanpa menulis ulang fitur yang sudah berfungsi.
- **Tahap 3 (Pengujian):** Jalankan `manage.py check`, `migrate --check`, dan seluruh test suite (`manage.py test`) tanpa melemahkan atau menghapus test yang ada.
- **Tahap 4 (Finalisasi):** Laporkan hasil setiap tahap (modul dikerjakan, fitur dipertahankan, fitur diselesaikan, bug diperbaiki, file diubah, hasil test, risiko/blocker, dan tahap selanjutnya) serta bedakan dengan jelas antara pemeriksaan kode, hasil test otomatis, dan kebutuhan uji manual di browser.