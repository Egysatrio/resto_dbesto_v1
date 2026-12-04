from decimal import Decimal
from functools import wraps

from django.db import models
from django.db.models import Sum, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, render, redirect

from .models import Barang, BarangMasuk, BarangKeluar


def inventory_access(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:
            return redirect("login")

        if request.user.role not in ["ADMIN", "GUDANG"]:
            return HttpResponseForbidden(
                "Anda tidak memiliki akses ke halaman Inventory."
            )

        return view_func(request, *args, **kwargs)

    return wrapper


@inventory_access
def daftar_stok(request):

    barang = Barang.objects.filter(status_aktif=True).order_by("nama")

    context = {
        "barang": barang,
    }

    return render(
        request,
        "inventory/daftar_stok.html",
        context,
    )


@inventory_access
def tambah_barang(request):

    if request.method == "POST":

        nama = request.POST.get("nama")
        satuan = request.POST.get("satuan")
        stok = request.POST.get("stok")
        stok_minimum = request.POST.get("stok_minimum")
        status_aktif = request.POST.get("status_aktif") == "on"

        Barang.objects.create(
            nama=nama,
            satuan=satuan,
            stok=stok,
            stok_minimum=stok_minimum,
            status_aktif=status_aktif,
        )

        return redirect("daftar_stok")

    return render(
        request,
        "inventory/tambah_barang.html",
    )


@inventory_access
def edit_barang(request, id):

    barang = get_object_or_404(
        Barang,
        id=id,
    )

    if request.method == "POST":

        barang.nama = request.POST.get("nama")
        barang.satuan = request.POST.get("satuan")
        barang.stok = request.POST.get("stok")
        barang.stok_minimum = request.POST.get("stok_minimum")
        barang.status_aktif = request.POST.get("status_aktif") == "on"

        barang.save()

        return redirect("daftar_stok")

    context = {
        "barang": barang,
    }

    return render(
        request,
        "inventory/edit_barang.html",
        context,
    )


@inventory_access
def dashboard_inventory(request):

    total_barang = Barang.objects.filter(status_aktif=True).count()

    stok_menipis = Barang.objects.filter(
        status_aktif=True,
        stok__lte=models.F("stok_minimum"),
    ).count()

    total_stok = (
        Barang.objects.filter(status_aktif=True).aggregate(total=models.Sum("stok"))[
            "total"
        ]
        or 0
    )

    barang_terbaru = Barang.objects.filter(status_aktif=True).order_by("-id")[:5]

    context = {
        "total_barang": total_barang,
        "stok_menipis": stok_menipis,
        "total_stok": total_stok,
        "barang_terbaru": barang_terbaru,
    }

    return render(
        request,
        "inventory/dashboard.html",
        context,
    )


@inventory_access
def daftar_barang_masuk(request):

    barang_masuk = BarangMasuk.objects.select_related("barang").order_by("-tanggal")

    context = {
        "barang_masuk": barang_masuk,
    }

    return render(
        request,
        "inventory/barang_masuk.html",
        context,
    )


@inventory_access
def tambah_barang_masuk(request):

    barang = Barang.objects.filter(status_aktif=True).order_by("nama")

    if request.method == "POST":

        barang_id = request.POST.get("barang")
        jumlah = request.POST.get("jumlah")
        harga_beli = request.POST.get("harga_beli")
        keterangan = request.POST.get("keterangan")

        barang_dipilih = get_object_or_404(
            Barang,
            id=barang_id,
            status_aktif=True,
        )

        jumlah = Decimal(jumlah)

        if harga_beli:
            harga_beli = Decimal(harga_beli)
        else:
            harga_beli = None

        BarangMasuk.objects.create(
            barang=barang_dipilih,
            jumlah=jumlah,
            harga_beli=harga_beli,
            keterangan=keterangan,
        )

        return redirect("daftar_barang_masuk")

    context = {
        "barang": barang,
    }

    return render(
        request,
        "inventory/tambah_barang_masuk.html",
        context,
    )


@inventory_access
def daftar_barang_keluar(request):

    barang_keluar = BarangKeluar.objects.select_related("barang").order_by("-tanggal")

    context = {
        "barang_keluar": barang_keluar,
    }

    return render(
        request,
        "inventory/barang_keluar.html",
        context,
    )


@inventory_access
def tambah_barang_keluar(request):

    barang = Barang.objects.filter(status_aktif=True).order_by("nama")

    error = None

    if request.method == "POST":

        barang_id = request.POST.get("barang")
        jumlah = request.POST.get("jumlah")
        keterangan = request.POST.get("keterangan")

        barang_dipilih = get_object_or_404(
            Barang,
            id=barang_id,
            status_aktif=True,
        )

        jumlah = Decimal(jumlah)

        if jumlah <= 0:

            error = "Jumlah barang keluar harus lebih dari 0."

        elif jumlah > barang_dipilih.stok:

            error = (
                f"Stok {barang_dipilih.nama} tidak mencukupi. "
                f"Stok tersedia hanya {barang_dipilih.stok} "
                f"{barang_dipilih.satuan}."
            )

        else:

            BarangKeluar.objects.create(
                barang=barang_dipilih,
                jumlah=jumlah,
                keterangan=keterangan,
            )

            return redirect("daftar_barang_keluar")

    context = {
        "barang": barang,
        "error": error,
    }

    return render(
        request,
        "inventory/tambah_barang_keluar.html",
        context,
    )


@inventory_access
def data_barang_admin(request):
    pencarian = request.GET.get("q", "").strip()
    status_stok = request.GET.get("status_stok", "").strip()

    barang_list = Barang.objects.filter(status_aktif=True).order_by("nama")

    if pencarian:
        barang_list = barang_list.filter(
            Q(nama__icontains=pencarian) | Q(satuan__icontains=pencarian)
        )

    total_item = Barang.objects.filter(status_aktif=True).count()

    barang_processed = []
    item_menipis_habis = 0
    for b in barang_list:
        is_menipis = b.stok_menipis  # properti read-only dari model
        if b.stok <= 0 or is_menipis:
            item_menipis_habis += 1

        if status_stok == "habis" and b.stok > 0:
            continue
        if status_stok == "menipis" and not (b.stok > 0 and is_menipis):
            continue
        if status_stok == "aman" and (b.stok <= 0 or is_menipis):
            continue

        barang_processed.append(b)

    total_item = Barang.objects.filter(status_aktif=True).count()

    context = {
        "barang_list": barang_processed,
        "total_item": total_item,
        "item_menipis_habis": item_menipis_habis,
        "pencarian": pencarian,
        "status_stok": status_stok,
    }
    return render(request, "admin/data_barang_admin.html", context)


@inventory_access
def data_barang_masuk_admin(request):
    tanggal = request.GET.get("tanggal", "").strip()
    pencarian = request.GET.get("q", "").strip()

    barang_masuk_list = BarangMasuk.objects.select_related("barang").order_by("-tanggal")

    if tanggal:
        barang_masuk_list = barang_masuk_list.filter(tanggal__date=tanggal)

    if pencarian:
        barang_masuk_list = barang_masuk_list.filter(
            Q(barang__nama__icontains=pencarian)
            | Q(keterangan__icontains=pencarian)
        )

    total_transaksi = barang_masuk_list.count()
    total_kuantitas = barang_masuk_list.aggregate(total=Sum("jumlah"))["total"] or 0

    context = {
        "barang_masuk_list": barang_masuk_list,
        "total_transaksi": total_transaksi,
        "total_kuantitas": total_kuantitas,
        "tanggal": tanggal,
        "pencarian": pencarian,
    }
    return render(request, "admin/data_barang_masuk_admin.html", context)


@inventory_access
def data_barang_keluar_admin(request):
    tanggal = request.GET.get("tanggal", "").strip()
    pencarian = request.GET.get("q", "").strip()

    barang_keluar_list = BarangKeluar.objects.select_related("barang").order_by("-tanggal")

    if tanggal:
        barang_keluar_list = barang_keluar_list.filter(tanggal__date=tanggal)

    if pencarian:
        barang_keluar_list = barang_keluar_list.filter(
            Q(barang__nama__icontains=pencarian)
            | Q(keterangan__icontains=pencarian)
        )

    total_transaksi = barang_keluar_list.count()
    total_kuantitas = barang_keluar_list.aggregate(total=Sum("jumlah"))["total"] or 0

    context = {
        "barang_keluar_list": barang_keluar_list,
        "total_transaksi": total_transaksi,
        "total_kuantitas": total_kuantitas,
        "tanggal": tanggal,
        "pencarian": pencarian,
    }
    return render(request, "admin/data_barang_keluar_admin.html", context)
