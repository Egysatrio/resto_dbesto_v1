from django.urls import path

from .views import (
    dashboard_inventory,
    daftar_stok,
    tambah_barang,
    edit_barang,
    daftar_barang_masuk,
    tambah_barang_masuk,
    daftar_barang_keluar,
    tambah_barang_keluar,
)

urlpatterns = [
    path(
        "dashboard/",
        dashboard_inventory,
        name="dashboard_inventory",
    ),
    path(
        "",
        daftar_stok,
        name="daftar_stok",
    ),
    path(
        "tambah/",
        tambah_barang,
        name="tambah_barang",
    ),
    path(
        "edit/<int:id>/",
        edit_barang,
        name="edit_barang",
    ),
    path(
        "barang-masuk/",
        daftar_barang_masuk,
        name="daftar_barang_masuk",
    ),
    path(
        "barang-masuk/tambah/",
        tambah_barang_masuk,
        name="tambah_barang_masuk",
    ),
    path(
        "barang-keluar/",
        daftar_barang_keluar,
        name="daftar_barang_keluar",
    ),
    path(
        "barang-keluar/tambah/",
        tambah_barang_keluar,
        name="tambah_barang_keluar",
    ),
]
