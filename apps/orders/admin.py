from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import Meja, Pesanan, DetailPesanan


@admin.register(Meja)
class MejaAdmin(admin.ModelAdmin):
    list_display = (
        "nomor",
        "status_aktif",
    )
    list_filter = ("status_aktif",)
    search_fields = ("nomor",)


@admin.register(Pesanan)
class PesananAdmin(admin.ModelAdmin):
    list_display = (
        "kode_pesanan",
        "nama_pelanggan",
        "jenis_layanan",
        "meja",
        "status_pesanan",
        "total_harga",
        "waktu_pesanan",
    )
    list_filter = (
        "jenis_layanan",
        "status_pesanan",
    )
    search_fields = (
        "kode_pesanan",
        "nama_pelanggan",
    )


@admin.register(DetailPesanan)
class DetailPesananAdmin(admin.ModelAdmin):
    list_display = (
        "pesanan",
        "menu",
        "jumlah",
        "harga_satuan",
        "subtotal",
    )
    search_fields = (
        "pesanan__kode_pesanan",
        "menu__nama",
    )
