from django.urls import path

from .views import (
    daftar_pembayaran,
    pembayaran_tunai,
    pembayaran_qris,
    cek_status_pembayaran,
    midtrans_notification,
    pembayaran_snap_pelanggan,
)

urlpatterns = [
    path(
        "",
        daftar_pembayaran,
        name="daftar_pembayaran",
    ),
    path(
        "tunai/<int:pesanan_id>/",
        pembayaran_tunai,
        name="pembayaran_tunai",
    ),
    path(
        "qris/<int:pesanan_id>/",
        pembayaran_qris,
        name="pembayaran_qris",
    ),
    path(
        "qris/cek-status/<int:pesanan_id>/",
        cek_status_pembayaran,
        name="cek_status_pembayaran",
    ),
    path(
        "midtrans/notification/",
        midtrans_notification,
        name="midtrans_notification",
    ),
    path(
        "pelanggan/snap/<uuid:token>/",
        pembayaran_snap_pelanggan,
        name="pembayaran_snap_pelanggan",
    ),
]
