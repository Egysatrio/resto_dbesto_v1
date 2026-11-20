from decimal import Decimal

from django.db import models

from apps.orders.models import Pesanan


class Pembayaran(models.Model):

    METODE_PEMBAYARAN_CHOICES = [
        ("TUNAI", "Tunai"),
        ("QRIS", "QRIS"),
        ("OVO", "OVO"),
        ("DANA", "DANA"),
        ("GOPAY", "GoPay"),
        ("LINKAJA", "LinkAja"),
        ("SHOPEEPAY", "ShopeePay"),
        ("BANK_TRANSFER", "Bank Transfer"),
        ("SNAP", "Midtrans Snap"),
    ]

    STATUS_PEMBAYARAN_CHOICES = [
        ("MENUNGGU", "Menunggu"),
        ("BERHASIL", "Berhasil"),
        ("GAGAL", "Gagal"),
        ("DIBATALKAN", "Dibatalkan"),
    ]

    pesanan = models.OneToOneField(
        Pesanan,
        on_delete=models.PROTECT,
        related_name="pembayaran",
    )

    metode_pembayaran = models.CharField(
        max_length=20,
        choices=METODE_PEMBAYARAN_CHOICES,
    )

    jumlah_bayar = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    status_pembayaran = models.CharField(
        max_length=20,
        choices=STATUS_PEMBAYARAN_CHOICES,
        default="MENUNGGU",
    )

    referensi_transaksi = models.CharField(
        max_length=100,
        blank=True,
    )

    # URL QR Code dari Midtrans
    url_qr_code = models.URLField(
        max_length=500,
        blank=True,
        default="",
    )

    # URL pembayaran Midtrans Snap
    url_pembayaran = models.URLField(
        max_length=500,
        blank=True,
        default="",
    )

    waktu_pembayaran = models.DateTimeField(
        null=True,
        blank=True,
    )

    catatan = models.TextField(
        blank=True,
    )

    def __str__(self):
        return f"{self.pesanan.kode_pesanan} - {self.metode_pembayaran}"
