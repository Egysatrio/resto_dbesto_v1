from django.contrib.auth.models import AbstractUser
from django.db import models

# ==================================================
# MODEL USER
# ==================================================


class User(AbstractUser):

    ROLE_CHOICES = [
        ("ADMIN", "Admin"),
        ("KASIR", "Kasir"),
        ("DAPUR", "Kepala Dapur"),
        ("GUDANG", "Kepala Gudang"),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="KASIR",
    )


# ==================================================
# MODEL KARYAWAN
# ==================================================


class Karyawan(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        related_name="karyawan",
        null=True,
        blank=True,
    )

    nama = models.CharField(
        max_length=150,
    )

    jabatan = models.CharField(
        max_length=100,
    )

    nomor_telepon = models.CharField(
        max_length=20,
        blank=True,
    )

    alamat = models.TextField(
        blank=True,
    )

    foto = models.ImageField(
        upload_to="karyawan/",
        blank=True,
        null=True,
    )

    status_aktif = models.BooleanField(
        default=True,
    )

    def __str__(self):
        return self.nama


# ==================================================
# MODEL JADWAL SHIFT (ADMIN)
# ==================================================


class JadwalShift(models.Model):

    SHIFT_CHOICES = [
        ("SHIFT_1", "Shift 1"),
        ("SHIFT_2", "Shift 2"),
        ("SHIFT_3", "Shift 3"),
    ]

    tanggal = models.DateField()

    shift = models.CharField(
        max_length=20,
        choices=SHIFT_CHOICES,
    )

    jam_mulai = models.TimeField()

    jam_selesai = models.TimeField()

    status_aktif = models.BooleanField(
        default=True,
    )

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=["tanggal", "shift"],
                name="unik_shift_per_tanggal",
            ),
        ]

        ordering = [
            "tanggal",
            "jam_mulai",
        ]

    def __str__(self):
        return f"{self.get_shift_display()} - {self.tanggal}"


# ==================================================
# MODEL SHIFT KASIR
# ==================================================


class ShiftKasir(models.Model):

    SHIFT_CHOICES = [
        ("SHIFT_1", "Shift 1"),
        ("SHIFT_2", "Shift 2"),
        ("SHIFT_3", "Shift 3"),
    ]

    karyawan = models.ForeignKey(
        Karyawan,
        on_delete=models.PROTECT,
        related_name="shift_kasir",
    )

    # Kolom lama dipertahankan sementara
    # agar data shift sebelumnya tidak hilang.
    shift = models.CharField(
        max_length=20,
        choices=SHIFT_CHOICES,
    )

    # Dibuat nullable sementara untuk migrasi data lama.
    jadwal_shift = models.ForeignKey(
        JadwalShift,
        on_delete=models.PROTECT,
        related_name="pelaksanaan",
        null=True,
        blank=True,
    )
    waktu_mulai = models.DateTimeField(
        null=True,
        blank=True,
    )

    waktu_selesai = models.DateTimeField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
        help_text="Status aktif shift kasir ini.",
    )

    def __str__(self):
        return f"{self.karyawan.nama} - {self.shift}"
