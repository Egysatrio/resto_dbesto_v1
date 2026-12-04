import json
import uuid

from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from datetime import time, timedelta
from apps.accounts.models import ShiftKasir, JadwalShift
from apps.accounts.decorators import role_required
from apps.kitchen.services import teruskan_pesanan_ke_dapur
from apps.payments.models import Pembayaran
from apps.payments.midtrans_service import get_midtrans_client
from apps.menus.models import KategoriMenu, Menu

from .models import Meja, Pesanan, DetailPesanan
from .qr_utils import generate_qr_code


def _get_jadwal_shift_aktif_now():
    waktu_sekarang = timezone.localtime().time()
    tanggal_hari_ini = timezone.localdate()
    if time(0, 0) <= waktu_sekarang < time(8, 0):
        shift_name = "SHIFT_1"
    elif time(8, 0) <= waktu_sekarang < time(15, 0):
        shift_name = "SHIFT_2"
    else:
        shift_name = "SHIFT_3"
    
    jadwal = JadwalShift.objects.filter(tanggal=tanggal_hari_ini, shift=shift_name, status_aktif=True).first()
    if not jadwal:
        jadwal = JadwalShift.objects.filter(tanggal=tanggal_hari_ini, status_aktif=True).first()
    return jadwal


# =========================================================
# HELPER: MENGAMBIL SHIFT AKTIF KASIR
# =========================================================


def get_shift_aktif(request):
    return (
        ShiftKasir.objects.filter(
            karyawan__user=request.user,
            waktu_selesai__isnull=True,
        )
        .select_related("karyawan", "jadwal_shift")
        .first()
    )


# =========================================================
# DASHBOARD KASIR
# =========================================================


@role_required("KASIR")
def dashboard_kasir(request):

    shift_aktif = get_shift_aktif(request)

    if not shift_aktif:
        messages.warning(request, "Silakan mulai shift terlebih dahulu.")
        return redirect("mulai_shift")

    pesanan_hari_ini = 0
    pesanan_menunggu = 0
    pesanan_dikonfirmasi = 0
    total_penjualan = 0
    shift_server_now = timezone.now()
    shift_target_end = None
    shift_waktu_habis = False

    if shift_aktif and shift_aktif.jadwal_shift:

        # Semua pesanan dari dua kasir dalam jadwal shift yang sama
        pesanan_shift = Pesanan.objects.filter(
            Q(shift_kasir__jadwal_shift=shift_aktif.jadwal_shift)
            | Q(jadwal_shift=shift_aktif.jadwal_shift)
        ).distinct()

        pesanan_hari_ini = pesanan_shift.count()

        # Pesanan yang belum dikonfirmasi kasir
        pesanan_menunggu = pesanan_shift.filter(
            status_pesanan="MENUNGGU_KONFIRMASI"
        ).count()

        # Pesanan yang sudah dikonfirmasi dan diteruskan ke dapur
        pesanan_dikonfirmasi = pesanan_shift.filter(
            status_pesanan__in=[
                "DIKONFIRMASI",
                "DIPROSES",
                "SELESAI",
            ]
        ).count()

        # Total penjualan berdasarkan pembayaran berhasil
        total_penjualan = (
            Pembayaran.objects.filter(
                Q(pesanan__shift_kasir__jadwal_shift=shift_aktif.jadwal_shift)
                | Q(pesanan__jadwal_shift=shift_aktif.jadwal_shift),
                status_pembayaran="BERHASIL",
            ).distinct().aggregate(total=Sum("jumlah_bayar"))["total"]
            or 0
        )

        # Waktu server sekarang dan target selesai shift untuk countdown timer.
        shift_server_now = timezone.now()
        shift_target_end = None
        shift_waktu_habis = False

        if shift_aktif.jadwal_shift:

            # Target selesai = jam_selesai JadwalShift hari ini.
            # Shift 3 (15:00–00:00) melewati tengah malam → target jatuh ke hari berikutnya.
            jadwal = shift_aktif.jadwal_shift
            target_date = jadwal.tanggal
            import datetime as _datetime

            if jadwal.jam_selesai <= jadwal.jam_mulai:

                target_date = jadwal.tanggal + timedelta(days=1)

            naive_target = _datetime.datetime.combine(
                target_date, jadwal.jam_selesai
            )
            shift_target_end = timezone.make_aware(
                naive_target, timezone.get_current_timezone()
            )
            shift_waktu_habis = (
                shift_target_end is not None and timezone.now() >= shift_target_end
            )

    context = {
        "shift_aktif": shift_aktif,
        "shift_server_now": shift_server_now,
        "shift_target_end": shift_target_end,
        "shift_waktu_habis": shift_waktu_habis,
        "pesanan_hari_ini": pesanan_hari_ini,
        "pesanan_menunggu": pesanan_menunggu,
        "pesanan_dikonfirmasi": pesanan_dikonfirmasi,
        "total_penjualan": total_penjualan,
    }

    return render(
        request,
        "kasir/dashboard.html",
        context,
    )


# =========================================================
# DATA MEJA
# =========================================================


# =========================================================
# DAFTAR MEJA
# =========================================================


@role_required("ADMIN")
def daftar_meja(request):

    meja = Meja.objects.order_by("nomor")

    context = {
        "meja": meja,
    }

    return render(
        request,
        "orders/daftar_meja.html",
        context,
    )


# =========================================================
# TAMBAH MEJA
# =========================================================


@role_required("ADMIN")
def tambah_meja(request):

    if request.method == "POST":

        nomor = request.POST.get("nomor")
        status_aktif = request.POST.get("status_aktif") == "on"

        Meja.objects.create(
            nomor=nomor,
            status_aktif=status_aktif,
        )

        return redirect("daftar_meja")

    return render(
        request,
        "orders/tambah_meja.html",
    )


# =========================================================
# EDIT MEJA
# =========================================================


@role_required("ADMIN")
def edit_meja(request, id):

    meja = get_object_or_404(
        Meja,
        id=id,
    )

    if request.method == "POST":

        nomor = request.POST.get("nomor")
        status_aktif = request.POST.get("status_aktif") == "on"

        meja.nomor = nomor
        meja.status_aktif = status_aktif

        meja.save()

        return redirect("daftar_meja")

    context = {
        "meja": meja,
    }

    return render(
        request,
        "orders/edit_meja.html",
        context,
    )


# =========================================================
# UBAH STATUS MEJA
# =========================================================


@role_required("ADMIN")
@require_POST
def ubah_status_meja(request, id):

    meja = get_object_or_404(
        Meja,
        id=id,
    )

    meja.status_aktif = not meja.status_aktif
    meja.save()

    return redirect("daftar_meja")


# =========================================================
# LIHAT QR CODE MEJA
# =========================================================


@role_required("ADMIN")
def lihat_qr_meja(request, id):

    meja = get_object_or_404(
        Meja,
        id=id,
    )

    qr_file = generate_qr_code(
        meja,
        request,
    )

    response = HttpResponse(
        qr_file.read(),
        content_type="image/png",
    )

    response["Content-Disposition"] = f'inline; filename="qr-meja-{meja.nomor}.png"'

    return response


# =========================================================
# DOWNLOAD QR CODE MEJA
# =========================================================


@role_required("ADMIN")
def download_qr_meja(request, id):

    meja = get_object_or_404(
        Meja,
        id=id,
    )

    qr_file = generate_qr_code(
        meja,
        request,
    )

    response = HttpResponse(
        qr_file.read(),
        content_type="image/png",
    )

    response["Content-Disposition"] = f'attachment; filename="qr-meja-{meja.nomor}.png"'

    return response


# =========================================================
# GENERATOR QR CODE TAKE AWAY
# =========================================================


def generate_qr_takeaway(request):

    import qrcode
    from io import BytesIO

    # URL katalog Take Away
    url = request.build_absolute_uri(reverse("katalog_takeaway_pelanggan"))

    # Membuat QR Code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )

    qr.add_data(url)
    qr.make(fit=True)

    gambar = qr.make_image(
        fill_color="black",
        back_color="white",
    )

    # Simpan gambar ke memory
    buffer = BytesIO()

    gambar.save(buffer, "PNG")

    buffer.seek(0)

    return buffer


# =========================================================
# LIHAT QR CODE TAKE AWAY
# =========================================================


@role_required("ADMIN")
def lihat_qr_takeaway(request):

    qr_file = generate_qr_takeaway(request)

    response = HttpResponse(
        qr_file.read(),
        content_type="image/png",
    )

    response["Content-Disposition"] = 'inline; filename="qr-takeaway.png"'

    return response


# =========================================================
# DOWNLOAD QR CODE TAKE AWAY
# =========================================================


@role_required("ADMIN")
def download_qr_takeaway(request):

    qr_file = generate_qr_takeaway(request)

    response = HttpResponse(
        qr_file.read(),
        content_type="image/png",
    )

    response["Content-Disposition"] = 'attachment; filename="qr-takeaway.png"'

    return response


# =========================================================
# DATA PEMESANAN KASIR
# =========================================================


@role_required("KASIR")
def daftar_pesanan(request):

    shift_aktif = get_shift_aktif(request)

    # =====================================
    # QUERY PESANAN
    # =====================================

    if shift_aktif and shift_aktif.jadwal_shift:

        pesanan_shift = Pesanan.objects.filter(
            Q(shift_kasir__jadwal_shift=shift_aktif.jadwal_shift)
            | Q(
                sumber_pesanan="PELANGGAN",
                jadwal_shift=shift_aktif.jadwal_shift,
            )
        ).distinct()

    else:

        pesanan_shift = Pesanan.objects.none()

    # =====================================
    # STATISTIK PESANAN
    # =====================================

    total_pesanan = pesanan_shift.count()

    pesanan_menunggu = pesanan_shift.filter(
        status_pesanan="MENUNGGU_KONFIRMASI"
    ).count()

    pesanan_diproses = pesanan_shift.filter(status_pesanan="DIPROSES").count()

    pesanan_selesai = pesanan_shift.filter(status_pesanan="SELESAI").count()

    # =====================================
    # DAFTAR PESANAN
    # =====================================

    pesanan = pesanan_shift.select_related(
        "meja",
        "shift_kasir",
        "pembayaran",
    ).order_by("-waktu_pesanan")

    # =====================================
    # PENCARIAN
    # =====================================

    pencarian = request.GET.get("cari", "").strip()

    if pencarian:

        pesanan = pesanan.filter(
            Q(kode_pesanan__icontains=pencarian)
            | Q(nama_pelanggan__icontains=pencarian)
        )

    # =====================================
    # FILTER STATUS
    # =====================================

    status_filter = request.GET.get("status", "").strip()

    if status_filter:

        pesanan = pesanan.filter(status_pesanan=status_filter)

    # =====================================
    # FILTER JENIS LAYANAN
    # =====================================

    layanan_filter = request.GET.get("layanan", "").strip()

    if layanan_filter:

        pesanan = pesanan.filter(jenis_layanan=layanan_filter)

    # =====================================
    # CONTEXT
    # =====================================

    context = {
        "shift_aktif": shift_aktif,
        "pesanan": pesanan,
        "pencarian": pencarian,
        "status_filter": status_filter,
        "layanan_filter": layanan_filter,
        "total_pesanan": total_pesanan,
        "pesanan_menunggu": pesanan_menunggu,
        "pesanan_diproses": pesanan_diproses,
        "pesanan_selesai": pesanan_selesai,
        "status_choices": Pesanan.STATUS_PESANAN_CHOICES,
        "layanan_choices": Pesanan.JENIS_LAYANAN_CHOICES,
    }

    return render(
        request,
        "kasir/data_pemesanan.html",
        context,
    )


@role_required("KASIR")
def detail_pesanan(request, id):

    shift_aktif = get_shift_aktif(request)

    pesanan = get_object_or_404(
        Pesanan.objects.select_related("meja", "shift_kasir", "pembayaran"),
        id=id,
    )

    # Pesanan kasir: wajib shift aktif dan milik jadwal shift yang sama.
    # Pesanan mandiri pelanggan: tetap bisa dibuka tanpa shift aktif.
    if pesanan.sumber_pesanan == "KASIR":
        if not shift_aktif or not shift_aktif.jadwal_shift:
            messages.error(request, "Anda tidak memiliki shift aktif.")
            return redirect("daftar_pesanan")
        if (
            pesanan.shift_kasir_id is None
            or pesanan.shift_kasir.jadwal_shift_id != shift_aktif.jadwal_shift_id
        ):
            messages.error(request, "Pesanan tidak ditemukan pada shift aktif Anda.")
            return redirect("daftar_pesanan")

    detail = DetailPesanan.objects.filter(pesanan=pesanan).select_related("menu")

    context = {
        "pesanan": pesanan,
        "detail": detail,
    }

    return render(
        request,
        "kasir/detail_pemesanan.html",
        context,
    )


# =========================================================
# PILIH LAYANAN
# =========================================================


@role_required("KASIR")
def pilih_layanan(request):

    return render(
        request,
        "kasir/pilih_layanan.html",
    )


# =========================================================
# PEMESANAN DINE IN
# =========================================================


@role_required("KASIR")
def dinein(request):

    meja = Meja.objects.filter(status_aktif=True).order_by("nomor")

    menu = (
        Menu.objects.filter(status_tersedia=True)
        .select_related("kategori")
        .order_by(
            "kategori__nama",
            "nama",
        )
    )

    kategori_list = KategoriMenu.objects.filter(status_aktif=True).order_by("nama")

    if request.method == "POST":

        nama_pelanggan = request.POST.get("nama_pelanggan")
        meja_id = request.POST.get("meja")
        detail_pesanan_json = request.POST.get("detail_pesanan")

        if not nama_pelanggan:

            context = {
                "meja": meja,
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Nama pemesan wajib diisi.",
            }

            return render(
                request,
                "kasir/dinein.html",
                context,
            )

        if not meja_id:

            context = {
                "meja": meja,
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Meja wajib dipilih.",
            }

            return render(
                request,
                "kasir/dinein.html",
                context,
            )

        meja_pesanan = get_object_or_404(
            Meja,
            id=meja_id,
            status_aktif=True,
        )

        if not detail_pesanan_json:

            context = {
                "meja": meja,
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Belum ada menu yang dipilih.",
            }

            return render(
                request,
                "kasir/dinein.html",
                context,
            )

        try:

            detail_pesanan = json.loads(detail_pesanan_json)

        except json.JSONDecodeError:

            context = {
                "meja": meja,
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Data pesanan tidak valid.",
            }

            return render(
                request,
                "kasir/dinein.html",
                context,
            )

        if not isinstance(detail_pesanan, list) or not detail_pesanan:

            context = {
                "meja": meja,
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Belum ada menu yang dipilih.",
            }

            return render(
                request,
                "kasir/dinein.html",
                context,
            )

        # Memastikan kasir memiliki shift aktif
        shift_aktif = get_shift_aktif(request)

        if not shift_aktif or not shift_aktif.jadwal_shift:

            context = {
                "meja": meja,
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Anda belum memiliki shift aktif.",
            }

            return render(
                request,
                "kasir/dinein.html",
                context,
            )

        with transaction.atomic():

            jumlah_pesanan = Pesanan.objects.count() + 1
            kode_pesanan = f"DB-{jumlah_pesanan:04d}"

            pesanan = Pesanan.objects.create(
                kode_pesanan=kode_pesanan,
                nama_pelanggan=nama_pelanggan,
                jenis_layanan="DINE_IN",
                meja=meja_pesanan,
                shift_kasir=shift_aktif,
                jadwal_shift=shift_aktif.jadwal_shift,
                status_pesanan="MENUNGGU_KONFIRMASI",
            )

            for item in detail_pesanan:

                menu_id = item.get("menu_id")
                jumlah = item.get("jumlah")

                try:
                    jumlah = int(jumlah)

                except (TypeError, ValueError):
                    raise ValueError("Jumlah menu tidak valid.")

                if jumlah <= 0:
                    raise ValueError("Jumlah menu harus lebih dari 0.")

                menu_item = get_object_or_404(
                    Menu,
                    id=menu_id,
                    status_tersedia=True,
                )

                DetailPesanan.objects.create(
                    pesanan=pesanan,
                    menu=menu_item,
                    jumlah=jumlah,
                )

        return redirect(
            "detail_pesanan",
            id=pesanan.id,
        )

    context = {
        "meja": meja,
        "menu": menu,
        "kategori_list": kategori_list,
    }

    return render(
        request,
        "kasir/dinein.html",
        context,
    )


# =========================================================
# PEMESANAN TAKE AWAY
# =========================================================


@role_required("KASIR")
def takeaway(request):

    menu = (
        Menu.objects.filter(status_tersedia=True)
        .select_related("kategori")
        .order_by(
            "kategori__nama",
            "nama",
        )
    )

    kategori_list = KategoriMenu.objects.filter(status_aktif=True).order_by("nama")

    if request.method == "POST":

        nama_pelanggan = request.POST.get("nama_pelanggan")
        detail_pesanan_json = request.POST.get("detail_pesanan")

        if not nama_pelanggan:

            context = {
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Nama pemesan wajib diisi.",
            }

            return render(
                request,
                "kasir/takeaway.html",
                context,
            )

        if not detail_pesanan_json:

            context = {
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Belum ada menu yang dipilih.",
            }

            return render(
                request,
                "kasir/takeaway.html",
                context,
            )

        try:

            detail_pesanan = json.loads(detail_pesanan_json)

        except json.JSONDecodeError:

            context = {
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Data pesanan tidak valid.",
            }

            return render(
                request,
                "kasir/takeaway.html",
                context,
            )

        if not isinstance(detail_pesanan, list) or not detail_pesanan:

            context = {
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Belum ada menu yang dipilih.",
            }

            return render(
                request,
                "kasir/takeaway.html",
                context,
            )

        # Memastikan kasir memiliki shift aktif
        shift_aktif = get_shift_aktif(request)

        if not shift_aktif or not shift_aktif.jadwal_shift:

            context = {
                "menu": menu,
                "kategori_list": kategori_list,
                "error": "Anda belum memiliki shift aktif.",
            }

            return render(
                request,
                "kasir/takeaway.html",
                context,
            )

        with transaction.atomic():

            jumlah_pesanan = Pesanan.objects.count() + 1
            kode_pesanan = f"DB-{jumlah_pesanan:04d}"

            pesanan = Pesanan.objects.create(
                kode_pesanan=kode_pesanan,
                nama_pelanggan=nama_pelanggan,
                jenis_layanan="TAKE_AWAY",
                meja=None,
                shift_kasir=shift_aktif,
                jadwal_shift=shift_aktif.jadwal_shift,
                status_pesanan="MENUNGGU_KONFIRMASI",
            )

            for item in detail_pesanan:

                menu_id = item.get("menu_id")
                jumlah = item.get("jumlah")

                try:
                    jumlah = int(jumlah)

                except (TypeError, ValueError):
                    raise ValueError("Jumlah menu tidak valid.")

                if jumlah <= 0:
                    raise ValueError("Jumlah menu harus lebih dari 0.")

                menu_item = get_object_or_404(
                    Menu,
                    id=menu_id,
                    status_tersedia=True,
                )

                DetailPesanan.objects.create(
                    pesanan=pesanan,
                    menu=menu_item,
                    jumlah=jumlah,
                )

        return redirect(
            "detail_pesanan",
            id=pesanan.id,
        )

    context = {
        "menu": menu,
        "kategori_list": kategori_list,
    }

    return render(
        request,
        "kasir/takeaway.html",
        context,
    )


# =====================================================
# MONITORING PESANAN ADMIN (READ ONLY)
# =====================================================


@role_required("ADMIN")
def admin_daftar_pesanan(request):

    pesanan = Pesanan.objects.select_related("meja").order_by("-waktu_pesanan")

    # Pencarian pesanan
    pencarian = request.GET.get("cari", "").strip()

    if pencarian:
        pesanan = pesanan.filter(
            Q(kode_pesanan__icontains=pencarian)
            | Q(nama_pelanggan__icontains=pencarian)
        )

    # Filter status
    status_filter = request.GET.get("status", "").strip()

    if status_filter:
        pesanan = pesanan.filter(status_pesanan=status_filter)

    # Statistik seluruh pesanan
    context = {
        "pesanan": pesanan,
        "pencarian": pencarian,
        "status_filter": status_filter,
        "jumlah_pesanan": Pesanan.objects.count(),
        "jumlah_menunggu": Pesanan.objects.filter(
            status_pesanan="MENUNGGU_KONFIRMASI"
        ).count(),
        "jumlah_diproses": Pesanan.objects.filter(status_pesanan="DIPROSES").count(),
        "jumlah_selesai": Pesanan.objects.filter(status_pesanan="SELESAI").count(),
        "status_choices": Pesanan.STATUS_PESANAN_CHOICES,
    }

    return render(
        request,
        "admin_dashboard/daftar_pesanan.html",
        context,
    )


# =====================================================
# DETAIL PESANAN ADMIN
# =====================================================


@role_required("ADMIN")
def admin_detail_pesanan(request, id):

    pesanan = get_object_or_404(
        Pesanan.objects.select_related("meja"),
        id=id,
    )

    detail_pesanan = pesanan.detail_pesanan.select_related("menu").all()

    context = {
        "pesanan": pesanan,
        "detail_pesanan": detail_pesanan,
    }

    return render(
        request,
        "admin_dashboard/detail_pesanan.html",
        context,
    )


# =====================================================
# KONFIRMASI PESANAN KASIR
# =====================================================


# =========================================================
# KONFIRMASI PESANAN KASIR
# =========================================================


@role_required("KASIR")
def konfirmasi_pesanan(request, id):

    if request.method != "POST":
        return redirect("daftar_pesanan")

    shift_aktif = get_shift_aktif(request)

    if not shift_aktif or not shift_aktif.jadwal_shift:

        messages.error(
            request,
            "Anda tidak memiliki shift aktif.",
        )

        return redirect("daftar_pesanan")

    try:

        with transaction.atomic():

            # Kunci pesanan agar tidak dikonfirmasi bersamaan
            pesanan = get_object_or_404(
                Pesanan.objects.select_for_update(),
                id=id,
            )

            # Pastikan pesanan masih menunggu konfirmasi
            if pesanan.status_pesanan != "MENUNGGU_KONFIRMASI":

                messages.error(
                    request,
                    "Pesanan tidak dapat dikonfirmasi karena statusnya sudah berubah.",
                )

                return redirect("daftar_pesanan")

            # =====================================
            # VALIDASI SUMBER PESANAN
            # =====================================

            if pesanan.sumber_pesanan == "PELANGGAN":

                # Pesanan QR harus belum memiliki shift
                if pesanan.shift_kasir is not None:

                    messages.error(
                        request,
                        "Pesanan pelanggan sudah ditangani oleh kasir lain.",
                    )

                    return redirect("daftar_pesanan")

                # Masukkan pesanan ke shift kasir yang mengonfirmasi
                pesanan.shift_kasir = shift_aktif
                pesanan.jadwal_shift = shift_aktif.jadwal_shift

            else:

                # Pesanan kasir hanya boleh dikonfirmasi
                # oleh kasir dalam jadwal shift yang sama
                if (
                    not pesanan.shift_kasir
                    or pesanan.shift_kasir.jadwal_shift_id
                    != shift_aktif.jadwal_shift_id
                ):

                    messages.error(
                        request,
                        "Pesanan bukan bagian dari jadwal shift Anda.",
                    )

                    return redirect("daftar_pesanan")

            # =====================================
            # KONFIRMASI PESANAN
            # =====================================

            pesanan.status_pesanan = "DIKONFIRMASI"

            pesanan.save(
                update_fields=[
                    "shift_kasir",
                    "jadwal_shift",
                    "status_pesanan",
                ]
            )

            # Teruskan otomatis ke dapur
            teruskan_pesanan_ke_dapur(pesanan)

        messages.success(
            request,
            f"Pesanan {pesanan.kode_pesanan} berhasil dikonfirmasi dan diteruskan ke dapur.",
        )

    except ValueError as error:

        messages.error(
            request,
            str(error),
        )

    return redirect("daftar_pesanan")


# =====================================================
# BATALKAN PESANAN KASIR
# =====================================================


@role_required("KASIR")
def batalkan_pesanan(request, id):

    # Pembatalan hanya boleh melalui POST
    if request.method != "POST":
        return redirect("daftar_pesanan")

    shift_aktif = get_shift_aktif(request)

    if not shift_aktif or not shift_aktif.jadwal_shift:

        messages.error(
            request,
            "Anda tidak memiliki shift aktif.",
        )

        return redirect("daftar_pesanan")

    try:

        with transaction.atomic():

            pesanan = get_object_or_404(
                Pesanan.objects.select_for_update().select_related("meja"),
                Q(id=id)
                & (
                    Q(shift_kasir__jadwal_shift=shift_aktif.jadwal_shift)
                    | Q(jadwal_shift=shift_aktif.jadwal_shift)
                ),
            )

            # Hanya pesanan yang belum dikonfirmasi
            # yang boleh dibatalkan.

            if pesanan.status_pesanan != "MENUNGGU_KONFIRMASI":

                messages.error(
                    request,
                    "Pesanan tidak dapat dibatalkan karena sudah dikonfirmasi atau statusnya telah berubah.",
                )

                return redirect("daftar_pesanan")

            # Ubah status tanpa menghapus data pesanan
            pesanan.status_pesanan = "DIBATALKAN"
            pesanan.save(update_fields=["status_pesanan"])

            # Bebaskan meja dine-in jika tidak ada pesanan aktif lain
            if pesanan.meja and pesanan.jenis_layanan == "DINE_IN":
                masih_aktif = Pesanan.objects.filter(
                    meja=pesanan.meja,
                    jenis_layanan="DINE_IN",
                ).exclude(
                    status_pesanan__in=["SELESAI", "DIBATALKAN"]
                ).exists()
                if not masih_aktif and pesanan.meja.status_meja == "TERISI":
                    pesanan.meja.status_meja = "KOSONG"
                    pesanan.meja.save(update_fields=["status_meja"])

        messages.success(
            request,
            f"Pesanan {pesanan.kode_pesanan} berhasil dibatalkan.",
        )

    except Exception:
        messages.error(
            request,
            "Terjadi kesalahan saat membatalkan pesanan.",
        )

    return redirect("daftar_pesanan")


# =========================================================
# EDIT PESANAN KASIR
# =========================================================


@role_required("KASIR")
def edit_pesanan(request, id):

    shift_aktif = get_shift_aktif(request)

    pesanan = get_object_or_404(
        Pesanan.objects.select_related("meja", "shift_kasir"),
        id=id,
    )

    # Pesanan kasir: wajib shift aktif dan harus milik jadwal shift yang sama.
    # Pesanan mandiri pelanggan: tidak terikat shift_kasir, kasir tetap bisa edit saat status masih menunggu konfirmasi.
    if pesanan.sumber_pesanan == "KASIR":
        if not shift_aktif or not shift_aktif.jadwal_shift:
            messages.error(
                request,
                "Anda tidak memiliki shift aktif.",
            )
            return redirect("daftar_pesanan")

        if (
            pesanan.shift_kasir_id is None
            or pesanan.shift_kasir.jadwal_shift_id != shift_aktif.jadwal_shift_id
        ):
            messages.error(
                request,
                "Pesanan tidak ditemukan pada shift aktif Anda.",
            )
            return redirect("daftar_pesanan")

    # Hanya pesanan yang belum dikonfirmasi yang boleh diedit
    if pesanan.status_pesanan != "MENUNGGU_KONFIRMASI":

        messages.error(
            request,
            "Pesanan tidak dapat diedit karena sudah dikonfirmasi atau statusnya telah berubah.",
        )

        return redirect("daftar_pesanan")

    # Ambil detail pesanan saat ini
    detail_pesanan = DetailPesanan.objects.filter(pesanan=pesanan).select_related(
        "menu"
    )

    # Ambil menu yang tersedia dan menu lama yang sudah ada
    # pada pesanan agar tetap dapat ditampilkan ketika diedit.
    menu_lama_ids = detail_pesanan.values_list(
        "menu_id",
        flat=True,
    )

    menu = (
        Menu.objects.filter(Q(status_tersedia=True) | Q(id__in=menu_lama_ids))
        .select_related("kategori")
        .order_by(
            "kategori__nama",
            "nama",
        )
    )

    # Ambil meja aktif dan tetap sertakan meja pesanan saat ini
    meja = Meja.objects.filter(Q(status_aktif=True) | Q(id=pesanan.meja_id)).order_by(
        "nomor"
    )

    # =====================================================
    # PROSES SIMPAN PERUBAHAN
    # =====================================================

    if request.method == "POST":

        nama_pelanggan = request.POST.get(
            "nama_pelanggan",
            "",
        ).strip()

        meja_id = request.POST.get("meja", "").strip()

        detail_pesanan_json = request.POST.get(
            "detail_pesanan",
            "",
        )

        # Validasi nama pelanggan
        if not nama_pelanggan:

            messages.error(
                request,
                "Nama pelanggan wajib diisi.",
            )

            return redirect("edit_pesanan", id=pesanan.id)

        # Validasi data detail pesanan
        if not detail_pesanan_json:

            messages.error(
                request,
                "Belum ada menu yang dipilih.",
            )

            return redirect("edit_pesanan", id=pesanan.id)

        try:

            data_detail = json.loads(detail_pesanan_json)

        except json.JSONDecodeError:

            messages.error(
                request,
                "Data menu tidak valid.",
            )

            return redirect("edit_pesanan", id=pesanan.id)

        if not isinstance(data_detail, list) or not data_detail:

            messages.error(
                request,
                "Pesanan harus memiliki minimal satu menu.",
            )

            return redirect("edit_pesanan", id=pesanan.id)

        # Validasi meja untuk Dine In
        meja_pesanan = None

        if pesanan.jenis_layanan == "DINE_IN":

            if not meja_id:

                messages.error(
                    request,
                    "Meja wajib dipilih untuk pesanan Dine In.",
                )

                return redirect("edit_pesanan", id=pesanan.id)

            meja_pesanan = get_object_or_404(
                Meja,
                id=meja_id,
                status_aktif=True,
            )

        # Take Away tidak menggunakan meja
        elif pesanan.jenis_layanan == "TAKE_AWAY":

            meja_pesanan = None

        else:

            messages.error(
                request,
                "Jenis layanan pesanan tidak valid.",
            )

            return redirect("daftar_pesanan")

        # Validasi semua item sebelum menyimpan perubahan
        item_valid = []
        menu_ids = set()

        try:

            for item in data_detail:

                menu_id = int(item.get("menu_id"))
                jumlah = int(item.get("jumlah"))

                if jumlah <= 0:
                    raise ValueError("Jumlah menu harus lebih dari 0.")

                if menu_id in menu_ids:
                    raise ValueError("Menu yang sama tidak boleh dikirim berulang.")

                menu_ids.add(menu_id)

                menu_item = Menu.objects.get(id=menu_id)

                # Menu baru harus tersedia.
                # Menu lama tetap boleh dipertahankan meskipun
                # status ketersediaannya sudah berubah.
                menu_sudah_dipesan = DetailPesanan.objects.filter(
                    pesanan=pesanan,
                    menu_id=menu_id,
                ).exists()

                if not menu_item.status_tersedia and not menu_sudah_dipesan:

                    raise ValueError(f"Menu {menu_item.nama} sudah tidak tersedia.")

                item_valid.append(
                    {
                        "menu": menu_item,
                        "jumlah": jumlah,
                    }
                )

        except (TypeError, ValueError, Menu.DoesNotExist) as error:

            messages.error(
                request,
                str(error) or "Data menu tidak valid.",
            )

            return redirect("edit_pesanan", id=pesanan.id)

        # =================================================
        # SIMPAN DENGAN TRANSAKSI DATABASE
        # =================================================

        try:

            with transaction.atomic():

                # Kunci data pesanan agar tidak diedit bersamaan
                if shift_aktif and shift_aktif.jadwal_shift:
                    pesanan = Pesanan.objects.select_for_update().get(id=id)
                    if pesanan.sumber_pesanan == "KASIR":
                        if (
                            pesanan.shift_kasir_id is None
                            or pesanan.shift_kasir.jadwal_shift_id != shift_aktif.jadwal_shift_id
                        ):
                            raise ValueError("Pesanan tidak ditemukan pada shift aktif Anda.")
                else:
                    pesanan = Pesanan.objects.select_for_update().get(
                        id=id,
                        sumber_pesanan="PELANGGAN",
                    )

                # Periksa ulang status sebelum menyimpan
                if pesanan.status_pesanan != "MENUNGGU_KONFIRMASI":

                    messages.error(
                        request,
                        "Pesanan sudah berubah status dan tidak dapat diedit.",
                    )

                    return redirect("daftar_pesanan")

                # Update informasi utama pesanan
                pesanan.nama_pelanggan = nama_pelanggan
                pesanan.meja = meja_pesanan

                pesanan.save(
                    update_fields=[
                        "nama_pelanggan",
                        "meja",
                    ]
                )

                # Ambil detail lama
                detail_lama = {
                    detail.menu_id: detail
                    for detail in DetailPesanan.objects.filter(pesanan=pesanan)
                }

                menu_baru_ids = set()

                # Update detail lama atau tambahkan detail baru
                for item in item_valid:

                    menu_item = item["menu"]
                    jumlah = item["jumlah"]

                    menu_baru_ids.add(menu_item.id)

                    if menu_item.id in detail_lama:

                        detail = detail_lama[menu_item.id]
                        detail.jumlah = jumlah

                        detail.save()

                    else:

                        DetailPesanan.objects.create(
                            pesanan=pesanan,
                            menu=menu_item,
                            jumlah=jumlah,
                        )

                # Hapus detail menu yang sudah tidak dipilih
                DetailPesanan.objects.filter(
                    pesanan=pesanan,
                ).exclude(
                    menu_id__in=menu_baru_ids,
                ).delete()

            messages.success(
                request,
                f"Pesanan {pesanan.kode_pesanan} berhasil diperbarui.",
            )

            return redirect(
                "detail_pesanan",
                id=pesanan.id,
            )

        except Exception as error:

            import traceback
            traceback.print_exc()

            messages.error(
                request,
                "Terjadi kesalahan saat memperbarui pesanan: " + str(error),
            )

            return redirect(
                "edit_pesanan",
                id=pesanan.id,
            )

    # =====================================================
    # TAMPILKAN HALAMAN EDIT
    # =====================================================

    context = {
        "pesanan": pesanan,
        "detail_pesanan": detail_pesanan,
        "menu": menu,
        "meja": meja,
    }

    return render(
        request,
        "kasir/edit_pesanan.html",
        context,
    )


# =========================================================
# HELPER VALIDASI MENU PESANAN PELANGGAN
# =========================================================


def validasi_item_pesanan_pelanggan(daftar_menu):

    if not isinstance(daftar_menu, list) or not daftar_menu:
        return None, "Keranjang masih kosong."

    item_terpilih = {}

    for item in daftar_menu:

        if not isinstance(item, dict):
            return None, "Format data menu tidak valid."

        menu_id_raw = item.get("id")
        jumlah_raw = item.get("jumlah")

        if menu_id_raw is None or jumlah_raw is None:
            return None, "Data menu atau jumlah tidak lengkap."

        # Tolak boolean dan angka desimal
        if isinstance(menu_id_raw, bool) or isinstance(jumlah_raw, bool):
            return None, "Data menu atau jumlah tidak valid."

        try:
            menu_id = int(menu_id_raw)
            jumlah = int(jumlah_raw)

        except (TypeError, ValueError, OverflowError):
            return None, "Data menu atau jumlah tidak valid."

        # Pastikan nilai bukan angka desimal yang dipotong int()
        if str(menu_id_raw).strip() not in (str(menu_id),):
            return None, "ID menu tidak valid."

        if str(jumlah_raw).strip() not in (str(jumlah),):
            return None, "Jumlah menu tidak valid."

        if menu_id <= 0:
            return None, "ID menu tidak valid."

        if jumlah <= 0 or jumlah > 99:
            return None, "Jumlah menu harus antara 1 sampai 99."

        item_terpilih[menu_id] = item_terpilih.get(menu_id, 0) + jumlah

        if item_terpilih[menu_id] > 99:
            return None, "Jumlah setiap menu maksimal 99."

    return item_terpilih, None


# =========================================================
# HELPER MENYIMPAN DETAIL PESANAN PELANGGAN
# =========================================================


def simpan_detail_pesanan_pelanggan(pesanan, item_terpilih):

    menu_tersedia = Menu.objects.filter(
        id__in=item_terpilih.keys(),
        status_tersedia=True,
        kategori__status_aktif=True,
    )

    menu_map = {item.id: item for item in menu_tersedia}

    if len(menu_map) != len(item_terpilih):
        raise ValueError("Ada menu yang sudah tidak tersedia.")

    total_harga = Decimal("0.00")

    for menu_id, jumlah in item_terpilih.items():

        menu_item = menu_map[menu_id]

        DetailPesanan.objects.create(
            pesanan=pesanan,
            menu=menu_item,
            jumlah=jumlah,
        )

        total_harga += menu_item.harga * jumlah

    pesanan.total_harga = total_harga

    pesanan.save(update_fields=["total_harga"])


# =========================================================
# PEMESANAN DINE IN DARI QR MEJA
# =========================================================


@require_POST
@csrf_protect
def buat_pesanan_pelanggan(request):

    try:

        data = json.loads(request.body)

        if not isinstance(data, dict):
            return JsonResponse(
                {
                    "success": False,
                    "message": "Format data pesanan tidak valid.",
                },
                status=400,
            )

        nama_pelanggan = data.get("nama")
        qr_token = data.get("qr_token")
        daftar_menu = data.get("items")

        # =====================================
        # VALIDASI NAMA PELANGGAN
        # =====================================

        if not isinstance(nama_pelanggan, str):
            return JsonResponse(
                {
                    "success": False,
                    "message": "Nama pelanggan wajib diisi.",
                },
                status=400,
            )

        nama_pelanggan = nama_pelanggan.strip()

        if not nama_pelanggan:
            return JsonResponse(
                {
                    "success": False,
                    "message": "Nama pelanggan wajib diisi.",
                },
                status=400,
            )

        if len(nama_pelanggan) > 100:
            return JsonResponse(
                {
                    "success": False,
                    "message": "Nama pelanggan maksimal 100 karakter.",
                },
                status=400,
            )

        # =====================================
        # VALIDASI QR MEJA
        # =====================================

        if not qr_token:
            return JsonResponse(
                {
                    "success": False,
                    "message": "QR meja tidak ditemukan.",
                },
                status=400,
            )

        meja = Meja.objects.filter(
            qr_token=qr_token,
            status_aktif=True,
        ).first()

        if not meja:
            return JsonResponse(
                {
                    "success": False,
                    "message": "Meja tidak ditemukan atau tidak aktif.",
                },
                status=404,
            )

        if meja.status_meja == "PERLU_DIBERSIHKAN":
            return JsonResponse(
                {
                    "success": False,
                    "message": "Meja sedang dibersihkan dan belum bisa digunakan.",
                },
                status=400,
            )

        # =====================================
        # VALIDASI ITEM PESANAN
        # =====================================

        item_terpilih, error = validasi_item_pesanan_pelanggan(daftar_menu)

        if error:
            return JsonResponse(
                {
                    "success": False,
                    "message": error,
                },
                status=400,
            )

        # =====================================
        # SIMPAN PESANAN DINE IN
        # =====================================

        with transaction.atomic():

            # Kunci meja agar tidak diproses bersamaan
            meja = Meja.objects.select_for_update().get(id=meja.id)

            if not meja.status_aktif:
                return JsonResponse(
                    {
                        "success": False,
                        "message": "Meja sudah tidak aktif.",
                    },
                    status=400,
                )

            if meja.status_meja == "PERLU_DIBERSIHKAN":
                return JsonResponse(
                    {
                        "success": False,
                        "message": "Meja sedang dibersihkan.",
                    },
                    status=400,
                )

            kode_pesanan = f"DBP-{uuid.uuid4().hex[:10].upper()}"

            jadwal_aktif = _get_jadwal_shift_aktif_now()
            pesanan = Pesanan.objects.create(
                kode_pesanan=kode_pesanan,
                nama_pelanggan=nama_pelanggan,
                jenis_layanan="DINE_IN",
                sumber_pesanan="PELANGGAN",
                meja=meja,
                shift_kasir=None,
                jadwal_shift=jadwal_aktif,
                status_pesanan="MENUNGGU_KONFIRMASI",
            )

            simpan_detail_pesanan_pelanggan(
                pesanan,
                item_terpilih,
            )

            if meja.status_meja == "KOSONG":
                meja.status_meja = "TERISI"

                meja.save(update_fields=["status_meja"])

        return JsonResponse(
            {
                "success": True,
                "message": "Pesanan berhasil dibuat.",
                "kode_pesanan": pesanan.kode_pesanan,
                "total_harga": float(pesanan.total_harga),
                "status_url": reverse(
                    "status_pesanan_pelanggan",
                    kwargs={
                        "token": pesanan.token_pelanggan,
                    },
                ),
            }
        )

    except json.JSONDecodeError:

        return JsonResponse(
            {
                "success": False,
                "message": "Format data pesanan tidak valid.",
            },
            status=400,
        )

    except ValueError as error:

        return JsonResponse(
            {
                "success": False,
                "message": str(error),
            },
            status=400,
        )

    except Exception:

        return JsonResponse(
            {
                "success": False,
                "message": "Terjadi kesalahan saat menyimpan pesanan.",
            },
            status=500,
        )


# =========================================================
# PEMESANAN TAKE AWAY DARI QR UMUM
# =========================================================


@require_POST
@csrf_protect
def buat_pesanan_takeaway_pelanggan(request):

    try:

        data = json.loads(request.body)

        if not isinstance(data, dict):
            return JsonResponse(
                {
                    "success": False,
                    "message": "Format data pesanan tidak valid.",
                },
                status=400,
            )

        nama_pelanggan = data.get("nama")
        daftar_menu = data.get("items")

        # =====================================
        # VALIDASI NAMA PELANGGAN
        # =====================================

        if not isinstance(nama_pelanggan, str):
            return JsonResponse(
                {
                    "success": False,
                    "message": "Nama pelanggan wajib diisi.",
                },
                status=400,
            )

        nama_pelanggan = nama_pelanggan.strip()

        if not nama_pelanggan:
            return JsonResponse(
                {
                    "success": False,
                    "message": "Nama pelanggan wajib diisi.",
                },
                status=400,
            )

        if len(nama_pelanggan) > 100:
            return JsonResponse(
                {
                    "success": False,
                    "message": "Nama pelanggan maksimal 100 karakter.",
                },
                status=400,
            )

        # =====================================
        # VALIDASI ITEM PESANAN
        # =====================================

        item_terpilih, error = validasi_item_pesanan_pelanggan(daftar_menu)

        if error:
            return JsonResponse(
                {
                    "success": False,
                    "message": error,
                },
                status=400,
            )

        # =====================================
        # SIMPAN PESANAN TAKE AWAY
        # =====================================

        with transaction.atomic():

            kode_pesanan = f"DBP-{uuid.uuid4().hex[:10].upper()}"

            jadwal_aktif = _get_jadwal_shift_aktif_now()
            pesanan = Pesanan.objects.create(
                kode_pesanan=kode_pesanan,
                nama_pelanggan=nama_pelanggan,
                jenis_layanan="TAKE_AWAY",
                sumber_pesanan="PELANGGAN",
                meja=None,
                shift_kasir=None,
                jadwal_shift=jadwal_aktif,
                status_pesanan="MENUNGGU_KONFIRMASI",
            )

            simpan_detail_pesanan_pelanggan(
                pesanan,
                item_terpilih,
            )

        return JsonResponse(
            {
                "success": True,
                "message": "Pesanan Take Away berhasil dibuat.",
                "kode_pesanan": pesanan.kode_pesanan,
                "total_harga": float(pesanan.total_harga),
                "status_url": reverse(
                    "status_pesanan_pelanggan",
                    kwargs={
                        "token": pesanan.token_pelanggan,
                    },
                ),
            }
        )

    except json.JSONDecodeError:

        return JsonResponse(
            {
                "success": False,
                "message": "Format data pesanan tidak valid.",
            },
            status=400,
        )

    except ValueError as error:

        return JsonResponse(
            {
                "success": False,
                "message": str(error),
            },
            status=400,
        )

    except Exception:

        return JsonResponse(
            {
                "success": False,
                "message": "Terjadi kesalahan saat menyimpan pesanan Take Away.",
            },
            status=500,
        )


# =========================================================
# STATUS PESANAN PELANGGAN
# =========================================================


def status_pesanan_pelanggan(request, token):

    pesanan = get_object_or_404(
        Pesanan.objects.prefetch_related("detail_pesanan__menu"),
        token_pelanggan=token,
        sumber_pesanan="PELANGGAN",
    )

    # Verifikasi status Midtrans untuk pembayaran SNAP pelanggan
    # Jika belum BERHASIL, cek langsung ke Midtrans agar tidak menunggu webhook.
    pembayaran = Pembayaran.objects.filter(pesanan=pesanan).first()
    if (
        pembayaran
        and pembayaran.metode_pembayaran == "SNAP"
        and pembayaran.status_pembayaran != "BERHASIL"
    ):
        try:
            from apps.payments.views import _status_midtrans_terverifikasi

            status_midtrans = _status_midtrans_terverifikasi(pembayaran, pesanan)
            if status_midtrans and status_midtrans.lower() in {"settlement", "capture"}:
                Pembayaran.objects.filter(id=pembayaran.id).update(
                    status_pembayaran="BERHASIL",
                    waktu_pembayaran=timezone.now(),
                    catatan="Pembayaran Midtrans berhasil diverifikasi (status pelanggan).",
                )
                pembayaran.refresh_from_db(fields=["status_pembayaran"])
        except Exception as error:
            # Jika Midtrans tidak dapat dihubungi, tetap kembalikan status dari DB
            # Log error untuk debugging (tidak menghentikan alur pengguna)
            import logging
            logger = logging.getLogger(__name__)
            logger.error(
                "Gagal verifikasi Midtrans status pelanggan %s: %s",
                pesanan.kode_pesanan,
                str(error),
            )

    # Pastikan relasi pembayaran terbaru tersedia untuk template
    pesanan = Pesanan.objects.prefetch_related("detail_pesanan__menu").select_related("meja", "pembayaran").get(id=pesanan.id)

    context = {
        "pesanan": pesanan,
    }

    return render(
        request,
        "pelanggan/status_pesanan.html",
        context,
    )
