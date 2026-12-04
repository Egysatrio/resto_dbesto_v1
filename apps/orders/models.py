import uuid
from decimal import Decimal

from django.db import models

from apps.accounts.models import JadwalShift, ShiftKasir
from apps.menus.models import Menu


class Meja(models.Model):

    STATUS_MEJA_CHOICES = [
        ("KOSONG", "Kosong"),
        ("TERISI", "Terisi"),
        ("PERLU_DIBERSIHKAN", "Perlu Dibersihkan"),
    ]

    nomor = models.PositiveIntegerField(unique=True)

    status_aktif = models.BooleanField(default=True)

    status_meja = models.CharField(
        max_length=30,
        choices=STATUS_MEJA_CHOICES,
        default="KOSONG",
    )

    qr_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    def __str__(self):
        return f"Meja {self.nomor}"


class Pesanan(models.Model):

    JENIS_LAYANAN_CHOICES = [
        ("DINE_IN", "Dine In"),
        ("TAKE_AWAY", "Take Away"),
    ]

    SUMBER_PESANAN_CHOICES = [
        ("KASIR", "Kasir"),
        ("PELANGGAN", "Pelanggan"),
    ]

    STATUS_PESANAN_CHOICES = [
        ("MENUNGGU_KONFIRMASI", "Menunggu Konfirmasi"),
        ("DIKONFIRMASI", "Dikonfirmasi"),
        ("DIPROSES", "Diproses"),
        ("SELESAI", "Selesai"),
        ("DIBATALKAN", "Dibatalkan"),
    ]

    kode_pesanan = models.CharField(
        max_length=30,
        unique=True,
    )
    token_pelanggan = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    nama_pelanggan = models.CharField(
        max_length=100,
    )

    jenis_layanan = models.CharField(
        max_length=20,
        choices=JENIS_LAYANAN_CHOICES,
    )

    sumber_pesanan = models.CharField(
        max_length=20,
        choices=SUMBER_PESANAN_CHOICES,
        default="KASIR",
    )

    meja = models.ForeignKey(
        Meja,
        on_delete=models.PROTECT,
        related_name="pesanan",
        blank=True,
        null=True,
    )

    shift_kasir = models.ForeignKey(
        ShiftKasir,
        on_delete=models.PROTECT,
        related_name="pesanan",
        blank=True,
        null=True,
    )

    jadwal_shift = models.ForeignKey(
        JadwalShift,
        on_delete=models.PROTECT,
        related_name="pesanan",
        blank=True,
        null=True,
    )

    status_pesanan = models.CharField(
        max_length=30,
        choices=STATUS_PESANAN_CHOICES,
        default="MENUNGGU_KONFIRMASI",
    )

    total_harga = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    waktu_pesanan = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return self.kode_pesanan


class DetailPesanan(models.Model):

    pesanan = models.ForeignKey(
        Pesanan,
        on_delete=models.CASCADE,
        related_name="detail_pesanan",
    )

    menu = models.ForeignKey(
        Menu,
        on_delete=models.PROTECT,
        related_name="detail_pesanan",
    )

    jumlah = models.PositiveIntegerField()

    harga_satuan = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
    )

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
    )

    def save(self, *args, **kwargs):
        self.harga_satuan = self.menu.harga
        self.subtotal = self.harga_satuan * self.jumlah

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.menu.nama} - {self.jumlah}"
