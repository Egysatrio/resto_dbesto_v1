from django.db import migrations


def ubah_status_pesanan(apps, schema_editor):
    Pesanan = apps.get_model("orders", "Pesanan")

    Pesanan.objects.filter(status_pesanan="MENUNGGU_PEMBAYARAN").update(
        status_pesanan="MENUNGGU_KONFIRMASI"
    )


def kembalikan_status_pesanan(apps, schema_editor):
    Pesanan = apps.get_model("orders", "Pesanan")

    Pesanan.objects.filter(status_pesanan="MENUNGGU_KONFIRMASI").update(
        status_pesanan="MENUNGGU_PEMBAYARAN"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0005_alter_pesanan_status_pesanan"),
    ]

    operations = [
        migrations.RunPython(
            ubah_status_pesanan,
            kembalikan_status_pesanan,
        ),
    ]
