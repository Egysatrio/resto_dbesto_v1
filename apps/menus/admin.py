from django.contrib import admin

from .models import KategoriMenu, Menu


@admin.register(KategoriMenu)
class KategoriMenuAdmin(admin.ModelAdmin):
    list_display = ("nama", "status_aktif")
    search_fields = ("nama",)
    list_filter = ("status_aktif",)


@admin.register(Menu)
class MenuAdmin(admin.ModelAdmin):
    list_display = (
        "nama",
        "kategori",
        "harga",
        "status_tersedia",
    )
    search_fields = ("nama",)
    list_filter = ("kategori", "status_tersedia")
