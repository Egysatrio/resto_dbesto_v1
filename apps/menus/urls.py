from django.urls import path

from .views import (
    daftar_menu,
    tambah_menu,
    edit_menu,
    ubah_status_menu,
    daftar_kategori,
    tambah_kategori,
    edit_kategori,
    ubah_status_kategori,
    katalog_pelanggan,
    katalog_takeaway_pelanggan,
)

urlpatterns = [
    # Data Menu
    path("", daftar_menu, name="daftar_menu"),
    path("tambah/", tambah_menu, name="tambah_menu"),
    path("edit/<int:id>/", edit_menu, name="edit_menu"),
    path("status/<int:id>/", ubah_status_menu, name="ubah_status_menu"),
    # Data Kategori Menu
    path("kategori/", daftar_kategori, name="daftar_kategori"),
    path("kategori/tambah/", tambah_kategori, name="tambah_kategori"),
    path("kategori/edit/<int:id>/", edit_kategori, name="edit_kategori"),
    path(
        "kategori/status/<int:id>/",
        ubah_status_kategori,
        name="ubah_status_kategori",
    ),
    path(
        "pelanggan/<uuid:qr_token>/",
        katalog_pelanggan,
        name="katalog_pelanggan",
    ),
    path(
        "pelanggan/take-away/",
        katalog_takeaway_pelanggan,
        name="katalog_takeaway_pelanggan",
    ),
]
