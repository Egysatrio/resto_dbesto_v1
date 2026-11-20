from django.db import models


class KategoriMenu(models.Model):
    nama = models.CharField(max_length=100)
    deskripsi = models.TextField(blank=True)
    status_aktif = models.BooleanField(default=True)

    def __str__(self):
        return self.nama


class Menu(models.Model):
    kategori = models.ForeignKey(
        KategoriMenu,
        on_delete=models.PROTECT,
        related_name="menu",
    )

    nama = models.CharField(max_length=150)

    deskripsi = models.TextField(blank=True)

    harga = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    foto = models.ImageField(
        upload_to="menu/",
        blank=True,
        null=True,
    )

    status_tersedia = models.BooleanField(default=True)

    def __str__(self):
        return self.nama
