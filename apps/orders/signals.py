from decimal import Decimal

from django.db.models import Sum
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import DetailPesanan


def update_total_pesanan(pesanan_id):
    total = DetailPesanan.objects.filter(pesanan_id=pesanan_id).aggregate(
        total=Sum("subtotal")
    )["total"] or Decimal("0.00")

    from .models import Pesanan

    Pesanan.objects.filter(id=pesanan_id).update(total_harga=total)


@receiver(post_save, sender=DetailPesanan)
def detail_pesanan_saved(sender, instance, **kwargs):
    update_total_pesanan(instance.pesanan_id)


@receiver(post_delete, sender=DetailPesanan)
def detail_pesanan_deleted(sender, instance, **kwargs):
    update_total_pesanan(instance.pesanan_id)
