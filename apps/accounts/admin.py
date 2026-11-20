from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html

from .models import User, Karyawan, JadwalShift, ShiftKasir

# ==================================================
# ADMIN USER
# ==================================================


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    fieldsets = (
        *UserAdmin.fieldsets,
        (
            "Informasi Restoran",
            {
                "fields": ("role",),
            },
        ),
    )

    add_fieldsets = (
        *UserAdmin.add_fieldsets,
        (
            "Informasi Restoran",
            {
                "fields": ("role",),
            },
        ),
    )


# ==================================================
# ADMIN KARYAWAN
# ==================================================


@admin.register(Karyawan)
class KaryawanAdmin(admin.ModelAdmin):

    list_display = (
        "tampilkan_foto",
        "nama",
        "jabatan",
        "nomor_telepon",
        "status_aktif",
        "user",
    )

    list_filter = (
        "jabatan",
        "status_aktif",
    )

    search_fields = (
        "nama",
        "nomor_telepon",
        "user__username",
    )

    @admin.display(description="Foto")
    def tampilkan_foto(self, obj):

        if obj.foto:
            return format_html(
                '<img src="{}" style="width:50px; height:50px; '
                'object-fit:cover; border-radius:6px;">',
                obj.foto.url,
            )

        return "Belum ada foto"


# ==================================================
# ADMIN JADWAL SHIFT
# ==================================================


@admin.register(JadwalShift)
class JadwalShiftAdmin(admin.ModelAdmin):

    list_display = (
        "tanggal",
        "shift",
        "jam_mulai",
        "jam_selesai",
        "status_aktif",
    )

    list_filter = (
        "tanggal",
        "shift",
        "status_aktif",
    )

    ordering = (
        "tanggal",
        "jam_mulai",
    )

    date_hierarchy = "tanggal"


# ==================================================
# ADMIN RIWAYAT SHIFT KASIR
# ==================================================


@admin.register(ShiftKasir)
class ShiftKasirAdmin(admin.ModelAdmin):

    list_display = (
        "karyawan",
        "shift",
        "jadwal_shift",
        "waktu_mulai",
        "waktu_selesai",
    )

    list_filter = (
        "shift",
        "waktu_mulai",
        "waktu_selesai",
    )

    search_fields = ("karyawan__nama",)
