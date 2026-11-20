from django.contrib import admin

from .models import ProsesDapur


@admin.register(ProsesDapur)
class ProsesDapurAdmin(admin.ModelAdmin):
    list_display = (
        "pesanan",
        "status",
        "waktu_mulai",
        "waktu_selesai",
    )

    list_filter = ("status",)

    search_fields = ("pesanan__kode_pesanan",)
