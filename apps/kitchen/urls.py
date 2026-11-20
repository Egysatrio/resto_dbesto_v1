from django.urls import path

from .views import (
    dashboard_dapur,
    daftar_proses_dapur,
    pesanan_diproses_dapur,
    riwayat_pesanan_dapur,
    ubah_status_dapur,
)

urlpatterns = [
    # Dashboard
    path(
        "",
        dashboard_dapur,
        name="dashboard_dapur",
    ),
    # Pesanan Masuk
    path(
        "pesanan/",
        daftar_proses_dapur,
        name="daftar_proses_dapur",
    ),
    # Pesanan Diproses
    path(
        "pesanan/diproses/",
        pesanan_diproses_dapur,
        name="pesanan_diproses_dapur",
    ),
    # Riwayat Pesanan
    path(
        "riwayat/",
        riwayat_pesanan_dapur,
        name="riwayat_pesanan_dapur",
    ),
    # Ubah Status Pesanan
    path(
        "status/<int:id>/",
        ubah_status_dapur,
        name="ubah_status_dapur",
    ),
]
