from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.decorators import role_required

from .models import ProsesDapur

# =========================================================
# DASHBOARD KEPALA DAPUR
# =========================================================


@role_required("DAPUR")
def dashboard_dapur(request):

    tanggal_hari_ini = timezone.localdate()

    # Semua proses dapur berdasarkan tanggal pesanan dibuat
    proses_hari_ini = (
        ProsesDapur.objects.filter(
            pesanan__waktu_pesanan__date=tanggal_hari_ini,
        )
        .select_related(
            "pesanan",
            "pesanan__meja",
        )
        .prefetch_related(
            "pesanan__detail_pesanan__menu",
        )
    )

    # Statistik pesanan
    total_pesanan = proses_hari_ini.count()

    pesanan_menunggu = proses_hari_ini.filter(status="MENUNGGU").count()

    pesanan_diproses = proses_hari_ini.filter(status="DIPROSES").count()

    pesanan_selesai = proses_hari_ini.filter(status="SELESAI").count()

    # Lima pesanan terbaru
    pesanan_terbaru = proses_hari_ini.order_by("-pesanan__waktu_pesanan")[:5]

    context = {
        "total_pesanan": total_pesanan,
        "pesanan_menunggu": pesanan_menunggu,
        "pesanan_diproses": pesanan_diproses,
        "pesanan_selesai": pesanan_selesai,
        "pesanan_terbaru": pesanan_terbaru,
    }

    return render(
        request,
        "kitchen/dashboard_dapur.html",
        context,
    )


# =========================================================
# DAFTAR PESANAN DAPUR
# =========================================================


@role_required("DAPUR")
def daftar_proses_dapur(request):

    proses_dapur = (
        ProsesDapur.objects.filter(status="MENUNGGU")
        .select_related(
            "pesanan",
            "pesanan__meja",
        )
        .prefetch_related(
            "pesanan__detail_pesanan__menu",
        )
        .order_by("pesanan__waktu_pesanan")
    )

    context = {
        "proses_dapur": proses_dapur,
    }

    return render(
        request,
        "kitchen/daftar_pesanan.html",
        context,
    )


# =========================================================
# UBAH STATUS PESANAN DAPUR
# =========================================================


@role_required("DAPUR")
@require_POST
def ubah_status_dapur(request, id):

    status_baru = request.POST.get("status", "").strip()

    try:

        with transaction.atomic():

            proses = get_object_or_404(
                ProsesDapur.objects.select_for_update(),
                id=id,
            )

            pesanan = proses.pesanan

            # =============================================
            # MULAI MEMPROSES PESANAN
            # =============================================

            if proses.status == "MENUNGGU" and status_baru == "DIPROSES":

                proses.status = "DIPROSES"
                proses.waktu_mulai = timezone.now()

                proses.save(
                    update_fields=[
                        "status",
                        "waktu_mulai",
                    ]
                )

                pesanan.status_pesanan = "DIPROSES"

                pesanan.save(update_fields=["status_pesanan"])

                messages.success(
                    request, f"Pesanan {pesanan.kode_pesanan} mulai diproses."
                )

            # =============================================
            # SELESAIKAN PESANAN
            # =============================================

            elif proses.status == "DIPROSES" and status_baru == "SELESAI":

                proses.status = "SELESAI"
                proses.waktu_selesai = timezone.now()

                proses.save(
                    update_fields=[
                        "status",
                        "waktu_selesai",
                    ]
                )

                pesanan.status_pesanan = "SELESAI"

                pesanan.save(update_fields=["status_pesanan"])

                messages.success(
                    request, f"Pesanan {pesanan.kode_pesanan} berhasil diselesaikan."
                )

            # =============================================
            # PESANAN SUDAH SELESAI
            # =============================================

            elif proses.status == "SELESAI":

                messages.info(request, "Pesanan ini sudah selesai diproses.")

            # =============================================
            # STATUS TIDAK VALID
            # =============================================

            else:

                messages.error(request, "Perubahan status pesanan tidak valid.")

    except Exception:

        messages.error(request, "Terjadi kesalahan saat memperbarui status pesanan.")

    return redirect("daftar_proses_dapur")


# =========================================================
# PESANAN YANG SEDANG DIPROSES
# =========================================================


@role_required("DAPUR")
def pesanan_diproses_dapur(request):

    # =========================================
    # AMBIL PESANAN YANG SEDANG DIPROSES
    # =========================================

    proses_dapur = (
        ProsesDapur.objects.filter(status="DIPROSES")
        .select_related(
            "pesanan",
            "pesanan__meja",
        )
        .prefetch_related(
            "pesanan__detail_pesanan__menu",
        )
        .order_by("waktu_mulai")
    )

    # =========================================
    # CONTEXT
    # =========================================

    context = {
        "proses_dapur": proses_dapur,
    }

    # =========================================
    # RENDER TEMPLATE
    # =========================================

    return render(request, "kitchen/pesanan_diproses_dapur.html", context)


# =========================================================
# RIWAYAT PESANAN DAPUR
# =========================================================


@role_required("DAPUR")
def riwayat_pesanan_dapur(request):

    proses_dapur = (
        ProsesDapur.objects.filter(
            status="SELESAI",
        )
        .select_related(
            "pesanan",
            "pesanan__meja",
        )
        .prefetch_related(
            "pesanan__detail_pesanan__menu",
        )
        .order_by("-waktu_selesai")
    )

    context = {
        "proses_dapur": proses_dapur,
    }

    return render(
        request,
        "kitchen/riwayat_pesanan_dapur.html",
        context,
    )
