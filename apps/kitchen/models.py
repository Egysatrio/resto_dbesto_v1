from django.db import models

from apps.orders.models import Pesanan


class ProsesDapur(models.Model):

    STATUS_CHOICES = [
        ("MENUNGGU", "Menunggu"),
        ("DIPROSES", "Diproses"),
        ("SELESAI", "Selesai"),
    ]

    pesanan = models.OneToOneField(
        Pesanan,
        on_delete=models.PROTECT,
        related_name="proses_dapur",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="MENUNGGU",
    )

    waktu_mulai = models.DateTimeField(
        null=True,
        blank=True,
    )

    waktu_selesai = models.DateTimeField(
        null=True,
        blank=True,
    )

    catatan = models.TextField(
        blank=True,
    )

    def __str__(self):
        return f"{self.pesanan.kode_pesanan} - {self.status}"
