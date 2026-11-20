from django.urls import path


from .views import (
    dashboard_kasir,
    pilih_layanan,
    dinein,
    takeaway,
    daftar_meja,
    tambah_meja,
    edit_meja,
    ubah_status_meja,
    daftar_pesanan,
    detail_pesanan,
    edit_pesanan,
    admin_daftar_pesanan,
    admin_detail_pesanan,
    konfirmasi_pesanan,
    batalkan_pesanan,
    lihat_qr_meja,
    download_qr_meja,
    lihat_qr_takeaway,
    download_qr_takeaway,
)

urlpatterns = [
    # Dashboard Kasir
    path("", dashboard_kasir, name="dashboard_kasir"),
    # Pilih layanan
    path(
        "pesanan/pilih-layanan/",
        pilih_layanan,
        name="pilih_layanan",
    ),
    # Data meja
    path("meja/", daftar_meja, name="daftar_meja"),
    path("meja/tambah/", tambah_meja, name="tambah_meja"),
    path("meja/edit/<int:id>/", edit_meja, name="edit_meja"),
    path("meja/status/<int:id>/", ubah_status_meja, name="ubah_status_meja"),
    # Data pesanan
    path("pesanan/", daftar_pesanan, name="daftar_pesanan"),
    path("pesanan/<int:id>/", detail_pesanan, name="detail_pesanan"),
    path(
        "pesanan/edit/<int:id>/",
        edit_pesanan,
        name="edit_pesanan",
    ),
    path("pesanan/dine-in/", dinein, name="dinein"),
    path("pesanan/take-away/", takeaway, name="takeaway"),
    # Monitoring pesanan admin
    path(
        "admin/pesanan/",
        admin_daftar_pesanan,
        name="admin_daftar_pesanan",
    ),
    path(
        "admin/pesanan/<int:id>/",
        admin_detail_pesanan,
        name="admin_detail_pesanan",
    ),
    # Konfirmasi pesanan
    path(
        "pesanan/konfirmasi/<int:id>/",
        konfirmasi_pesanan,
        name="konfirmasi_pesanan",
    ),
    # Batalkan pesanan
    path(
        "pesanan/batalkan/<int:id>/",
        batalkan_pesanan,
        name="batalkan_pesanan",
    ),
    path(
        "meja/<int:id>/qr/",
        lihat_qr_meja,
        name="lihat_qr_meja",
    ),
    path(
        "meja/<int:id>/qr/download/",
        download_qr_meja,
        name="download_qr_meja",
    ),
    path(
        "take-away/qr/",
        lihat_qr_takeaway,
        name="lihat_qr_takeaway",
    ),
    path(
        "take-away/qr/download/",
        download_qr_takeaway,
        name="download_qr_takeaway",
    ),
]
