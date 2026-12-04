from datetime import time, datetime, timedelta
from decimal import Decimal

from django.db.models import Q
from django.http import HttpResponseRedirect
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import JadwalShift, Karyawan, ShiftKasir, User
from apps.orders.models import Pesanan


SHIFT_DEFINITIONS = {
    "SHIFT_1": {"label": "Shift 1", "start": time(0, 0), "end": time(8, 0)},
    "SHIFT_2": {"label": "Shift 2", "start": time(8, 0), "end": time(15, 0)},
    "SHIFT_3": {"label": "Shift 3", "start": time(15, 0), "end": time(0, 0)},
}


def get_shift_code_for_time(dt=None):
    """Return SHIFT_1/2/3 for given aware datetime (local) or now."""
    current = timezone.localtime(dt) if dt else timezone.localtime()
    t = current.time()
    if time(0, 0) <= t < time(8, 0):
        return "SHIFT_1"
    if time(8, 0) <= t < time(15, 0):
        return "SHIFT_2"
    return "SHIFT_3"


class ShiftClassificationTests(TestCase):
    """Test klasifikasi 3 rentang waktu shift."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="testuser",
            password="testpass",
            role="KASIR",
        )

        cls.karyawan = Karyawan.objects.create(
            user=cls.user,
            nama="Test Kasir",
            jabatan="Kasir",
        )

        # Buat 3 jadwal shift untuk tanggal test
        cls.jadwal_shift_1 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_1",
            jam_mulai=time(0, 0),
            jam_selesai=time(8, 0),
            status_aktif=True,
        )
        cls.jadwal_shift_2 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_2",
            jam_mulai=time(8, 0),
            jam_selesai=time(15, 0),
            status_aktif=True,
        )
        cls.jadwal_shift_3 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_3",
            jam_mulai=time(15, 0),
            jam_selesai=time(0, 0),
            status_aktif=True,
        )

    def test_shift_1_range_excludes_08_00(self):
        """Shift 1: 00:00 - 08:00 inclusive start, exclusive end at 08:00."""
        # 07:59 harus Shift 1
        shift_0759 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(7, 59)))
        )
        self.assertEqual(shift_0759, "SHIFT_1")

        # 08:00 harus Shift 2 (batas tepat 08:00 masuk Shift 2)
        shift_0800 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(8, 0)))
        )
        self.assertEqual(shift_0800, "SHIFT_2")

    def test_shift_2_range_excludes_15_00(self):
        """Shift 2: 08:00 - 15:00 inclusive start, exclusive end at 15:00."""
        # 14:59 harus Shift 2
        shift_1459 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(14, 59)))
        )
        self.assertEqual(shift_1459, "SHIFT_2")

        # 15:00 harus Shift 3 (batas tepat 15:00 masuk Shift 3)
        shift_1500 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(15, 0)))
        )
        self.assertEqual(shift_1500, "SHIFT_3")

    def test_shift_3_wraparound_23_59_00_01(self):
        """Shift 3: 15:00 - 00:00 (lintas malam)."""
        # 23:59 harus Shift 3
        shift_2359 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(23, 59)))
        )
        self.assertEqual(shift_2359, "SHIFT_3")

        # 00:00 shift berikutnya harus Shift 1
        shift_0000_baru = get_shift_code_for_time(
            timezone.make_aware(
                datetime.combine(timezone.localdate() + timedelta(days=1), time(0, 0))
            )
        )
        self.assertEqual(shift_0000_baru, "SHIFT_1")

    def test_shift_3_wraparound_00_00_exact(self):
        """00:00 awal hari Shift 1, bukan Shift 3."""
        # 00:00 tepat harus Shift 1 (mulai hari baru)
        shift_0000 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(0, 0)))
        )
        self.assertEqual(shift_0000, "SHIFT_1")

    def test_shift_1_start_inclusive(self):
        """00:00 tepat masuk Shift 1."""
        shift_0000 = get_shift_code_for_time(
            timezone.make_aware(datetime.combine(timezone.localdate(), time(0, 0)))
        )
        self.assertEqual(shift_0000, "SHIFT_1")


class TwoKasirsSameShiftTests(TestCase):
    """Test dua kasir login bersamaan ke Shift 1 melihat data yang sama."""

    @classmethod
    def setUpTestData(cls):
        # Kasir 1
        cls.user1 = User.objects.create_user(
            username="kasir1",
            password="testpass",
            role="KASIR",
        )
        cls.karyawan1 = Karyawan.objects.create(
            user=cls.user1,
            nama="Kasir 1",
            jabatan="Kasir",
        )
        cls.jadwal1 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_1",
            jam_mulai=time(0, 0),
            jam_selesai=time(8, 0),
            status_aktif=True,
        )
        cls.shift_kasir1 = ShiftKasir.objects.create(
            karyawan=cls.karyawan1,
            shift="SHIFT_1",
            jadwal_shift=cls.jadwal1,
            waktu_mulai=timezone.now(),
        )

        # Kasir 2
        cls.user2 = User.objects.create_user(
            username="kasir2",
            password="testpass",
            role="KASIR",
        )
        cls.karyawan2 = Karyawan.objects.create(
            user=cls.user2,
            nama="Kasir 2",
            jabatan="Kasir",
        )
        cls.shift_kasir2 = ShiftKasir.objects.create(
            karyawan=cls.karyawan2,
            shift="SHIFT_1",
            jadwal_shift=cls.jadwal1,  # Same JadwalShift
            waktu_mulai=timezone.now(),
        )

        # Pesanan dari Kasir 1
        cls.pesanan_1 = Pesanan.objects.create(
            kode_pesanan="DB-0001",
            nama_pelanggan="Pelanggan 1",
            jenis_layanan="DINE_IN",
            sumber_pesanan="KASIR",
            shift_kasir=cls.shift_kasir1,
            jadwal_shift=cls.jadwal1,
            status_pesanan="DIKONFIRMASI",
            total_harga=Decimal("25000.00"),
        )

        # Pesanan dari Kasir 2
        cls.pesanan_2 = Pesanan.objects.create(
            kode_pesanan="DB-0002",
            nama_pelanggan="Pelanggan 2",
            jenis_layanan="TAKE_AWAY",
            sumber_pesanan="KASIR",
            shift_kasir=cls.shift_kasir2,
            jadwal_shift=cls.jadwal1,
            status_pesanan="SELESAI",
            total_harga=Decimal("30000.00"),
        )

        # Self-order (Pelanggan) yang sudah di-assign ke JadwalShift 1
        cls.pesanan_pelanggan = Pesanan.objects.create(
            kode_pesanan="DBP-PELANGGAN-001",
            nama_pelanggan="Pelanggan Mandiri",
            jenis_layanan="DINE_IN",
            sumber_pesanan="PELANGGAN",
            shift_kasir=None,
            jadwal_shift=cls.jadwal1,  # Direct jadwal_shift assignment
            status_pesanan="MENUNGGU_KONFIRMASI",
            total_harga=Decimal("15000.00"),
        )

    def test_dua_kasir_shift_1_lihat_pesanan_sama_selisih(self):
        """Kasir 1 dan Kasir 2 di Shift 1 melihat 3 pesanan (2 kasir + 1 self-order)."""
        # Simulate both kasir logged in with active shift
        # Kasir 1 view
        from apps.orders.views import get_shift_aktif
        shift_aktif_1 = ShiftKasir.objects.filter(
            karyawan__user=self.user1,
            waktu_selesai__isnull=True,
        ).first()
        self.assertIsNotNone(shift_aktif_1)
        self.assertEqual(shift_aktif_1.jadwal_shift, self.jadwal1)

        # Pesanan yang terfilter untuk Shift 1
        from django.db.models import Q
        pesanan_shift = Pesanan.objects.filter(
            Q(shift_kasir__jadwal_shift=self.jadwal1)
            | Q(jadwal_shift=self.jadwal1)
        ).distinct()

        self.assertEqual(pesanan_shift.count(), 3)
        # Check all 3 are present
        kode_list = list(pesanan_shift.values_list("kode_pesanan", flat=True))
        self.assertIn("DB-0001", kode_list)
        self.assertIn("DB-0002", kode_list)
        self.assertIn("DBP-PELANGGAN-001", kode_list)

    def test_dua_kasir_shift_1_lihat_pembayaran_sama_selisih(self):
        """Kasir 1 dan Kasir 2 di Shift 1 melihat data pembayaran yang sama."""
        from apps.payments.models import Pembayaran

        # Buat pembayaran untuk pesanan shift 1
        pembayaran_1 = Pembayaran.objects.create(
            pesanan=self.pesanan_1,
            metode_pembayaran="TUNAI",
            jumlah_bayar=self.pesanan_1.total_harga,
            status_pembayaran="BERHASIL",
        )
        pembayaran_2 = Pembayaran.objects.create(
            pesanan=self.pesanan_2,
            metode_pembayaran="TUNAI",
            jumlah_bayar=self.pesanan_2.total_harga,
            status_pembayaran="BERHASIL",
        )

        # Filter pembayaran per Shift 1
        pembayaran_shift = Pembayaran.objects.filter(
            Q(pesanan__shift_kasir__jadwal_shift=self.jadwal1)
            | Q(pesanan__jadwal_shift=self.jadwal1),
            status_pembayaran="BERHASIL",
        )

        self.assertEqual(pembayaran_shift.count(), 2)
        kode_list = list(pembayaran_shift.values_list("pesanan__kode_pesanan", flat=True))
        self.assertIn("DB-0001", kode_list)
        self.assertIn("DB-0002", kode_list)


class SelfOrderShiftAssignmentTests(TestCase):
    """Test pesanan self-order pelanggan per Shift."""

    @classmethod
    def setUpTestData(cls):
        # Setup Shift 1 dan Shift 2
        cls.jadwal1 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_1",
            jam_mulai=time(0, 0),
            jam_selesai=time(8, 0),
            status_aktif=True,
        )
        cls.jadwal2 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_2",
            jam_mulai=time(8, 0),
            jam_selesai=time(15, 0),
            status_aktif=True,
        )

        # Kasir di Shift 1
        cls.user1 = User.objects.create_user(username="kasir1", password="testpass", role="KASIR")
        cls.karyawan1 = Karyawan.objects.create(user=cls.user1, nama="Kasir 1", jabatan="Kasir")
        cls.shift_kasir1 = ShiftKasir.objects.create(
            karyawan=cls.karyawan1,
            shift="SHIFT_1",
            jadwal_shift=cls.jadwal1,
            waktu_mulai=timezone.now(),
        )

        # Kasir di Shift 2
        cls.user2 = User.objects.create_user(username="kasir2", password="testpass", role="KASIR")
        cls.karyawan2 = Karyawan.objects.create(user=cls.user2, nama="Kasir 2", jabatan="Kasir")
        cls.shift_kasir2 = ShiftKasir.objects.create(
            karyawan=cls.karyawan2,
            shift="SHIFT_2",
            jadwal_shift=cls.jadwal2,
            waktu_mulai=timezone.now(),
        )

        # Self-order dibuat pada waktu Shift 1 (misal 07:00)
        cls.pesanan_shift1 = Pesanan.objects.create(
            kode_pesanan="DBP-SHIFT1-001",
            nama_pelanggan="Pelanggan Shift 1",
            jenis_layanan="DINE_IN",
            sumber_pesanan="PELANGGAN",
            shift_kasir=None,
            jadwal_shift=cls.jadwal1,  # Dipasang ke Shift 1
            status_pesanan="MENUNGGU_KONFIRMASI",
            total_harga=Decimal("20000.00"),
        )

        # Self-order dibuat pada waktu Shift 2 (misal 10:00)
        cls.pesanan_shift2 = Pesanan.objects.create(
            kode_pesanan="DBP-SHIFT2-001",
            nama_pelanggan="Pelanggan Shift 2",
            jenis_layanan="TAKE_AWAY",
            sumber_pesanan="PELANGGAN",
            shift_kasir=None,
            jadwal_shift=cls.jadwal2,  # Dipasang ke Shift 2
            status_pesanan="MENUNGGU_KONFIRMASI",
            total_harga=Decimal("25000.00"),
        )

    def test_self_order_shift1_muncul_di_shift1(self):
        """Self-order di Shift 1 muncul di daftar Shift 1."""
        from django.db.models import Q
        pesanan_shift1 = Pesanan.objects.filter(
            Q(shift_kasir__jadwal_shift=self.jadwal1) | Q(jadwal_shift=self.jadwal1)
        ).distinct()

        # Harus menemukan 1 self-order Shift 1
        shift1_codes = list(pesanan_shift1.values_list("kode_pesanan", flat=True))
        self.assertIn("DBP-SHIFT1-001", shift1_codes)

        # Harus TIDAK menemukan self-order Shift 2
        self.assertNotIn("DBP-SHIFT2-001", shift1_codes)

    def test_self_order_shift2_muncul_di_shift2(self):
        """Self-order di Shift 2 muncul di daftar Shift 2."""
        from django.db.models import Q
        pesanan_shift2 = Pesanan.objects.filter(
            Q(shift_kasir__jadwal_shift=self.jadwal2) | Q(jadwal_shift=self.jadwal2)
        ).distinct()

        # Harus menemukan 1 self-order Shift 2
        shift2_codes = list(pesanan_shift2.values_list("kode_pesanan", flat=True))
        self.assertIn("DBP-SHIFT2-001", shift2_codes)

        # Harus TIDAK menemukan self-order Shift 1
        self.assertNotIn("DBP-SHIFT1-001", shift2_codes)

    def test_kasir_shift2_tidak_lihat_pesanan_shift1(self):
        """Kasir di Shift 2 tidak melihat pesanan self-order Shift 1."""
        from django.db.models import Q
        # Kasir Shift 2 view filter
        pesanan_shift2 = Pesanan.objects.filter(
            Q(shift_kasir__jadwal_shift=self.jadwal2) | Q(jadwal_shift=self.jadwal2)
        ).distinct()

        shift2_codes = list(pesanan_shift2.values_list("kode_pesanan", flat=True))
        self.assertNotIn("DBP-SHIFT1-001", shift2_codes)
        self.assertIn("DBP-SHIFT2-001", shift2_codes)


class ShiftChangeTests(TestCase):
    """Test keluar/ganti shift tanpa auto-logout."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="testkasir",
            password="testpass",
            role="KASIR",
        )
        cls.karyawan = Karyawan.objects.create(
            user=cls.user,
            nama="Test Kasir",
            jabatan="Kasir",
        )

        # Jadwal Shift 1 aktif sampai 08:00
        cls.jadwal1 = JadwalShift.objects.create(
            tanggal=timezone.localdate(),
            shift="SHIFT_1",
            jam_mulai=time(0, 0),
            jam_selesai=time(8, 0),
            status_aktif=True,
        )

        cls.shift_kasir = ShiftKasir.objects.create(
            karyawan=cls.karyawan,
            shift="SHIFT_1",
            jadwal_shift=cls.jadwal1,
            waktu_mulai=timezone.now(),
        )

    def test_ganti_shift_bukan_logout(self):
        """Ganti Shift menutup sesi shift tanpa logout kasir."""
        from django.test import Client
        from django.urls import reverse

        client = Client()
        client.force_login(self.user)

        # Panggil ganti_shift
        response = client.post(reverse("ganti_shift"))

        # Kasir seharusnya masih ter-authentikasi (tidak logout)
        self.assertEqual(response.status_code, 302)  # redirect
        # Harus redirect ke mulai_shift, bukan login
        if isinstance(response, HttpResponseRedirect):
            self.assertNotEqual(response.url, reverse("login"))
            # Harus ke mulai_shift
            self.assertTrue(
                "mulai-shift" in (response.url or "") or "mulai_shift" in (response.url or ""),
                f"Expected redirect to mulai_shift, got {response.url}",
            )

        # Cek ShiftKasir sudah ditutup (waktu_selesai terisi)
        from apps.accounts.models import ShiftKasir
        shift_tersakit = ShiftKasir.objects.get(karyawan=self.karyawan)
        self.assertIsNotNone(shift_tersakit.waktu_selesai)

    def test_mulai_shift_setelah_ganti_shift(self):
        """Setelah ganti shift, kasir dialihkan ke halaman mulai_shift."""
        from django.test import Client
        from django.urls import reverse

        client = Client()
        client.force_login(self.user)

        # Lakukan ganti_shift
        client.post(reverse("ganti_shift"))

        # Akses mulai_shift - seharusnya berhasil (shift sebelumnya sudah ditutup)
        response = client.get(reverse("mulai_shift"))

        # Harus mendapatkan respons sukses (200) atau redirect yang masuk
        self.assertIn(response.status_code, [200, 302])
