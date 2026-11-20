from django.db import transaction

from apps.orders.models import Pesanan

from .models import ProsesDapur


@transaction.atomic
def teruskan_pesanan_ke_dapur(pesanan):
    """
    Membuat proses dapur untuk pesanan yang sudah dikonfirmasi kasir.
    Tidak membuat proses dapur ganda untuk pesanan yang sama.
    """

    # Pastikan pesanan sudah dikonfirmasi kasir.
    if pesanan.status_pesanan != "DIKONFIRMASI":
        raise ValueError(
            "Pesanan harus berstatus DIKONFIRMASI " "sebelum diteruskan ke dapur."
        )

    # Pastikan pesanan memiliki detail menu.
    if not pesanan.detail_pesanan.exists():
        raise ValueError("Pesanan belum memiliki detail menu.")

    # Buat proses dapur jika belum tersedia.
    proses_dapur, dibuat = ProsesDapur.objects.get_or_create(
        pesanan=pesanan,
        defaults={
            "status": "MENUNGGU",
        },
    )

    return proses_dapur, dibuat
