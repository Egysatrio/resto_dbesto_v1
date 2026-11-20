from django.contrib import admin
from django.urls import include, path

from django.conf import settings
from django.conf.urls.static import static
from apps.orders.views import (
    buat_pesanan_pelanggan,
    buat_pesanan_takeaway_pelanggan,
    status_pesanan_pelanggan,
)


from apps.reports.views import dashboard_admin

urlpatterns = [
    # ======================================
    # ACCOUNTS (LOGIN, LOGOUT, REGISTER)
    # ======================================
    path("", include("apps.accounts.urls")),
    # ======================================
    # DJANGO ADMIN
    # ======================================
    path("admin/", admin.site.urls),
    # ======================================
    # DASHBOARD ADMIN
    # ======================================
    path(
        "admin-dashboard/",
        dashboard_admin,
        name="dashboard_admin",
    ),
    # ======================================
    # LAPORAN
    # ======================================
    path(
        "laporan/",
        include("apps.reports.urls"),
    ),
    # ======================================
    # DATA MENU DAN KATEGORI
    # ======================================
    path(
        "menu/",
        include("apps.menus.urls"),
    ),
    # ======================================
    # TRANSAKSI KASIR
    # ======================================
    path(
        "kasir/",
        include("apps.orders.urls"),
    ),
    # ======================================
    # PEMBAYARAN
    # ======================================
    path(
        "pembayaran/",
        include("apps.payments.urls"),
    ),
    # ======================================
    # DAPUR
    # ======================================
    path(
        "dapur/",
        include("apps.kitchen.urls"),
    ),
    # ======================================
    # INVENTORY / GUDANG
    # ======================================
    path(
        "inventory/",
        include("apps.inventory.urls"),
    ),
    path(
        "pelanggan/pesanan/buat/",
        buat_pesanan_pelanggan,
        name="buat_pesanan_pelanggan",
    ),
    path(
        "pelanggan/pesanan/<uuid:token>/",
        status_pesanan_pelanggan,
        name="status_pesanan_pelanggan",
    ),
    path(
        "pelanggan/pesanan/take-away/buat/",
        buat_pesanan_takeaway_pelanggan,
        name="buat_pesanan_takeaway_pelanggan",
    ),
]


# ==========================================
# MEDIA FILES (FOTO MENU DAN GAMBAR)
# ==========================================

if settings.DEBUG:

    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
