from django.contrib import admin

from .models import Barang, BarangMasuk, BarangKeluar


@admin.register(Barang)
class BarangAdmin(admin.ModelAdmin):
    list_display = (
        "nama",
        "satuan",
        "stok",
        "stok_minimum",
        "status_stok",
        "status_aktif",
    )

    list_filter = ("status_aktif",)

    search_fields = ("nama",)

    def status_stok(self, obj):
        if obj.stok_menipis:
            return "⚠️ Stok Menipis"

        return "✓ Stok Aman"

    status_stok.short_description = "Status Stok"


@admin.register(BarangMasuk)
class BarangMasukAdmin(admin.ModelAdmin):
    list_display = (
        "barang",
        "jumlah",
        "harga_beli",
        "tanggal",
        "keterangan",
    )

    list_filter = ("tanggal",)

    search_fields = (
        "barang__nama",
        "keterangan",
    )


@admin.register(BarangKeluar)
class BarangKeluarAdmin(admin.ModelAdmin):
    list_display = (
        "barang",
        "jumlah",
        "tanggal",
        "keterangan",
    )

    list_filter = ("tanggal",)

    search_fields = (
        "barang__nama",
        "keterangan",
    )
