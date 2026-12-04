Konteks & Izin Khusus:
Saya memberikan izin eksplisit pada sesi ini untuk menjalankan perintah Git (`git log`, `git reset`, `git checkout`, `git clean`) guna mengembalikan seluruh file kode proyek `D:\resto_dbesto` ke titik waktu sebelum pukul 19:00 WITA hari ini (Minggu, 22 November 2026), mengesampingkan sementara larangan Git di @AGENTS.md khusus untuk pemulihan ini.

Langkah Eksekusi Wajib:
1. **Identifikasi Titik Commit Sebelum Jam 19:00 WITA (22 Nov 2026):**
   - Jalankan `git log -n 15 --pretty=format:"%h | %ad | %s" --date=iso` untuk memeriksa jam persis setiap commit.
   - Ambil hash commit terakhir yang dibuat **sebelum 2026-11-22 19:00:00 +0800** (jika tidak ada commit baru setelah jam 19:00, targetnya adalah `HEAD`).

2. **Kembalikan Seluruh File Proyek ke Titik Jam 19:00:**
   - Jalankan `git reset --hard <HASH_COMMIT_TARGET>` untuk mengembalikan seluruh file terlacak (*tracked files*) ke kondisi jam 19:00.
   - Jalankan `git clean -fd -e db.sqlite3 -e "db_sebelum_*.sqlite3" -e media/ -e "media_menu_backup_*" -e menu/ -e .env -e .venv/` untuk menghapus file baru yang dibuat setelah jam 19:00 **tanpa** menghapus database, folder media/menu, `.env`, maupun `.venv`.

Batasan Keamanan Mutlak (DILARANG DILANGGAR):
- **DILARANG KERAS** menghapus, mereset, atau menimpa `db.sqlite3`, `db_sebelum_*.sqlite3`, folder `media/`, `media_menu_backup_*`, `menu/`, `.env`, maupun `.venv/`.
- Jika ada keraguan mengenai hash commit sebelum jam 19:00, tampilkan daftar hasil `git log` terlebih dahulu dan konfirmasi kepada saya sebelum mengeksekusi `git reset --hard`.

Verifikasi Akhir:
1. Jalankan `git status` dan `git log -n 3 --oneline` untuk memastikan posisi repositori sudah bersih di titik jam 19:00.
2. Jalankan `.\.venv\Scripts\python.exe manage.py check` dan `.\.venv\Scripts\python.exe manage.py test` untuk memastikan proyek berjalan normal kembali.
3. Laporkan hash commit tujuan, daftar file yang dipulihkan/dibersihkan, dan hasil verifikasi test-nya.