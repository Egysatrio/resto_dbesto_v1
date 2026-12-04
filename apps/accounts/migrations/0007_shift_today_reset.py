# Generated manual: reset shift hari ini (hapus sesi shift, biarkan jadwal/pesanan)

from django.db import migrations
from django.utils import timezone


def hapus_data_shift_hari_ini(apps, schema_editor):
    ShiftKasir = apps.get_model("accounts", "ShiftKasir")
    Pesanan = apps.get_model("orders", "Pesanan")

    tanggal = timezone.localdate()

    # Lepas pesanan dari sesi shift kasir hari ini (jaga data pesanan/pembayaran).
    Pesanan.objects.filter(shift_kasir__jadwal_shift__tanggal=tanggal).update(
        shift_kasir=None
    )

    # Hapus sesi shift kasir hari ini agar bisa mulai shift ulang.
    ShiftKasir.objects.filter(jadwal_shift__tanggal=tanggal).delete()


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0006_shiftkasir_is_active"),
        ("orders", "0011_pesanan_jadwal_shift"),
    ]

    operations = [
        migrations.RunPython(hapus_data_shift_hari_ini, noop_reverse),
    ]
