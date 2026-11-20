from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.decorators import role_required

from .models import KategoriMenu, Menu
from apps.orders.models import Meja

# =====================================================
# DATA MENU
# =====================================================


@role_required("ADMIN")
def daftar_menu(request):

    menu = Menu.objects.select_related("kategori").order_by("nama")

    context = {
        "menu": menu,
    }

    return render(
        request,
        "menus/daftar_menu.html",
        context,
    )


@role_required("ADMIN")
def tambah_menu(request):

    kategori = KategoriMenu.objects.filter(status_aktif=True).order_by("nama")

    if request.method == "POST":

        nama = request.POST.get("nama")
        deskripsi = request.POST.get("deskripsi")
        harga = request.POST.get("harga")
        kategori_id = request.POST.get("kategori")
        status_tersedia = request.POST.get("status_tersedia") == "on"
        foto = request.FILES.get("foto")

        Menu.objects.create(
            nama=nama,
            deskripsi=deskripsi,
            harga=harga,
            kategori_id=kategori_id,
            status_tersedia=status_tersedia,
            foto=foto,
        )

        return redirect("daftar_menu")

    context = {
        "kategori": kategori,
    }

    return render(
        request,
        "menus/tambah_menu.html",
        context,
    )


@role_required("ADMIN")
def edit_menu(request, id):

    menu = get_object_or_404(
        Menu,
        id=id,
    )

    kategori = KategoriMenu.objects.filter(status_aktif=True).order_by("nama")

    if request.method == "POST":

        menu.nama = request.POST.get("nama")
        menu.deskripsi = request.POST.get("deskripsi")
        menu.harga = request.POST.get("harga")

        kategori_id = request.POST.get("kategori")

        menu.kategori = get_object_or_404(
            KategoriMenu,
            id=kategori_id,
        )

        menu.status_tersedia = request.POST.get("status_tersedia") == "on"

        foto = request.FILES.get("foto")

        if foto:
            menu.foto = foto

        menu.save()

        return redirect("daftar_menu")

    context = {
        "menu": menu,
        "kategori": kategori,
    }

    return render(
        request,
        "menus/edit_menu.html",
        context,
    )


@role_required("ADMIN")
def ubah_status_menu(request, id):

    menu = get_object_or_404(
        Menu,
        id=id,
    )

    menu.status_tersedia = not menu.status_tersedia

    menu.save()

    return redirect("daftar_menu")


# =====================================================
# DATA KATEGORI MENU
# =====================================================


@role_required("ADMIN")
def daftar_kategori(request):

    kategori = KategoriMenu.objects.order_by("nama")

    context = {
        "kategori": kategori,
    }

    return render(
        request,
        "menus/daftar_kategori.html",
        context,
    )


@role_required("ADMIN")
def tambah_kategori(request):

    if request.method == "POST":

        nama = request.POST.get("nama")
        deskripsi = request.POST.get("deskripsi")
        status_aktif = request.POST.get("status_aktif") == "on"

        KategoriMenu.objects.create(
            nama=nama,
            deskripsi=deskripsi,
            status_aktif=status_aktif,
        )

        return redirect("daftar_kategori")

    return render(
        request,
        "menus/tambah_kategori.html",
    )


@role_required("ADMIN")
def edit_kategori(request, id):

    kategori = get_object_or_404(
        KategoriMenu,
        id=id,
    )

    if request.method == "POST":

        kategori.nama = request.POST.get("nama")
        kategori.deskripsi = request.POST.get("deskripsi")

        kategori.status_aktif = request.POST.get("status_aktif") == "on"

        kategori.save()

        return redirect("daftar_kategori")

    context = {
        "kategori": kategori,
    }

    return render(
        request,
        "menus/edit_kategori.html",
        context,
    )


@role_required("ADMIN")
def ubah_status_kategori(request, id):

    kategori = get_object_or_404(
        KategoriMenu,
        id=id,
    )

    kategori.status_aktif = not kategori.status_aktif

    kategori.save()

    return redirect("daftar_kategori")


# =====================================================
# KATALOG MENU PELANGGAN
# =====================================================


def katalog_pelanggan(request, qr_token):

    meja = get_object_or_404(
        Meja,
        qr_token=qr_token,
        status_aktif=True,
    )

    kategori = KategoriMenu.objects.filter(status_aktif=True).order_by("nama")

    menu = (
        Menu.objects.filter(
            status_tersedia=True,
            kategori__status_aktif=True,
        )
        .select_related("kategori")
        .order_by(
            "kategori__nama",
            "nama",
        )
    )

    context = {
        "meja": meja,
        "kategori": kategori,
        "menu": menu,
    }

    return render(
        request,
        "pelanggan/katalog_pelanggan.html",
        context,
    )


def katalog_takeaway_pelanggan(request):
    kategori = KategoriMenu.objects.filter(status_aktif=True).order_by("nama")

    menu = (
        Menu.objects.filter(
            status_tersedia=True,
            kategori__status_aktif=True,
        )
        .select_related("kategori")
        .order_by(
            "kategori__nama",
            "nama",
        )
    )

    return render(
        request,
        "pelanggan/katalog_takeaway.html",
        {
            "kategori": kategori,
            "menu": menu,
        },
    )
