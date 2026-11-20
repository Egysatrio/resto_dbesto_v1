from django.contrib import admin

from .models import Pembayaran


@admin.register(Pembayaran)
class PembayaranAdmin(admin.ModelAdmin):
    list_display = (
        "pesanan",
        "metode_pembayaran",
        "jumlah_bayar",
        "status_pembayaran",
        "referensi_transaksi",
        "waktu_pembayaran",
    )

    list_filter = (
        "metode_pembayaran",
        "status_pembayaran",
    )

    search_fields = (
        "pesanan__kode_pesanan",
        "referensi_transaksi",
    )
