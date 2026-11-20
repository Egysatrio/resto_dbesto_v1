from django.shortcuts import render
from django.db.models import Sum, F
from django.utils import timezone

from apps.accounts.decorators import role_required

from apps.orders.models import Pesanan, DetailPesanan
from apps.payments.models import Pembayaran
from apps.inventory.models import Barang, BarangMasuk, BarangKeluar

# =====================================================
# LAPORAN PESANAN
# =====================================================


@role_required("ADMIN")
def laporan_pesanan(request):
    pesanan = Pesanan.objects.all().order_by("-waktu_pesanan")

    context = {
        "pesanan": pesanan,
    }

    return render(
        request,
        "reports/laporan_pesanan.html",
        context,
    )


# =====================================================
# LAPORAN PEMBAYARAN
# =====================================================


@role_required("ADMIN")
def laporan_pembayaran(request):
    pembayaran = Pembayaran.objects.all().order_by("-waktu_pembayaran")

    context = {
        "pembayaran": pembayaran,
    }

    return render(
        request,
        "reports/laporan_pembayaran.html",
        context,
    )


# =====================================================
# LAPORAN PENJUALAN
# =====================================================


@role_required("ADMIN")
def laporan_penjualan(request):
    penjualan = Pesanan.objects.filter(
        pembayaran__status_pembayaran="BERHASIL"
    ).order_by("-waktu_pesanan")

    context = {
        "penjualan": penjualan,
    }

    return render(
        request,
        "reports/laporan_penjualan.html",
        context,
    )


# =====================================================
# LAPORAN STOK BARANG
# =====================================================


@role_required("ADMIN")
def laporan_stok(request):
    stok = Barang.objects.all().order_by("nama")

    context = {
        "stok": stok,
    }

    return render(
        request,
        "reports/laporan_stok.html",
        context,
    )


# =====================================================
# LAPORAN BARANG MASUK
# =====================================================


@role_required("ADMIN")
def laporan_barang_masuk(request):
    barang_masuk = BarangMasuk.objects.all().order_by("-tanggal")

    context = {
        "barang_masuk": barang_masuk,
    }

    return render(
        request,
        "reports/laporan_barang_masuk.html",
        context,
    )


# =====================================================
# LAPORAN BARANG KELUAR
# =====================================================


@role_required("ADMIN")
def laporan_barang_keluar(request):
    barang_keluar = BarangKeluar.objects.all().order_by("-tanggal")

    context = {
        "barang_keluar": barang_keluar,
    }

    return render(
        request,
        "reports/laporan_barang_keluar.html",
        context,
    )


# =====================================================
# LAPORAN MENU TERLARIS
# =====================================================


@role_required("ADMIN")
def laporan_menu_terlaris(request):
    menu_terlaris = (
        DetailPesanan.objects.values("menu__nama")
        .annotate(total_terjual=Sum("jumlah"))
        .order_by("-total_terjual")
    )

    context = {
        "menu_terlaris": menu_terlaris,
    }

    return render(
        request,
        "reports/laporan_menu_terlaris.html",
        context,
    )


# =====================================================
# LAPORAN PEMASUKAN DAN PENGELUARAN
# =====================================================


@role_required("ADMIN")
def laporan_pemasukan_pengeluaran(request):
    pemasukan = (
        Pembayaran.objects.filter(status_pembayaran="BERHASIL").aggregate(
            total=Sum("jumlah_bayar")
        )["total"]
        or 0
    )

    pengeluaran = BarangMasuk.objects.aggregate(total=Sum("harga_beli"))["total"] or 0

    saldo = pemasukan - pengeluaran

    context = {
        "pemasukan": pemasukan,
        "pengeluaran": pengeluaran,
        "saldo": saldo,
    }

    return render(
        request,
        "reports/laporan_pemasukan_pengeluaran.html",
        context,
    )


# =====================================================
# DASHBOARD ADMIN
# =====================================================


@role_required("ADMIN")
def dashboard_admin(request):

    hari_ini = timezone.localdate()

    # PENDAPATAN HARI INI
    pendapatan_hari_ini = (
        Pembayaran.objects.filter(
            status_pembayaran="BERHASIL",
            waktu_pembayaran__date=hari_ini,
        ).aggregate(total=Sum("jumlah_bayar"))["total"]
        or 0
    )

    # JUMLAH PESANAN HARI INI
    jumlah_pesanan_hari_ini = Pesanan.objects.filter(
        waktu_pesanan__date=hari_ini
    ).count()

    # JUMLAH PEMBAYARAN HARI INI
    jumlah_pembayaran_hari_ini = Pembayaran.objects.filter(
        status_pembayaran="BERHASIL",
        waktu_pembayaran__date=hari_ini,
    ).count()

    # PENDAPATAN 7 HARI TERAKHIR
    pendapatan_7_hari = []

    for i in range(6, -1, -1):

        tanggal = hari_ini - timezone.timedelta(days=i)

        total = (
            Pembayaran.objects.filter(
                status_pembayaran="BERHASIL",
                waktu_pembayaran__date=tanggal,
            ).aggregate(total=Sum("jumlah_bayar"))["total"]
            or 0
        )

        pendapatan_7_hari.append(
            {
                "tanggal": tanggal,
                "total": total,
            }
        )

    # STOK BARANG MENIPIS
    stok_menipis = Barang.objects.filter(stok__lte=F("stok_minimum")).count()

    # 5 PESANAN TERBARU
    pesanan_terbaru = Pesanan.objects.all().order_by("-waktu_pesanan")[:5]

    # DATA DASHBOARD
    context = {
        "pendapatan_hari_ini": pendapatan_hari_ini,
        "jumlah_pesanan_hari_ini": jumlah_pesanan_hari_ini,
        "jumlah_pembayaran_hari_ini": jumlah_pembayaran_hari_ini,
        "stok_menipis": stok_menipis,
        "pendapatan_7_hari": pendapatan_7_hari,
        "pesanan_terbaru": pesanan_terbaru,
    }

    return render(
        request,
        "admin_dashboard/dashboard.html",
        context,
    )
