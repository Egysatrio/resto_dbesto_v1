from decimal import Decimal

from django.db import models


class Barang(models.Model):
    nama = models.CharField(
        max_length=150,
        unique=True,
    )

    satuan = models.CharField(
        max_length=30,
    )

    stok = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    stok_minimum = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    status_aktif = models.BooleanField(
        default=True,
    )

    def __str__(self):
        return self.nama

    @property
    def stok_menipis(self):
        return self.stok <= self.stok_minimum


class BarangMasuk(models.Model):

    barang = models.ForeignKey(
        Barang,
        on_delete=models.PROTECT,
        related_name="barang_masuk",
    )

    jumlah = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    harga_beli = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    tanggal = models.DateTimeField(
        auto_now_add=True,
    )

    keterangan = models.TextField(
        blank=True,
    )

    def save(self, *args, **kwargs):
        if self.pk:
            data_lama = BarangMasuk.objects.get(pk=self.pk)

            if data_lama.barang.pk == self.barang.pk:
                selisih = self.jumlah - data_lama.jumlah
                self.barang.stok += selisih

            else:
                data_lama.barang.stok -= data_lama.jumlah
                data_lama.barang.save(update_fields=["stok"])

                self.barang.stok += self.jumlah

            self.barang.save(update_fields=["stok"])

        else:
            self.barang.stok += self.jumlah
            self.barang.save(update_fields=["stok"])

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self.barang.stok -= self.jumlah
        self.barang.save(update_fields=["stok"])

        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.barang.nama} - {self.jumlah}"


class BarangKeluar(models.Model):

    barang = models.ForeignKey(
        Barang,
        on_delete=models.PROTECT,
        related_name="barang_keluar",
    )

    jumlah = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    tanggal = models.DateTimeField(
        auto_now_add=True,
    )

    keterangan = models.TextField(
        blank=True,
    )

    def save(self, *args, **kwargs):
        if self.pk:
            data_lama = BarangKeluar.objects.get(pk=self.pk)

            if data_lama.barang.pk == self.barang.pk:
                selisih = self.jumlah - data_lama.jumlah

                if selisih > self.barang.stok:
                    raise ValueError(
                        "Stok tidak mencukupi untuk perubahan barang keluar."
                    )

                self.barang.stok -= selisih

            else:
                data_lama.barang.stok += data_lama.jumlah
                data_lama.barang.save(update_fields=["stok"])

                if self.jumlah > self.barang.stok:
                    raise ValueError("Stok tidak mencukupi untuk barang keluar.")

                self.barang.stok -= self.jumlah

            self.barang.save(update_fields=["stok"])

        else:
            if self.jumlah > self.barang.stok:
                raise ValueError("Stok tidak mencukupi untuk barang keluar.")

            self.barang.stok -= self.jumlah
            self.barang.save(update_fields=["stok"])

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self.barang.stok += self.jumlah
        self.barang.save(update_fields=["stok"])

        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.barang.nama} - {self.jumlah}"
