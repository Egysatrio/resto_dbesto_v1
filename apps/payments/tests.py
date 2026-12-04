import hashlib
import json

from datetime import date, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.messages import get_messages
from django.db import IntegrityError, OperationalError, connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import JadwalShift, Karyawan, ShiftKasir, User
from apps.orders.models import Pesanan
from apps.payments.models import Pembayaran
from apps.payments.views import _finalisasi_pembayaran_tunai


class PembayaranTunaiSnapTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="kasir_tunai_snap",
            password="password-uji",
            role="KASIR",
        )

        cls.karyawan = Karyawan.objects.create(
            user=cls.user,
            nama="Kasir Tunai Snap",
            jabatan="Kasir",
        )

        cls.jadwal_shift = JadwalShift.objects.create(
            tanggal=date(2026, 1, 1),
            shift="SHIFT_1",
            jam_mulai=time(0, 0),
            jam_selesai=time(8, 0),
        )

        cls.shift_kasir = ShiftKasir.objects.create(
            karyawan=cls.karyawan,
            shift="SHIFT_1",
            jadwal_shift=cls.jadwal_shift,
            waktu_mulai=timezone.now(),
        )

        cls.pesanan = Pesanan.objects.create(
            kode_pesanan="DBP-TEST-TUNAI-SNAP",
            nama_pelanggan="Pelanggan Uji",
            jenis_layanan="TAKE_AWAY",
            sumber_pesanan="KASIR",
            shift_kasir=cls.shift_kasir,
            status_pesanan="DIKONFIRMASI",
            total_harga=Decimal("50000.00"),
        )

        cls.url_pembayaran_tunai = reverse(
            "pembayaran_tunai",
            args=[cls.pesanan.id],
        )

    def setUp(self):
        self.client.force_login(self.user)

    def buat_pembayaran_snap(self, status_pembayaran, waktu_pembayaran=None):
        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="SNAP",
            jumlah_bayar=self.pesanan.total_harga,
            status_pembayaran=status_pembayaran,
            referensi_transaksi="SNAP-REF-TEST-001",
            url_pembayaran="https://snap.example/pembayaran",
            waktu_pembayaran=waktu_pembayaran,
            catatan="Catatan awal pembayaran.",
        )

    def buat_pembayaran_tunai(self, status_pembayaran="MENUNGGU"):
        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="TUNAI",
            jumlah_bayar=self.pesanan.total_harga,
            status_pembayaran=status_pembayaran,
            catatan="Catatan awal pembayaran tunai.",
        )

    def buat_pembayaran_qris(self, status_pembayaran="MENUNGGU"):
        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="QRIS",
            jumlah_bayar=self.pesanan.total_harga,
            status_pembayaran=status_pembayaran,
            referensi_transaksi="QRIS-REF-TEST-001",
            url_qr_code="https://qris.example/pembayaran",
            catatan="Catatan awal pembayaran QRIS.",
        )

    def snapshot_pembayaran(self, pembayaran):
        pembayaran.refresh_from_db()

        return {
            field.attname: getattr(pembayaran, field.attname)
            for field in Pembayaran._meta.concrete_fields
        }

    def atur_status_midtrans(self, mock_get_client, transaction_status):
        mock_get_client.return_value.transactions.status.return_value = {
            "order_id": self.pesanan.kode_pesanan,
            "transaction_status": transaction_status,
            "gross_amount": str(self.pesanan.total_harga),
        }

    def assert_tidak_ada_pesan_sukses(self, response):
        self.assertNotIn(
            "success",
            [
                message.level_tag
                for message in get_messages(response.wsgi_request)
            ],
        )

    def assert_ditolak_tanpa_perubahan(self, response, pembayaran, sebelum):
        self.assertRedirects(
            response,
            reverse("daftar_pembayaran"),
            fetch_redirect_response=False,
        )
        self.assert_tidak_ada_pesan_sukses(response)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )

    def assert_tunai_berhasil(self, pembayaran):
        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.metode_pembayaran, "TUNAI")
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertEqual(pembayaran.jumlah_bayar, self.pesanan.total_harga)
        self.assertIsNotNone(pembayaran.waktu_pembayaran)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_snap_menunggu_ditolak(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap("MENUNGGU")
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "50000"},
        )

        self.assert_ditolak_tanpa_perubahan(response, pembayaran, sebelum)
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_snap_gagal_expire_diizinkan_tunai(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap("GAGAL")
        self.atur_status_midtrans(mock_get_client, "expire")

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "65000"},
        )

        self.assertRedirects(
            response,
            reverse("daftar_pembayaran"),
            fetch_redirect_response=False,
        )
        self.assert_tunai_berhasil(pembayaran)
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_snap_gagal_settlement_ditolak(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap("GAGAL")
        self.atur_status_midtrans(mock_get_client, "settlement")
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "50000"},
        )

        self.assert_ditolak_tanpa_perubahan(response, pembayaran, sebelum)
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_snap_dibatalkan_cancel_diizinkan_tunai(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap("DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "cancel")

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "65000"},
        )

        self.assertRedirects(
            response,
            reverse("daftar_pembayaran"),
            fetch_redirect_response=False,
        )
        self.assert_tunai_berhasil(pembayaran)
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_snap_dibatalkan_expire_ditolak(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap("DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "expire")
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "50000"},
        )

        self.assert_ditolak_tanpa_perubahan(response, pembayaran, sebelum)
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_kesalahan_koneksi_midtrans_ditolak(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap("GAGAL")

        mock_get_client.return_value.transactions.status.side_effect = ConnectionError(
            "Midtrans tidak dapat dihubungi."
        )

        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "50000"},
        )

        self.assert_ditolak_tanpa_perubahan(response, pembayaran, sebelum)
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_snap_berhasil_ditolak(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(
            "BERHASIL",
            waktu_pembayaran=timezone.now() - timedelta(minutes=5),
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.post(
            self.url_pembayaran_tunai,
            {"jumlah_diterima": "50000"},
        )

        self.assert_ditolak_tanpa_perubahan(response, pembayaran, sebelum)
        mock_get_client.assert_not_called()

    def test_finalisasi_tunai_tidak_menimpa_perubahan_bersamaan(self):
        pembayaran = self.buat_pembayaran_tunai("MENUNGGU")

        Pembayaran.objects.filter(id=pembayaran.id).update(
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
            catatan="Diproses oleh kanal lain.",
        )

        jumlah_diperbarui = _finalisasi_pembayaran_tunai(
            pembayaran,
            self.pesanan.total_harga,
            "Catatan pembayaran tunai.",
        )

        self.assertEqual(jumlah_diperbarui, 0)

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertEqual(pembayaran.catatan, "Diproses oleh kanal lain.")

    def test_pembayaran_tunai_menangani_integrity_error_saat_membuat(self):
        with patch.object(
            Pembayaran.objects,
            "get_or_create",
            side_effect=IntegrityError("simulasi race condition"),
        ):
            response = self.client.post(
                self.url_pembayaran_tunai,
                {"jumlah_diterima": "50000"},
            )

        self.assertRedirects(
            response,
            reverse("daftar_pembayaran"),
            fetch_redirect_response=False,
        )
        self.assert_tidak_ada_pesan_sukses(response)
        self.assertFalse(Pembayaran.objects.filter(pesanan=self.pesanan).exists())

    def test_pembayaran_tunai_menangani_operational_error_saat_membaca(self):
        with patch.object(
            Pembayaran.objects,
            "filter",
            side_effect=OperationalError("database sibuk"),
        ):
            response = self.client.post(
                self.url_pembayaran_tunai,
                {"jumlah_diterima": "50000"},
            )

        self.assertRedirects(
            response,
            reverse("daftar_pembayaran"),
            fetch_redirect_response=False,
        )
        self.assert_tidak_ada_pesan_sukses(response)

    def test_pembayaran_tunai_menangani_operational_error_saat_finalisasi(self):
        pembayaran = self.buat_pembayaran_tunai("MENUNGGU")

        with patch(
            "apps.payments.views._finalisasi_pembayaran_tunai",
            side_effect=OperationalError("database sibuk"),
        ):
            response = self.client.post(
                self.url_pembayaran_tunai,
                {"jumlah_diterima": "50000"},
            )

        self.assertRedirects(
            response,
            reverse("daftar_pembayaran"),
            fetch_redirect_response=False,
        )
        self.assert_tidak_ada_pesan_sukses(response)

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")


@override_settings(
    MIDTRANS_SERVER_KEY="server-key-qris-uji",
    MIDTRANS_SNAP_SERVER_KEY="server-key-snap-uji",
)
class MidtransNotificationTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.pesanan = Pesanan.objects.create(
            kode_pesanan="DBP-TEST-NOTIFIKASI",
            nama_pelanggan="Pelanggan Notifikasi",
            jenis_layanan="TAKE_AWAY",
            sumber_pesanan="PELANGGAN",
            status_pesanan="DIKONFIRMASI",
            total_harga=Decimal("50000.00"),
        )

        cls.url_notifikasi = reverse("midtrans_notification")

    def buat_pembayaran_snap(
        self,
        status_pembayaran="MENUNGGU",
        jumlah_bayar=None,
        waktu_pembayaran=None,
    ):
        if jumlah_bayar is None:
            jumlah_bayar = self.pesanan.total_harga

        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="SNAP",
            jumlah_bayar=jumlah_bayar,
            status_pembayaran=status_pembayaran,
            referensi_transaksi="SNAP-REF-NOTIFIKASI",
            url_pembayaran="https://snap.example/notifikasi",
            waktu_pembayaran=waktu_pembayaran,
            catatan="Catatan awal notifikasi.",
        )

    def buat_pembayaran_qris(
        self,
        status_pembayaran="MENUNGGU",
        jumlah_bayar=None,
        waktu_pembayaran=None,
    ):
        if jumlah_bayar is None:
            jumlah_bayar = self.pesanan.total_harga

        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="QRIS",
            jumlah_bayar=jumlah_bayar,
            status_pembayaran=status_pembayaran,
            referensi_transaksi="QRIS-REF-NOTIFIKASI",
            url_qr_code="https://qris.example/notifikasi",
            waktu_pembayaran=waktu_pembayaran,
            catatan="Catatan awal notifikasi QRIS.",
        )

    def snapshot_pembayaran(self, pembayaran):
        pembayaran.refresh_from_db()

        return {
            field.attname: getattr(pembayaran, field.attname)
            for field in Pembayaran._meta.concrete_fields
        }

    def atur_status_midtrans(
        self,
        mock_get_client,
        transaction_status,
        gross_amount=None,
    ):
        if gross_amount is None:
            gross_amount = str(self.pesanan.total_harga)

        mock_get_client.return_value.transactions.status.return_value = {
            "order_id": self.pesanan.kode_pesanan,
            "transaction_status": transaction_status,
            "fraud_status": "accept",
            "gross_amount": gross_amount,
        }

    def hitung_signature(
        self,
        order_id,
        status_code,
        gross_amount,
        server_key,
    ):
        return hashlib.sha512(
            f"{order_id}{status_code}{gross_amount}{server_key}".encode("utf-8")
        ).hexdigest()

    def kirim_notifikasi(
        self,
        transaction_status="settlement",
        gross_amount=None,
        order_id=None,
        status_code="200",
        signature_key=None,
        metode="SNAP",
    ):
        if gross_amount is None:
            gross_amount = str(self.pesanan.total_harga)

        if order_id is None:
            order_id = self.pesanan.kode_pesanan

        if signature_key is None:
            if metode == "SNAP":
                server_key = settings.MIDTRANS_SNAP_SERVER_KEY
            else:
                server_key = settings.MIDTRANS_SERVER_KEY

            signature_key = self.hitung_signature(
                order_id,
                status_code,
                gross_amount,
                server_key,
            )

        return self.client.post(
            self.url_notifikasi,
            data=json.dumps(
                {
                    "order_id": order_id,
                    "status_code": status_code,
                    "gross_amount": gross_amount,
                    "signature_key": signature_key,
                    "transaction_status": transaction_status,
                    "fraud_status": "accept",
                }
            ),
            content_type="application/json",
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_terlambat_setelah_tunai_berhasil_diabaikan(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap()

        Pembayaran.objects.filter(id=pembayaran.id).update(
            metode_pembayaran="TUNAI",
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
            catatan="Pembayaran tunai berhasil disimpan.",
        )

        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_duplikat_berhasil_tidak_memanggil_midtrans(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
        )

        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_berhasil_dengan_signature_invalid_ditolak(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
        )

        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(signature_key="signature-palsu")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_settlement_menandai_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap()
        self.atur_status_midtrans(mock_get_client, "settlement")

        response = self.kirim_notifikasi()

        self.assertEqual(response.status_code, 200)

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertIsNotNone(pembayaran.waktu_pembayaran)
        self.assertIn(
            "berhasil diverifikasi Midtrans",
            pembayaran.catatan,
        )
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_client")
    def test_notifikasi_qris_dengan_signature_valid_menandai_berhasil(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_qris()
        self.atur_status_midtrans(mock_get_client, "settlement")

        response = self.kirim_notifikasi(metode="QRIS")

        self.assertEqual(response.status_code, 200)

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_signature_tidak_valid_ditolak_tanpa_memanggil_midtrans(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap()
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(signature_key="signature-palsu")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_signature_kosong_ditolak_tanpa_memanggil_midtrans(
        self,
        mock_get_client,
    ):
        self.buat_pembayaran_snap()

        response = self.kirim_notifikasi(signature_key="")

        self.assertEqual(response.status_code, 401)
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_client")
    def test_signature_qris_memakai_server_key_yang_salah_ditolak(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_qris()
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(metode="SNAP")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_signature_snap_memakai_server_key_qris_ditolak(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap()
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(metode="QRIS")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_failure_menandai_gagal(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap()
        self.atur_status_midtrans(mock_get_client, "failure")

        response = self.kirim_notifikasi(transaction_status="failure")

        self.assertEqual(response.status_code, 200)

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.status_pembayaran, "GAGAL")
        self.assertIn("failure", pembayaran.catatan)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_nominal_tidak_sama_dengan_total_ditolak(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            jumlah_bayar=Decimal("40000.00"),
        )
        self.atur_status_midtrans(
            mock_get_client,
            "settlement",
            gross_amount="40000.00",
        )

        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(gross_amount="40000.00")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_notifikasi_metode_berubah_saat_verifikasi_diabaikan(
        self,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap()

        def status_berubah(order_id):
            Pembayaran.objects.filter(id=pembayaran.id).update(
                metode_pembayaran="TUNAI",
                status_pembayaran="MENUNGGU",
                catatan="Metode berubah saat verifikasi.",
            )

            return {
                "order_id": order_id,
                "transaction_status": "settlement",
                "fraud_status": "accept",
                "gross_amount": str(self.pesanan.total_harga),
            }

        mock_get_client.return_value.transactions.status.side_effect = (
            status_berubah
        )

        response = self.kirim_notifikasi()

        self.assertEqual(response.status_code, 200)

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.metode_pembayaran, "TUNAI")
        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(
            pembayaran.catatan,
            "Metode berubah saat verifikasi.",
        )
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_menunggu_settlement_menandai_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        self.atur_status_midtrans(mock_get_client, "settlement")

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertIsNotNone(pembayaran.waktu_pembayaran)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_gagal_settlement_menandai_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="GAGAL")
        self.atur_status_midtrans(mock_get_client, "settlement")

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertIsNotNone(pembayaran.waktu_pembayaran)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_settlement_menandai_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "settlement")

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertIsNotNone(pembayaran.waktu_pembayaran)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_gagal_pending_tetap_gagal(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="GAGAL")
        self.atur_status_midtrans(mock_get_client, "pending")
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(transaction_status="pending")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_pending_tetap_dibatalkan(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "pending")
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(transaction_status="pending")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_berhasil_pending_tetap_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(transaction_status="pending")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_berhasil_expire_tetap_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(transaction_status="expire")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_tunai_berhasil_webhook_terlambat_tetap_tunai(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        Pembayaran.objects.filter(id=pembayaran.id).update(
            metode_pembayaran="TUNAI",
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
            catatan="Pembayaran tunai berhasil disimpan.",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_cas_gagal_jika_total_pesanan_berubah_sebelum_update(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        sebelum = self.snapshot_pembayaran(pembayaran)

        def ubah_total(order_id):
            Pesanan.objects.filter(id=self.pesanan.id).update(
                total_harga=Decimal("60000.00")
            )
            return {
                "order_id": order_id,
                "transaction_status": "settlement",
                "fraud_status": "accept",
                "gross_amount": str(self.pesanan.total_harga),
            }

        mock_get_client.return_value.transactions.status.side_effect = ubah_total

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 400)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(pembayaran.metode_pembayaran, "SNAP")
        self.assertEqual(pembayaran.jumlah_bayar, sebelum["jumlah_bayar"])

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_cas_gagal_jika_status_pesanan_berubah_sebelum_update(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        sebelum = self.snapshot_pembayaran(pembayaran)

        def ubah_status(order_id):
            Pesanan.objects.filter(id=self.pesanan.id).update(
                status_pesanan="DIBATALKAN"
            )
            return {
                "order_id": order_id,
                "transaction_status": "settlement",
                "fraud_status": "accept",
                "gross_amount": str(self.pesanan.total_harga),
            }

        mock_get_client.return_value.transactions.status.side_effect = ubah_status

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_settlement_duplikat_idempotent(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        self.atur_status_midtrans(mock_get_client, "settlement")

        response1 = self.kirim_notifikasi(transaction_status="settlement")
        self.assertEqual(response1.status_code, 200)

        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")

        mock_get_client.reset_mock()
        response2 = self.kirim_notifikasi(transaction_status="settlement")
        self.assertEqual(response2.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_pending_terlambat_tidak_menurunkan_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="BERHASIL",
            waktu_pembayaran=timezone.now(),
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.kirim_notifikasi(transaction_status="pending")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_cas_gagal_tidak_dipaksa_update_alternatif(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        sebelum = self.snapshot_pembayaran(pembayaran)

        def ubah_status_pesanan(order_id):
            Pesanan.objects.filter(id=self.pesanan.id).update(
                status_pesanan="DIBATALKAN"
            )
            return {
                "order_id": order_id,
                "transaction_status": "settlement",
                "fraud_status": "accept",
                "gross_amount": str(self.pesanan.total_harga),
            }

        mock_get_client.return_value.transactions.status.side_effect = ubah_status_pesanan

        response = self.kirim_notifikasi(transaction_status="settlement")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot_pembayaran(pembayaran), sebelum)

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_konkurensi_webhook_interleaving_settlement_duplikat(self, mock_get_client):
        # Deterministik: simulasi interleaving settlement duplikat.
        # Keterbatasan SQLite: tidak membuktikan race multi-thread produksi.
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        self.atur_status_midtrans(mock_get_client, "settlement")

        r1 = self.kirim_notifikasi(transaction_status="settlement")
        self.assertEqual(r1.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        waktu_pertama = pembayaran.waktu_pembayaran

        mock_get_client.reset_mock()
        r2 = self.kirim_notifikasi(transaction_status="settlement")
        self.assertEqual(r2.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertEqual(pembayaran.waktu_pembayaran, waktu_pertama)
        mock_get_client.assert_not_called()



    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_deny_tetap_dibatalkan(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "deny")

        response = self.kirim_notifikasi(transaction_status="deny")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "DIBATALKAN")

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_expire_tetap_dibatalkan(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "expire")

        response = self.kirim_notifikasi(transaction_status="expire")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "DIBATALKAN")

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_cancel_tetap_dibatalkan(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "cancel")

        response = self.kirim_notifikasi(transaction_status="cancel")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "DIBATALKAN")

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_failure_tetap_dibatalkan(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "failure")

        response = self.kirim_notifikasi(transaction_status="failure")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "DIBATALKAN")

    @patch("apps.payments.views.get_midtrans_snap_client")
    def test_dibatalkan_capture_menandai_berhasil(self, mock_get_client):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="DIBATALKAN")
        self.atur_status_midtrans(mock_get_client, "capture")

        response = self.kirim_notifikasi(transaction_status="capture")

        self.assertEqual(response.status_code, 200)
        pembayaran.refresh_from_db()
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertIsNotNone(pembayaran.waktu_pembayaran)



class PembayaranSnapPelangganTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.pesanan = Pesanan.objects.create(
            kode_pesanan="DBP-TEST-SNAP-PELANGGAN",
            nama_pelanggan="Pelanggan SNAP",
            jenis_layanan="TAKE_AWAY",
            sumber_pesanan="PELANGGAN",
            status_pesanan="DIKONFIRMASI",
            total_harga=Decimal("50000.00"),
        )

        cls.url_snap = reverse(
            "pembayaran_snap_pelanggan",
            args=[cls.pesanan.token_pelanggan],
        )

        cls.url_status = reverse(
            "status_pesanan_pelanggan",
            args=[cls.pesanan.token_pelanggan],
        )

    def buat_pembayaran_snap(
        self,
        status_pembayaran="MENUNGGU",
        url_pembayaran="https://snap.example/lama",
        referensi_transaksi="SNAP-REF-LAMA",
        jumlah_bayar=None,
    ):
        if jumlah_bayar is None:
            jumlah_bayar = self.pesanan.total_harga

        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="SNAP",
            jumlah_bayar=jumlah_bayar,
            status_pembayaran=status_pembayaran,
            referensi_transaksi=referensi_transaksi,
            url_pembayaran=url_pembayaran,
            catatan="Catatan awal SNAP.",
        )

    def buat_pembayaran_metode_lain(
        self,
        metode_pembayaran,
        status_pembayaran="MENUNGGU",
    ):
        return Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran=metode_pembayaran,
            jumlah_bayar=self.pesanan.total_harga,
            status_pembayaran=status_pembayaran,
            referensi_transaksi=f"{metode_pembayaran}-REF-LAMA",
            catatan="Catatan awal metode lain.",
        )

    def snapshot_pembayaran(self, pembayaran):
        pembayaran.refresh_from_db()

        return {
            field.attname: getattr(pembayaran, field.attname)
            for field in Pembayaran._meta.concrete_fields
        }

    def respons_snap(
        self,
        redirect_url="https://snap.example/baru",
        token="SNAP-TOKEN-BARU",
    ):
        return {
            "redirect_url": redirect_url,
            "token": token,
        }

    def atur_status_midtrans(
        self,
        mock_get_client,
        transaction_status,
        order_id=None,
        gross_amount=None,
    ):
        if order_id is None:
            order_id = self.pesanan.kode_pesanan

        if gross_amount is None:
            gross_amount = str(self.pesanan.total_harga)

        mock_get_client.return_value.transactions.status.return_value = {
            "order_id": order_id,
            "transaction_status": transaction_status,
            "gross_amount": gross_amount,
        }

    def assert_tidak_ada_pesan_sukses(self, response):
        self.assertNotIn(
            "success",
            [
                message.level_tag
                for message in get_messages(response.wsgi_request)
            ],
        )

    def assert_ditolak_tanpa_transaksi_baru(self, response):
        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        self.assert_tidak_ada_pesan_sukses(response)
        self.assertFalse(
            Pembayaran.objects.filter(pesanan=self.pesanan).exists()
        )

    def assert_ditolak_dengan_pembayaran_tetap(
        self,
        response,
        pembayaran,
        sebelum,
    ):
        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        self.assert_tidak_ada_pesan_sukses(response)
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )

    def _uji_snap_final_diizinkan(
        self,
        status_pembayaran,
        transaction_status,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran=status_pembayaran,
        )
        respons = self.respons_snap()

        with patch(
            "apps.payments.views.get_midtrans_snap_client"
        ) as mock_get_client, patch(
            "apps.payments.views.create_snap_transaction"
        ) as mock_create:

            self.atur_status_midtrans(
                mock_get_client,
                transaction_status,
            )

            mock_create.return_value = respons

            response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            respons["redirect_url"],
            fetch_redirect_response=False,
        )

        mock_create.assert_called_once()

        _, kwargs = mock_create.call_args

        self.assertEqual(kwargs["order_id"], self.pesanan.kode_pesanan)
        self.assertEqual(kwargs["amount"], self.pesanan.total_harga)
        self.assertEqual(
            kwargs["customer_name"],
            self.pesanan.nama_pelanggan,
        )

        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )
        mock_get_client.return_value.transactions.cancel.assert_not_called()

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.metode_pembayaran, "SNAP")
        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(pembayaran.jumlah_bayar, self.pesanan.total_harga)
        self.assertEqual(
            pembayaran.referensi_transaksi,
            respons["token"],
        )
        self.assertEqual(
            pembayaran.url_pembayaran,
            respons["redirect_url"],
        )
        self.assertIsNone(pembayaran.waktu_pembayaran)
        self.assertEqual(
            pembayaran.catatan,
            "Pembayaran mandiri melalui Midtrans Snap.",
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_snap_menunggu_dengan_url_tidak_membuat_transaksi_baru(
        self,
        mock_create,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="MENUNGGU",
            url_pembayaran="https://snap.example/lama",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            "https://snap.example/lama",
            fetch_redirect_response=False,
        )
        mock_create.assert_not_called()
        mock_get_client.assert_not_called()
        self.assertEqual(
            self.snapshot_pembayaran(pembayaran),
            sebelum,
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_snap_menunggu_tanpa_url_tidak_membuat_transaksi_baru(
        self,
        mock_create,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="MENUNGGU",
            url_pembayaran="",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        response = self.client.get(self.url_snap)

        self.assert_ditolak_dengan_pembayaran_tetap(
            response,
            pembayaran,
            sebelum,
        )
        mock_create.assert_not_called()
        mock_get_client.assert_not_called()
        self.assertEqual(
            Pembayaran.objects.filter(pesanan=self.pesanan).count(),
            1,
        )

    def test_snap_gagal_deny_membuat_transaksi_baru(self):
        self._uji_snap_final_diizinkan("GAGAL", "deny")

    def test_snap_gagal_expire_membuat_transaksi_baru(self):
        self._uji_snap_final_diizinkan("GAGAL", "expire")

    def test_snap_gagal_cancel_membuat_transaksi_baru(self):
        self._uji_snap_final_diizinkan("GAGAL", "cancel")

    def test_snap_gagal_failure_membuat_transaksi_baru(self):
        self._uji_snap_final_diizinkan("GAGAL", "failure")

    def test_snap_dibatalkan_cancel_membuat_transaksi_baru(self):
        self._uji_snap_final_diizinkan("DIBATALKAN", "cancel")

    def test_snap_gagal_status_tidak_final_tidak_membuat_transaksi_baru(self):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="GAGAL",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        for transaction_status in [
            "pending",
            "settlement",
            "capture",
            None,
            123,
            "authorize",
            "",
        ]:

            with self.subTest(transaction_status=transaction_status):

                with patch(
                    "apps.payments.views.get_midtrans_snap_client"
                ) as mock_get_client, patch(
                    "apps.payments.views.create_snap_transaction"
                ) as mock_create:

                    self.atur_status_midtrans(
                        mock_get_client,
                        transaction_status,
                    )

                    response = self.client.get(self.url_snap)

                self.assert_ditolak_dengan_pembayaran_tetap(
                    response,
                    pembayaran,
                    sebelum,
                )
                mock_create.assert_not_called()
                mock_get_client.return_value.transactions.status.assert_called_once_with(
                    self.pesanan.kode_pesanan
                )

    def test_snap_dibatalkan_status_selain_cancel_tidak_membuat_transaksi_baru(
        self,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="DIBATALKAN",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        for transaction_status in [
            "deny",
            "expire",
            "failure",
            "pending",
            "settlement",
            "capture",
            None,
            123,
            "",
        ]:

            with self.subTest(transaction_status=transaction_status):

                with patch(
                    "apps.payments.views.get_midtrans_snap_client"
                ) as mock_get_client, patch(
                    "apps.payments.views.create_snap_transaction"
                ) as mock_create:

                    self.atur_status_midtrans(
                        mock_get_client,
                        transaction_status,
                    )

                    response = self.client.get(self.url_snap)

                self.assert_ditolak_dengan_pembayaran_tetap(
                    response,
                    pembayaran,
                    sebelum,
                )
                mock_create.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_snap_gagal_kesalahan_status_api_tidak_membuat_transaksi_baru(
        self,
        mock_create,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="GAGAL",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        mock_get_client.return_value.transactions.status.side_effect = ConnectionError(
            "Midtrans tidak dapat dihubungi."
        )

        response = self.client.get(self.url_snap)

        self.assert_ditolak_dengan_pembayaran_tetap(
            response,
            pembayaran,
            sebelum,
        )
        mock_create.assert_not_called()
        mock_get_client.return_value.transactions.status.assert_called_once_with(
            self.pesanan.kode_pesanan
        )

    def test_snap_gagal_status_api_tidak_valid_tidak_membuat_transaksi_baru(
        self,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="GAGAL",
        )
        sebelum = self.snapshot_pembayaran(pembayaran)

        kasus = [
            (
                "order_id_tidak_cocok",
                {
                    "order_id": "ORDER-LAIN",
                    "transaction_status": "expire",
                    "gross_amount": str(self.pesanan.total_harga),
                },
            ),
            (
                "nominal_tidak_cocok",
                {
                    "order_id": self.pesanan.kode_pesanan,
                    "transaction_status": "expire",
                    "gross_amount": "40000.00",
                },
            ),
            ("bukan_dict", "bukan dict"),
        ]

        for nama_kasus, respons_status in kasus:

            with self.subTest(kasus=nama_kasus):

                with patch(
                    "apps.payments.views.get_midtrans_snap_client"
                ) as mock_get_client, patch(
                    "apps.payments.views.create_snap_transaction"
                ) as mock_create:

                    mock_get_client.return_value.transactions.status.return_value = (
                        respons_status
                    )

                    response = self.client.get(self.url_snap)

                self.assert_ditolak_dengan_pembayaran_tetap(
                    response,
                    pembayaran,
                    sebelum,
                )
                mock_create.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_tanpa_pembayaran_membuat_transaksi_snap_baru(
        self,
        mock_create,
        mock_get_client,
    ):
        respons = self.respons_snap()
        mock_create.return_value = respons

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            respons["redirect_url"],
            fetch_redirect_response=False,
        )

        mock_create.assert_called_once()
        mock_get_client.assert_not_called()

        _, kwargs = mock_create.call_args

        self.assertEqual(kwargs["order_id"], self.pesanan.kode_pesanan)
        self.assertEqual(kwargs["amount"], self.pesanan.total_harga)
        self.assertEqual(
            kwargs["customer_name"],
            self.pesanan.nama_pelanggan,
        )
        self.assertIn(self.url_status, kwargs["finish_url"])

        pembayaran = Pembayaran.objects.get(pesanan=self.pesanan)

        self.assertEqual(pembayaran.metode_pembayaran, "SNAP")
        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(pembayaran.jumlah_bayar, self.pesanan.total_harga)
        self.assertEqual(
            pembayaran.referensi_transaksi,
            respons["token"],
        )
        self.assertEqual(
            pembayaran.url_pembayaran,
            respons["redirect_url"],
        )
        self.assertIsNone(pembayaran.waktu_pembayaran)
        self.assertEqual(
            pembayaran.catatan,
            "Pembayaran mandiri melalui Midtrans Snap.",
        )

    def test_respons_snap_tidak_valid_tidak_menyimpan(self):
        kasus = [
            ("none", None),
            ("bukan_dict", "bukan dict"),
            ("tanpa_redirect_url", {"token": "SNAP-TOKEN"}),
            (
                "tanpa_token",
                {"redirect_url": "https://snap.example/baru"},
            ),
            (
                "redirect_url_kosong",
                {"redirect_url": "", "token": "SNAP-TOKEN"},
            ),
            (
                "token_kosong",
                {"redirect_url": "https://snap.example/baru", "token": ""},
            ),
            (
                "redirect_url_bukan_string",
                {"redirect_url": 123, "token": "SNAP-TOKEN"},
            ),
            (
                "token_bukan_string",
                {"redirect_url": "https://snap.example/baru", "token": 123},
            ),
            (
                "redirect_url_spasi",
                {"redirect_url": "   ", "token": "SNAP-TOKEN"},
            ),
        ]

        for nama_kasus, respons in kasus:

            with self.subTest(kasus=nama_kasus):

                with patch(
                    "apps.payments.views.get_midtrans_snap_client"
                ) as mock_get_client, patch(
                    "apps.payments.views.create_snap_transaction"
                ) as mock_create:

                    mock_create.return_value = respons

                    response = self.client.get(self.url_snap)

                self.assert_ditolak_tanpa_transaksi_baru(response)
                mock_create.assert_called_once()
                mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_kegagalan_create_snap_tidak_menyimpan(
        self,
        mock_create,
        mock_get_client,
    ):
        mock_create.side_effect = ConnectionError(
            "Midtrans tidak dapat dihubungi."
        )

        response = self.client.get(self.url_snap)

        self.assert_ditolak_tanpa_transaksi_baru(response)
        mock_create.assert_called_once()
        mock_get_client.assert_not_called()

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_insert_unik_race_saat_create_snap_tidak_menimpa_pemenang(
        self,
        mock_create,
        mock_get_client,
    ):
        respons_loser = self.respons_snap(
            redirect_url="https://snap.example/loser",
            token="SNAP-TOKEN-LOSER",
        )

        def buat_pemenang(**kwargs):
            Pembayaran.objects.create(
                pesanan=self.pesanan,
                metode_pembayaran="SNAP",
                jumlah_bayar=self.pesanan.total_harga,
                status_pembayaran="MENUNGGU",
                referensi_transaksi="SNAP-TOKEN-PEMENANG",
                url_pembayaran="https://snap.example/pemenang",
                catatan="Pembayaran pemenang.",
            )

            return respons_loser

        mock_create.side_effect = buat_pemenang

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        mock_create.assert_called_once()
        mock_get_client.assert_not_called()

        self.assertEqual(
            Pembayaran.objects.filter(pesanan=self.pesanan).count(),
            1,
        )

        pembayaran = Pembayaran.objects.get(pesanan=self.pesanan)

        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(
            pembayaran.referensi_transaksi,
            "SNAP-TOKEN-PEMENANG",
        )
        self.assertEqual(
            pembayaran.url_pembayaran,
            "https://snap.example/pemenang",
        )
        self.assertEqual(
            pembayaran.catatan,
            "Pembayaran pemenang.",
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_insert_unik_race_dengan_tunai_berhasil_tidak_menimpa(
        self,
        mock_create,
        mock_get_client,
    ):
        def buat_tunai_berhasil(**kwargs):
            Pembayaran.objects.create(
                pesanan=self.pesanan,
                metode_pembayaran="TUNAI",
                jumlah_bayar=self.pesanan.total_harga,
                status_pembayaran="BERHASIL",
                waktu_pembayaran=timezone.now(),
                catatan="Tunai berhasil.",
            )

            return self.respons_snap()

        mock_create.side_effect = buat_tunai_berhasil

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        self.assertIn(
            "success",
            [
                message.level_tag
                for message in get_messages(response.wsgi_request)
            ],
        )
        mock_create.assert_called_once()

        pembayaran = Pembayaran.objects.get(pesanan=self.pesanan)

        self.assertEqual(pembayaran.metode_pembayaran, "TUNAI")
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertEqual(pembayaran.catatan, "Tunai berhasil.")

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_insert_unik_race_dengan_qris_tidak_menimpa(
        self,
        mock_create,
        mock_get_client,
    ):
        def buat_qris(**kwargs):
            Pembayaran.objects.create(
                pesanan=self.pesanan,
                metode_pembayaran="QRIS",
                jumlah_bayar=self.pesanan.total_harga,
                status_pembayaran="MENUNGGU",
                referensi_transaksi="QRIS-REF-PEMENANG",
                url_qr_code="https://qris.example/pemenang",
                catatan="QRIS pemenang.",
            )

            return self.respons_snap()

        mock_create.side_effect = buat_qris

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        mock_create.assert_called_once()

        pembayaran = Pembayaran.objects.get(pesanan=self.pesanan)

        self.assertEqual(pembayaran.metode_pembayaran, "QRIS")
        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(
            pembayaran.url_qr_code,
            "https://qris.example/pemenang",
        )
        self.assertEqual(pembayaran.catatan, "QRIS pemenang.")

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_cas_konflik_saat_create_snap_mengarahkan_ke_pemenang(
        self,
        mock_create,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="GAGAL",
        )

        self.atur_status_midtrans(mock_get_client, "expire")

        def buat_pemenang(**kwargs):
            Pembayaran.objects.filter(id=pembayaran.id).update(
                status_pembayaran="MENUNGGU",
                referensi_transaksi="SNAP-TOKEN-PEMENANG",
                url_pembayaran="https://snap.example/pemenang",
                catatan="Pembayaran pemenang.",
            )

            return self.respons_snap(
                redirect_url="https://snap.example/loser",
                token="SNAP-TOKEN-LOSER",
            )

        mock_create.side_effect = buat_pemenang

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        mock_create.assert_called_once()

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")
        self.assertEqual(
            pembayaran.referensi_transaksi,
            "SNAP-TOKEN-PEMENANG",
        )
        self.assertEqual(
            pembayaran.url_pembayaran,
            "https://snap.example/pemenang",
        )
        self.assertEqual(
            pembayaran.catatan,
            "Pembayaran pemenang.",
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_cas_tidak_diulang_setelah_konflik(
        self,
        mock_create,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="GAGAL",
        )

        self.atur_status_midtrans(mock_get_client, "expire")

        def buat_pemenang(**kwargs):
            Pembayaran.objects.filter(id=pembayaran.id).update(
                status_pembayaran="MENUNGGU",
                referensi_transaksi="SNAP-TOKEN-PEMENANG",
                url_pembayaran="https://snap.example/pemenang",
                catatan="Pembayaran pemenang.",
            )

            return self.respons_snap()

        mock_create.side_effect = buat_pemenang

        with CaptureQueriesContext(connection) as queries:

            response = self.client.get(self.url_snap)

        update_pembayaran = [
            query["sql"]
            for query in queries.captured_queries
            if query["sql"].lstrip().upper().startswith("UPDATE")
            and "PAYMENTS_PEMBAYARAN" in query["sql"].upper()
        ]

        self.assertEqual(len(update_pembayaran), 2)
        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )

    @patch("apps.payments.views.get_midtrans_snap_client")
    @patch("apps.payments.views.create_snap_transaction")
    def test_cas_konflik_dengan_tunai_berhasil_tidak_menimpa(
        self,
        mock_create,
        mock_get_client,
    ):
        pembayaran = self.buat_pembayaran_snap(
            status_pembayaran="GAGAL",
        )

        self.atur_status_midtrans(mock_get_client, "expire")

        def ubah_menjadi_tunai(**kwargs):
            Pembayaran.objects.filter(id=pembayaran.id).update(
                metode_pembayaran="TUNAI",
                status_pembayaran="BERHASIL",
                url_pembayaran="",
                catatan="Tunai berhasil.",
                waktu_pembayaran=timezone.now(),
            )

            return self.respons_snap()

        mock_create.side_effect = ubah_menjadi_tunai

        response = self.client.get(self.url_snap)

        self.assertRedirects(
            response,
            self.url_status,
            fetch_redirect_response=False,
        )
        self.assertIn(
            "success",
            [
                message.level_tag
                for message in get_messages(response.wsgi_request)
            ],
        )
        mock_create.assert_called_once()

        pembayaran.refresh_from_db()

        self.assertEqual(pembayaran.metode_pembayaran, "TUNAI")
        self.assertEqual(pembayaran.status_pembayaran, "BERHASIL")
        self.assertEqual(pembayaran.catatan, "Tunai berhasil.")

    def _uji_konflik_cas(self, perubahan):
        pembayaran = self.buat_pembayaran_snap(status_pembayaran="GAGAL")
        pemenang = self.respons_snap(
            redirect_url="https://snap.example/pemenang",
            token="SNAP-TOKEN-PEMENANG",
        )

        with patch(
            "apps.payments.views.get_midtrans_snap_client"
        ) as mock_get_client, patch(
            "apps.payments.views.create_snap_transaction"
        ) as mock_create:
            self.atur_status_midtrans(mock_get_client, "expire")

            def buat_transaksi(**kwargs):
                perubahan(pembayaran)
                return pemenang

            mock_create.side_effect = buat_transaksi
            response = self.client.get(self.url_snap)

        pembayaran.refresh_from_db()
        self.assertRedirects(response, self.url_status, fetch_redirect_response=False)
        self.assertNotEqual(pembayaran.referensi_transaksi, pemenang["token"])
        mock_create.assert_called_once()

    def test_cas_gagal_jika_pesanan_id_berubah(self):
        pesanan_lain = Pesanan.objects.create(
            kode_pesanan="DBP-TEST-SNAP-LAIN-ID",
            nama_pelanggan="Pelanggan Lain",
            jenis_layanan="TAKE_AWAY",
            sumber_pesanan="PELANGGAN",
            status_pesanan="DIKONFIRMASI",
            total_harga=self.pesanan.total_harga,
        )
        self._uji_konflik_cas(
            lambda pembayaran: Pembayaran.objects.filter(id=pembayaran.id).update(
                pesanan_id=pesanan_lain.id
            )
        )

    def test_cas_gagal_jika_url_lama_berubah(self):
        self._uji_konflik_cas(
            lambda pembayaran: Pembayaran.objects.filter(id=pembayaran.id).update(
                url_pembayaran="https://snap.example/lain"
            )
        )

    def test_cas_gagal_jika_referensi_berubah(self):
        self._uji_konflik_cas(
            lambda pembayaran: Pembayaran.objects.filter(id=pembayaran.id).update(
                referensi_transaksi="REF-LAIN"
            )
        )

    def test_cas_gagal_jika_status_pesanan_berubah(self):
        self._uji_konflik_cas(
            lambda pembayaran: Pesanan.objects.filter(id=pembayaran.pesanan_id).update(
                status_pesanan="DIBATALKAN"
            )
        )

    def test_cas_gagal_jika_total_harga_berubah(self):
        self._uji_konflik_cas(
            lambda pembayaran: Pesanan.objects.filter(id=pembayaran.pesanan_id).update(
                total_harga=Decimal("60000.00")
            )
        )

    def test_redirect_snap_ditolak_jika_nominal_berbeda(self):
        self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        Pesanan.objects.filter(id=self.pesanan.id).update(total_harga=Decimal("60000.00"))
        with patch("apps.payments.views.create_snap_transaction") as mock_create:
            response = self.client.get(self.url_snap)
        self.assertRedirects(response, self.url_status, fetch_redirect_response=False)
        mock_create.assert_not_called()

    def test_redirect_snap_ditolak_jika_status_pesanan_tidak_diizinkan(self):
        self.buat_pembayaran_snap(status_pembayaran="MENUNGGU")
        Pesanan.objects.filter(id=self.pesanan.id).update(status_pesanan="DIBATALKAN")
        with patch("apps.payments.views.create_snap_transaction") as mock_create:
            response = self.client.get(self.url_snap)
        self.assertRedirects(response, self.url_status, fetch_redirect_response=False)
        mock_create.assert_not_called()

    def test_redirect_hasil_baru_ditolak_jika_url_beda(self):
        from apps.payments.views import _redirect_snap_terbaru

        def ubah_url(request, pesanan, expected_redirect_url=None):
            Pembayaran.objects.filter(pesanan=pesanan).update(
                url_pembayaran="https://snap.example/pemenang"
            )
            return _redirect_snap_terbaru(request, pesanan, expected_redirect_url)

        with patch(
            "apps.payments.views.create_snap_transaction",
            return_value=self.respons_snap(),
        ), patch(
            "apps.payments.views._redirect_snap_terbaru",
            side_effect=ubah_url,
        ):
            response = self.client.get(self.url_snap)
        self.assertRedirects(response, self.url_status, fetch_redirect_response=False)
        self.assertEqual(
            Pembayaran.objects.get(pesanan=self.pesanan).url_pembayaran,
            "https://snap.example/pemenang",
        )

    def test_redirect_hasil_baru_ditolak_jika_nominal_berubah(self):
        from apps.payments.views import _redirect_snap_terbaru

        def ubah_nominal(request, pesanan, expected_redirect_url=None):
            Pesanan.objects.filter(id=pesanan.id).update(total_harga=Decimal("60000.00"))
            return _redirect_snap_terbaru(request, pesanan, expected_redirect_url)

        with patch(
            "apps.payments.views.create_snap_transaction",
            return_value=self.respons_snap(),
        ), patch(
            "apps.payments.views._redirect_snap_terbaru",
            side_effect=ubah_nominal,
        ):
            response = self.client.get(self.url_snap)
        self.assertRedirects(response, self.url_status, fetch_redirect_response=False)
        self.assertNotEqual(
            Pembayaran.objects.get(pesanan=self.pesanan).jumlah_bayar,
            Decimal("60000.00"),
        )

    def test_redirect_hasil_baru_ditolak_jika_status_berubah(self):
        from apps.payments.views import _redirect_snap_terbaru

        def ubah_status(request, pesanan, expected_redirect_url=None):
            Pesanan.objects.filter(id=pesanan.id).update(status_pesanan="DIBATALKAN")
            return _redirect_snap_terbaru(request, pesanan, expected_redirect_url)

        with patch(
            "apps.payments.views.create_snap_transaction",
            return_value=self.respons_snap(),
        ), patch(
            "apps.payments.views._redirect_snap_terbaru",
            side_effect=ubah_status,
        ):
            response = self.client.get(self.url_snap)
        self.assertRedirects(response, self.url_status, fetch_redirect_response=False)
        pembayaran = Pembayaran.objects.get(pesanan=self.pesanan)
        self.assertEqual(pembayaran.status_pembayaran, "MENUNGGU")

    def test_pembayaran_metode_lain_dan_berhasil_tidak_ditimpa(self):
        kasus = [
            ("TUNAI", "MENUNGGU"),
            ("QRIS", "MENUNGGU"),
            ("SNAP", "BERHASIL"),
            ("TUNAI", "BERHASIL"),
        ]

        for metode_pembayaran, status_pembayaran in kasus:

            with self.subTest(
                metode_pembayaran=metode_pembayaran,
                status_pembayaran=status_pembayaran,
            ):

                Pembayaran.objects.filter(pesanan=self.pesanan).delete()

                pembayaran = self.buat_pembayaran_metode_lain(
                    metode_pembayaran,
                    status_pembayaran,
                )
                sebelum = self.snapshot_pembayaran(pembayaran)

                with patch(
                    "apps.payments.views.get_midtrans_snap_client"
                ) as mock_get_client, patch(
                    "apps.payments.views.create_snap_transaction"
                ) as mock_create:

                    response = self.client.get(self.url_snap)

                self.assertRedirects(
                    response,
                    self.url_status,
                    fetch_redirect_response=False,
                )
                mock_create.assert_not_called()
                mock_get_client.assert_not_called()
                self.assertEqual(
                    self.snapshot_pembayaran(pembayaran),
                    sebelum,
                )
                list(get_messages(response.wsgi_request))
class StatusPesananPelangganSnapTests(TestCase):

    def setUp(self):
        self.pesanan = Pesanan.objects.create(
            kode_pesanan="ORD-STATUS-001",
            nama_pelanggan="Budi",
            jenis_layanan="DINE_IN",
            sumber_pesanan="PELANGGAN",
            status_pesanan="DIKONFIRMASI",
            total_harga=Decimal("15000"),
        )
        self.pembayaran = Pembayaran.objects.create(
            pesanan=self.pesanan,
            metode_pembayaran="SNAP",
            status_pembayaran="BERHASIL",
            jumlah_bayar=Decimal("15000"),
            referensi_transaksi="token-snap-status-001",
            url_pembayaran="",
            waktu_pembayaran=timezone.now(),
        )
        self.url_status = reverse(
            "status_pesanan_pelanggan",
            kwargs={"token": self.pesanan.token_pelanggan},
        )

    def test_status_page_shows_berhasil_and_no_buttons(self):
        response = self.client.get(self.url_status)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pembayaran Berhasil")
        self.assertNotContains(response, "Bayar Sekarang")
        self.assertNotContains(response, "Lanjutkan Pembayaran")
