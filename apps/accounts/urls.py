from django.urls import path

from .views import (
    login_view,
    logout_view,
    mulai_shift,
    selesai_shift,
    ganti_shift,
    daftar_shift,
    tambah_shift,
    edit_shift,
    ubah_status_shift,
    daftar_karyawan,
    tambah_karyawan,
    detail_karyawan,
    edit_karyawan,
    ubah_status_karyawan,
    daftar_user,
    tambah_user,
    detail_user,
    edit_user,
    ubah_status_user,
)

urlpatterns = [
    # LOGIN DAN LOGOUT
    path("", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    # MANAJEMEN SHIFT ADMIN
    path("shift/", daftar_shift, name="daftar_shift"),
    path("shift/tambah/", tambah_shift, name="tambah_shift"),
    path("shift/edit/<int:id>/", edit_shift, name="edit_shift"),
    path(
        "shift/status/<int:id>/",
        ubah_status_shift,
        name="ubah_status_shift",
    ),
    # SHIFT KASIR
    path("mulai-shift/", mulai_shift, name="mulai_shift"),
    path("selesai-shift/", selesai_shift, name="selesai_shift"),
    path("ganti-shift/", ganti_shift, name="ganti_shift"),
    # MANAJEMEN DATA KARYAWAN ADMIN
    path(
        "karyawan/",
        daftar_karyawan,
        name="daftar_karyawan",
    ),
    path(
        "karyawan/tambah/",
        tambah_karyawan,
        name="tambah_karyawan",
    ),
    path(
        "karyawan/detail/<int:id>/",
        detail_karyawan,
        name="detail_karyawan",
    ),
    path(
        "karyawan/edit/<int:id>/",
        edit_karyawan,
        name="edit_karyawan",
    ),
    path(
        "karyawan/status/<int:id>/",
        ubah_status_karyawan,
        name="ubah_status_karyawan",
    ),
    # DATA USER
    path("user/", daftar_user, name="daftar_user"),
    path("user/tambah/", tambah_user, name="tambah_user"),
    path("user/detail/<int:id>/", detail_user, name="detail_user"),
    path("user/edit/<int:id>/", edit_user, name="edit_user"),
    path("user/status/<int:id>/", ubah_status_user, name="ubah_status_user"),
]
