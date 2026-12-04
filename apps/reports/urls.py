from django.urls import path

from .views import (
    laporan_kasir,
    laporan_pesanan,
    laporan_pembayaran,
    laporan_penjualan,
    laporan_stok,
    laporan_barang_masuk,
    laporan_barang_keluar,
    laporan_menu_terlaris,
    laporan_pemasukan_pengeluaran,
)

urlpatterns = [
    path("kasir/", laporan_kasir, name="laporan_kasir"),
    path("pesanan/", laporan_pesanan, name="laporan_pesanan"),
    path("pembayaran/", laporan_pembayaran, name="laporan_pembayaran"),
    path("penjualan/", laporan_penjualan, name="laporan_penjualan"),
    path("stok/", laporan_stok, name="laporan_stok"),
    path("barang-masuk/", laporan_barang_masuk, name="laporan_barang_masuk"),
    path("barang-keluar/", laporan_barang_keluar, name="laporan_barang_keluar"),
    path("menu-terlaris/", laporan_menu_terlaris, name="laporan_menu_terlaris"),
    path(
        "pemasukan-pengeluaran/",
        laporan_pemasukan_pengeluaran,
        name="laporan_pemasukan_pengeluaran",
    ),
]
