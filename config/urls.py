from django.contrib import admin
from django.urls import include, path, re_path
from django.http import HttpResponse

from django.conf import settings
from django.conf.urls.static import static
from apps.orders.views import (
    buat_pesanan_pelanggan,
    buat_pesanan_takeaway_pelanggan,
    status_pesanan_pelanggan,
)

from apps.reports.views import dashboard_admin


def robots_txt(request):
    lines = [
        "User-agent: *",
        "Allow: /pelanggan/",
        "Disallow: /admin-dashboard/",
        "Disallow: /admin/",
        "Disallow: /kasir/",
        "Disallow: /inventory/",
        "Disallow: /kitchen/",
        "Disallow: /laporan/",
        "Disallow: /pembayaran/",
        "Disallow: /menu/",
        "Disallow: /shift/",
        "Disallow: /karyawan/",
        "Disallow: /user/",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


def sitemap_xml(request):
    host = request.get_host()
    base = f"https://{host}"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="https://www.sitemaps.org/schemas/sitemap/0.9">',
        f"<url><loc>{base}/</loc></url>",
        f"<url><loc>{base}/pelanggan/pesanan/buat/</loc></url>",
        f"<url><loc>{base}/pelanggan/pesanan/take-away/buat/</loc></url>",
        "</urlset>",
    ]
    return HttpResponse("\n".join(lines), content_type="application/xml")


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
# ROUTE STATIS SEO (SEO & Sitemap)
# ==========================================
re_path(r"^robots\.txt$", robots_txt, name="robots_txt"),
re_path(r"^sitemap\.xml$", sitemap_xml, name="sitemap_xml"),

# ==========================================
# MEDIA FILES (FOTO MENU DAN GAMBAR)
# ==========================================

if settings.DEBUG:

    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
