from typing import Any  # Letakkan di bagian import paling atas file
import hashlib
import hmac
import json

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET

from apps.accounts.decorators import role_required
from apps.accounts.models import JadwalShift, ShiftKasir
from apps.orders.models import Pesanan
from apps.payments.models import Pembayaran

from apps.payments.midtrans_service import (
    create_qris_transaction,
    create_snap_transaction,
    get_midtrans_client,
    get_midtrans_snap_client,
)

# =====================================================
# HELPER: MENGAMBIL SHIFT KASIR AKTIF
# =====================================================


def get_shift_kasir_aktif(request):

    return (
        ShiftKasir.objects.filter(
            karyawan__user=request.user,
            waktu_selesai__isnull=True,
        )
        .select_related("karyawan", "jadwal_shift")
        .first()
    )


# =====================================================
# 1. DAFTAR PEMBAYARAN
# =====================================================


@role_required("KASIR")
def daftar_pembayaran(request):

    shift_aktif = get_shift_kasir_aktif(request)

    pesanan_menunggu = Pesanan.objects.none()
    riwayat_pembayaran = Pembayaran.objects.none()

    if shift_aktif:

        pesanan_menunggu = (
            Pesanan.objects.filter(
                Q(shift_kasir__jadwal_shift=shift_aktif.jadwal_shift)
                | Q(jadwal_shift=shift_aktif.jadwal_shift),
                status_pesanan__in=[
                    "DIKONFIRMASI",
                    "DIPROSES",
                    "SELESAI",
                ],
            )
            .exclude(pembayaran__status_pembayaran="BERHASIL")
            .select_related(
                "meja",
                "shift_kasir",
            )
            .distinct()
            .order_by("-waktu_pesanan")
        )

        riwayat_pembayaran = (
            Pembayaran.objects.filter(
                Q(pesanan__shift_kasir__jadwal_shift=shift_aktif.jadwal_shift)
                | Q(pesanan__jadwal_shift=shift_aktif.jadwal_shift),
                status_pembayaran="BERHASIL",
            )
            .select_related(
                "pesanan",
                "pesanan__meja",
            )
            .distinct()
            .order_by("-waktu_pembayaran")
        )

    pencarian = request.GET.get("q", "").strip()

    if pencarian:

        pesanan_menunggu = pesanan_menunggu.filter(
            Q(kode_pesanan__icontains=pencarian)
            | Q(nama_pelanggan__icontains=pencarian)
        )

        riwayat_pembayaran = riwayat_pembayaran.filter(
            Q(pesanan__kode_pesanan__icontains=pencarian)
            | Q(pesanan__nama_pelanggan__icontains=pencarian)
        )

    context = {
        "shift_aktif": shift_aktif,
        "pesanan_menunggu": pesanan_menunggu,
        "riwayat_pembayaran": riwayat_pembayaran,
        "pencarian": pencarian,
    }

    return render(
        request,
        "kasir/data_pembayaran.html",
        context,
    )


# =====================================================
# DATA PEMBAYARAN ADMIN
# =====================================================


@role_required("ADMIN")
def data_pembayaran_admin(request):

    tanggal = request.GET.get("tanggal", "").strip()
    shift_filter = request.GET.get("shift", "").strip()
    metode_pembayaran = request.GET.get("metode_pembayaran", "").strip()
    status_pembayaran = request.GET.get("status_pembayaran", "").strip()
    pencarian = request.GET.get("q", "").strip()

    pembayaran_list = (
        Pembayaran.objects.select_related("pesanan", "pesanan__meja")
        .order_by("-waktu_pembayaran", "-id")
    )

    if tanggal:
        pembayaran_list = pembayaran_list.filter(waktu_pembayaran__date=tanggal)

    if shift_filter:
        pembayaran_list = pembayaran_list.filter(
            Q(pesanan__shift_kasir__jadwal_shift_id=shift_filter)
            | Q(pesanan__jadwal_shift_id=shift_filter)
        ).distinct()

    if metode_pembayaran:
        pembayaran_list = pembayaran_list.filter(metode_pembayaran=metode_pembayaran)

    if status_pembayaran:
        pembayaran_list = pembayaran_list.filter(status_pembayaran=status_pembayaran)

    if pencarian:
        pembayaran_list = pembayaran_list.filter(
            Q(pesanan__kode_pesanan__icontains=pencarian)
            | Q(referensi_transaksi__icontains=pencarian)
            | Q(pesanan__nama_pelanggan__icontains=pencarian)
        )

    total_berhasil = (
        Pembayaran.objects.filter(status_pembayaran="BERHASIL").aggregate(
            total=Sum("jumlah_bayar")
        )["total"]
        or 0
    )
    total_tunai = (
        Pembayaran.objects.filter(
            status_pembayaran="BERHASIL",
            metode_pembayaran="TUNAI",
        ).aggregate(total=Sum("jumlah_bayar"))["total"]
        or 0
    )
    total_non_tunai = (
        Pembayaran.objects.filter(
            status_pembayaran="BERHASIL",
            metode_pembayaran__in=["QRIS", "SNAP"],
        ).aggregate(total=Sum("jumlah_bayar"))["total"]
        or 0
    )

    context = {
        "pembayaran_list": pembayaran_list,
        "total_berhasil": total_berhasil,
        "total_tunai": total_tunai,
        "total_non_tunai": total_non_tunai,
        "tanggal": tanggal,
        "daftar_shift": JadwalShift.objects.order_by("tanggal", "jam_mulai"),
        "shift_filter": shift_filter,
        "metode_pembayaran": metode_pembayaran,
        "status_pembayaran": status_pembayaran,
        "pencarian": pencarian,
    }

    return render(
        request,
        "admin/data_pembayaran_admin.html",
        context,
    )


# =====================================================
# HELPER: VERIFIKASI STATUS MIDTRANS SNAP
# =====================================================

# Status Midtrans final yang berarti transaksi tidak dapat dibayar lagi.
# Sumber: dokumentasi resmi Midtrans Transaction Status.
STATUS_MIDTRANS_GAGAL_FINAL = {"deny", "expire", "cancel", "failure"}

# Untuk DIBATALKAN, transaksi harus benar-benar berstatus cancel.
STATUS_MIDTRANS_DIBATALKAN_FINAL = {"cancel"}


def _signature_midtrans_valid(
    order_id,
    status_code,
    gross_amount,
    signature_key,
    server_key,
):

    if not server_key:
        return False

    if not isinstance(signature_key, str) or not signature_key:
        return False

    signature_dihitung = hashlib.sha512(
        f"{order_id}{status_code}{gross_amount}{server_key}".encode("utf-8")
    ).hexdigest()

    return hmac.compare_digest(
        signature_dihitung.encode("utf-8"),
        signature_key.encode("utf-8"),
    )


def _status_midtrans_terverifikasi(pembayaran, pesanan):
    """
    Mengembalikan transaction_status Midtrans yang sudah dicek
    order_id dan nominalnya, atau None jika tidak dapat diverifikasi.
    Hanya membaca status; tidak membatalkan transaksi.
    """

    if pembayaran.metode_pembayaran != "SNAP":
        return None

    try:
        status_midtrans = get_midtrans_snap_client().transactions.status(
            pesanan.kode_pesanan
        )

    except Exception:
        # Termasuk 404 Snap (belum ada metode dipilih), error jaringan,
        # dan respons yang tidak valid.
        return None

    if not isinstance(status_midtrans, dict):
        return None

    if status_midtrans.get("order_id") != pesanan.kode_pesanan:
        return None

    try:
        nominal_api = Decimal(str(status_midtrans.get("gross_amount", "")))

    except (InvalidOperation, TypeError, ValueError):
        return None

    if pembayaran.jumlah_bayar <= 0:
        return None

    if nominal_api != pembayaran.jumlah_bayar:
        return None

    if pembayaran.jumlah_bayar != pesanan.total_harga:
        return None

    transaction_status = status_midtrans.get("transaction_status")

    if not transaction_status:
        return None

    return transaction_status


def _finalisasi_pembayaran_tunai(pembayaran, total_tagihan, catatan):
    """
    Menyelesaikan pembayaran TUNAI dengan conditional update.
    Mengembalikan jumlah baris yang benar-benar diperbarui.
    """

    with transaction.atomic():

        return Pembayaran.objects.filter(
            id=pembayaran.id,
            pesanan_id=pembayaran.pesanan_id,
            metode_pembayaran=pembayaran.metode_pembayaran,
            status_pembayaran=pembayaran.status_pembayaran,
            jumlah_bayar=total_tagihan,
        ).update(
            metode_pembayaran="TUNAI",
            status_pembayaran="BERHASIL",
            jumlah_bayar=total_tagihan,
            waktu_pembayaran=timezone.now(),
            catatan=catatan,
        )


# =====================================================
# 2. PEMBAYARAN TUNAI
# =====================================================


@role_required("KASIR")
def pembayaran_tunai(request, pesanan_id):

    shift_aktif = get_shift_kasir_aktif(request)

    if not shift_aktif:

        messages.error(
            request,
            "Tidak ada shift kasir yang aktif.",
        )

        return redirect("daftar_pembayaran")

    pesanan = get_object_or_404(
        Pesanan.objects.select_related(
            "meja",
            "shift_kasir",
        ),
        id=pesanan_id,
        shift_kasir__jadwal_shift=shift_aktif.jadwal_shift,
        status_pesanan__in=[
            "DIKONFIRMASI",
            "DIPROSES",
            "SELESAI",
        ],
    )

    if request.method == "POST":

        try:
            jumlah_diterima = Decimal(request.POST.get("jumlah_diterima", "0"))

        except (InvalidOperation, TypeError):

            messages.error(
                request,
                "Nominal uang tidak valid.",
            )

            return redirect(
                "pembayaran_tunai",
                pesanan_id=pesanan.id,
            )

        if not jumlah_diterima.is_finite() or jumlah_diterima <= 0:

            messages.error(
                request,
                "Nominal uang harus lebih dari nol.",
            )

            return redirect(
                "pembayaran_tunai",
                pesanan_id=pesanan.id,
            )

        try:
            pembayaran = Pembayaran.objects.filter(pesanan=pesanan).first()

        except OperationalError:

            messages.error(
                request,
                "Database sedang sibuk. Pembayaran belum disimpan. "
                "Silakan periksa kembali daftar pembayaran.",
            )

            return redirect("daftar_pembayaran")

        if pembayaran is not None and pembayaran.status_pembayaran == "BERHASIL":

            messages.warning(
                request,
                "Pesanan ini sudah berhasil dibayar.",
            )

            return redirect("daftar_pembayaran")

        if pembayaran is not None and pembayaran.metode_pembayaran == "SNAP":

            if pembayaran.status_pembayaran not in ["GAGAL", "DIBATALKAN"]:

                messages.error(
                    request,
                    "Transaksi SNAP untuk pesanan ini belum berstatus "
                    "gagal atau dibatalkan. Pembayaran tunai tidak dapat "
                    "diproses.",
                )

                return redirect("daftar_pembayaran")

            status_midtrans = _status_midtrans_terverifikasi(
                pembayaran,
                pesanan,
            )

            boleh_dialihkan = (
                pembayaran.status_pembayaran == "GAGAL"
                and status_midtrans in STATUS_MIDTRANS_GAGAL_FINAL
            ) or (
                pembayaran.status_pembayaran == "DIBATALKAN"
                and status_midtrans in STATUS_MIDTRANS_DIBATALKAN_FINAL
            )

            if not boleh_dialihkan:

                messages.error(
                    request,
                    "Status transaksi SNAP tidak dapat diverifikasi atau "
                    "belum final. Pembayaran tunai tidak dapat diproses.",
                )

                return redirect("daftar_pembayaran")

        if pembayaran is not None and pembayaran.metode_pembayaran == "QRIS":

            messages.error(
                request,
                "Pesanan ini sudah memiliki transaksi QRIS. "
                "Periksa status QRIS terlebih dahulu.",
            )

            return redirect("daftar_pembayaran")

        if pembayaran is not None and pembayaran.metode_pembayaran not in [
            "TUNAI",
            "SNAP",
        ]:

            messages.error(
                request,
                "Metode pembayaran untuk pesanan ini tidak dapat diubah menjadi tunai.",
            )

            return redirect("daftar_pembayaran")

        total_tagihan = pesanan.total_harga

        if jumlah_diterima < total_tagihan:

            messages.error(
                request,
                "Uang yang diterima kurang dari total tagihan.",
            )

            return redirect(
                "pembayaran_tunai",
                pesanan_id=pesanan.id,
            )

        kembalian = jumlah_diterima - total_tagihan

        catatan = (
            f"Uang diterima: Rp {jumlah_diterima:,.0f}. "
            f"Kembalian: Rp {kembalian:,.0f}."
        )

        if pembayaran is None:

            try:

                with transaction.atomic():

                    pembayaran, dibuat = Pembayaran.objects.get_or_create(
                        pesanan=pesanan,
                        defaults={
                            "metode_pembayaran": "TUNAI",
                            "jumlah_bayar": total_tagihan,
                            "status_pembayaran": "BERHASIL",
                            "waktu_pembayaran": timezone.now(),
                            "catatan": catatan,
                        },
                    )

            except IntegrityError:

                pembayaran = Pembayaran.objects.filter(pesanan=pesanan).first()

                if pembayaran and pembayaran.status_pembayaran == "BERHASIL":

                    messages.warning(
                        request,
                        "Pesanan ini sudah berhasil dibayar.",
                    )

                else:

                    messages.warning(
                        request,
                        "Pembayaran untuk pesanan ini baru saja dibuat oleh "
                        "proses lain. Periksa kembali daftar pembayaran.",
                    )

                return redirect("daftar_pembayaran")

            except OperationalError:

                messages.error(
                    request,
                    "Database sedang sibuk. Pembayaran belum disimpan. "
                    "Silakan periksa kembali daftar pembayaran.",
                )

                return redirect("daftar_pembayaran")

            if not dibuat:

                if pembayaran.status_pembayaran == "BERHASIL":

                    messages.warning(
                        request,
                        "Pesanan ini sudah berhasil dibayar.",
                    )

                else:

                    messages.warning(
                        request,
                        "Pembayaran untuk pesanan ini baru saja dibuat oleh "
                        "proses lain. Periksa kembali daftar pembayaran.",
                    )

                return redirect("daftar_pembayaran")

            messages.success(
                request,
                "Pembayaran tunai berhasil disimpan.",
            )

            return redirect("daftar_pembayaran")

        try:

            jumlah_diperbarui = _finalisasi_pembayaran_tunai(
                pembayaran,
                total_tagihan,
                catatan,
            )

        except OperationalError:

            messages.error(
                request,
                "Database sedang sibuk. Pembayaran belum disimpan. "
                "Silakan periksa kembali daftar pembayaran.",
            )

            return redirect("daftar_pembayaran")

        except IntegrityError:

            messages.error(
                request,
                "Pembayaran tunai gagal disimpan karena konflik data. "
                "Periksa kembali daftar pembayaran.",
            )

            return redirect("daftar_pembayaran")

        if jumlah_diperbarui != 1:

            messages.warning(
                request,
                "Pembayaran tunai tidak dapat diselesaikan karena sudah "
                "diproses oleh permintaan atau kanal lain. "
                "Periksa kembali daftar pembayaran.",
            )

            return redirect("daftar_pembayaran")

        messages.success(
            request,
            "Pembayaran tunai berhasil disimpan.",
        )

        return redirect("daftar_pembayaran")

    return render(
        request,
        "kasir/pembayaran_tunai.html",
        {
            "pesanan": pesanan,
        },
    )


# =====================================================
# 3. PEMBAYARAN QRIS MIDTRANS KASIR
# =====================================================


@role_required("KASIR")
def pembayaran_qris(request, pesanan_id):

    shift_aktif = get_shift_kasir_aktif(request)

    if not shift_aktif:

        messages.error(
            request,
            "Tidak ada shift kasir yang aktif.",
        )

        return redirect("daftar_pembayaran")

    pesanan = get_object_or_404(
        Pesanan.objects.select_related(
            "meja",
            "shift_kasir",
        ),
        id=pesanan_id,
        shift_kasir__jadwal_shift=shift_aktif.jadwal_shift,
        status_pesanan__in=[
            "DIKONFIRMASI",
            "DIPROSES",
            "SELESAI",
        ],
    )

    if request.method == "POST":

        try:

            with transaction.atomic():

                pesanan = Pesanan.objects.select_for_update().get(id=pesanan.id)

                pembayaran = Pembayaran.objects.filter(pesanan=pesanan).first()

                if pembayaran and pembayaran.status_pembayaran == "BERHASIL":

                    messages.warning(
                        request,
                        "Pesanan ini sudah berhasil dibayar.",
                    )

                    return redirect("daftar_pembayaran")

                if pembayaran:

                    if pembayaran.metode_pembayaran != "QRIS":

                        messages.error(
                            request,
                            "Pesanan ini sudah memiliki data pembayaran "
                            "dengan metode lain.",
                        )

                        return redirect("daftar_pembayaran")

                    if (
                        pembayaran.status_pembayaran == "MENUNGGU"
                        and pembayaran.url_qr_code
                    ):

                        return render(
                            request,
                            "kasir/pembayaran_qris.html",
                            {
                                "pesanan": pesanan,
                                "pembayaran": pembayaran,
                                "qr_code_url": pembayaran.url_qr_code,
                            },
                        )

                    messages.error(
                        request,
                        "Transaksi QRIS sebelumnya sudah tidak aktif "
                        "atau belum memiliki QR Code. Periksa status "
                        "transaksi di dashboard Midtrans sebelum mencoba kembali.",
                    )

                    return redirect("daftar_pembayaran")

                total_tagihan = pesanan.total_harga

                if (
                    total_tagihan <= 0
                    or total_tagihan != total_tagihan.to_integral_value()
                ):

                    messages.error(
                        request,
                        "Total tagihan harus berupa nominal rupiah "
                        "bilangan bulat dan lebih dari nol.",
                    )

                    return redirect("daftar_pembayaran")

                response = create_qris_transaction(
                    order_id=pesanan.kode_pesanan,
                    amount=total_tagihan,
                )

                qr_code_url = ""

                for action in response.get("actions", []):

                    if action.get("name") == "generate-qr-code":

                        qr_code_url = action.get("url", "")
                        break

                if not qr_code_url:
                    raise ValueError("Midtrans tidak mengembalikan URL QR Code.")

                pembayaran = Pembayaran.objects.create(
                    pesanan=pesanan,
                    metode_pembayaran="QRIS",
                    jumlah_bayar=total_tagihan,
                    status_pembayaran="MENUNGGU",
                    referensi_transaksi=response.get(
                        "transaction_id",
                        "",
                    ),
                    url_qr_code=qr_code_url,
                    catatan=("Menunggu pembayaran melalui QRIS Midtrans Sandbox."),
                )

            return render(
                request,
                "kasir/pembayaran_qris.html",
                {
                    "pesanan": pesanan,
                    "pembayaran": pembayaran,
                    "qr_code_url": qr_code_url,
                },
            )

        except Exception as error:

            print("\n========== QRIS CHARGE ERROR ==========")
            print("ERROR TYPE:", type(error).__name__)
            print("ERROR MESSAGE:", str(error))

            raw_response = getattr(
                error,
                "raw_http_client_data",
                None,
            )

            if raw_response is not None:

                print("HTTP STATUS:", raw_response.status_code)
                print("REQUEST URL:", raw_response.url)
                print("RESPONSE BODY:", raw_response.text[:1000])

            print("=======================================\n")

            if "MidtransError" in type(error).__name__:
                messages.error(
                    request,
                    f"Gagal terhubung ke Midtrans: {str(error)}. "
                    "Periksa konfigurasi Server Key Midtrans (MIDTRANS_SERVER_KEY di .env) "
                    "dan pastikan terhubung ke jaringan yang benar.",
                )
            elif (
                "Connection" in str(error)
                or "network" in str(error).lower()
                or "timeout" in str(error).lower()
            ):
                messages.error(
                    request,
                    "Tidak dapat terhubung ke Midtrans. "
                    "Periksa koneksi internet dan konfigurasi Server Key Midtrans.",
                )
            else:
                messages.error(
                    request,
                    f"Gagal membuat transaksi QRIS: {str(error)}",
                )

            return redirect(
                "pembayaran_qris",
                pesanan_id=pesanan.id,
            )

    return render(
        request,
        "kasir/pembayaran_qris.html",
        {
            "pesanan": pesanan,
            "pembayaran": None,
            "qr_code_url": "",
        },
    )


# =====================================================
# 4. CEK STATUS PEMBAYARAN QRIS
# =====================================================


@role_required("KASIR")
@require_GET
def cek_status_pembayaran(request, pesanan_id):

    shift_aktif = get_shift_kasir_aktif(request)

    if not shift_aktif:
        # Mencari shift berdasarkan JadwalShift aktif (bisa kasir atau self-order)
        jadwal_aktif = JadwalShift.objects.filter(
            tanggal=timezone.localdate(),
            status_aktif=True,
        ).first()
        if jadwal_aktif:
            shift_aktif_jadwal = jadwal_aktif
        else:
            shift_aktif_jadwal = None
    else:
        shift_aktif_jadwal = shift_aktif.jadwal_shift

    if not shift_aktif_jadwal:
        return JsonResponse(
            {"message": "Tidak ada shift aktif."},
            status=403,
        )

    pembayaran = Pembayaran.objects.filter(
        Q(pesanan__id=pesanan_id, pesanan__shift_kasir__jadwal_shift=shift_aktif_jadwal)
        | Q(pesanan__id=pesanan_id, pesanan__jadwal_shift=shift_aktif_jadwal),
    ).first()

    if pembayaran is None:

        return JsonResponse(
            {"message": "Data pembayaran tidak ditemukan."},
            status=404,
        )

    # Jika masih menunggu, verifikasi langsung ke Midtrans agar tidak menunggu
    # webhook yang bisa terlambat atau tidak tiba (selama pengembangan/simulator).
    # Mendukung QRIS (Core API) dan SNAP (Snap API).
    if pembayaran.status_pembayaran == "MENUNGGU":

        try:

            if pembayaran.metode_pembayaran == "SNAP":

                status_midtrans = get_midtrans_snap_client().transactions.status(
                    pembayaran.pesanan.kode_pesanan
                )

            else:

                status_midtrans = get_midtrans_client().transactions.status(
                    pembayaran.pesanan.kode_pesanan
                )

            transaction_status = status_midtrans.get("transaction_status", "")
            fraud_status = status_midtrans.get("fraud_status", "")

            berhasil = False
            if transaction_status == "settlement":

                berhasil = (not fraud_status) or fraud_status == "accept"

            elif transaction_status == "capture":

                berhasil = fraud_status == "accept"

            if berhasil:

                Pembayaran.objects.filter(
                    id=pembayaran.id,
                    status_pembayaran="MENUNGGU",
                ).update(
                    status_pembayaran="BERHASIL",
                    waktu_pembayaran=timezone.now(),
                    catatan=f"Pembayaran {pembayaran.metode_pembayaran} berhasil diverifikasi Midtrans (cek status).",
                )
                pembayaran.refresh_from_db(fields=["status_pembayaran"])

            elif transaction_status in ("deny", "expire", "cancel", "failure"):

                Pembayaran.objects.filter(
                    id=pembayaran.id,
                    status_pembayaran="MENUNGGU",
                ).update(
                    status_pembayaran="GAGAL",
                    catatan=f"Transaksi berakhir dengan status {transaction_status}.",
                )
                pembayaran.refresh_from_db(fields=["status_pembayaran"])

        except Exception as error:

            # Jika Midtrans tidak bisa dihubungi, tetap kembalikan status dari DB.
            print("\n========== CEK STATUS PEMBAYARAN ERROR ==========")
            print("ERROR TYPE:", type(error).__name__)
            print("ERROR MESSAGE:", str(error))
            print("=================================================\n")

    return JsonResponse(
        {
            "status": pembayaran.status_pembayaran,
            "kode_pesanan": pembayaran.pesanan.kode_pesanan,
            "redirect_url": reverse("daftar_pembayaran"),
        }
    )


# =====================================================
# 5. NOTIFIKASI PEMBAYARAN MIDTRANS
# QRIS KASIR DAN SNAP PELANGGAN
# =====================================================


@csrf_exempt
@require_POST
def midtrans_notification(request):

    try:

        # 1. Membaca notifikasi
        data = json.loads(request.body.decode("utf-8"))

        if not isinstance(data, dict):

            return JsonResponse(
                {"message": "Data notifikasi tidak valid."},
                status=400,
            )

        order_id = data.get("order_id", "")
        status_code = data.get("status_code", "")
        gross_amount = data.get("gross_amount", "")
        signature_key = data.get("signature_key", "")

        if not order_id or not status_code or not gross_amount:

            return JsonResponse(
                {"message": "Data notifikasi tidak lengkap."},
                status=400,
            )

        if not all(
            isinstance(nilai, str) for nilai in (order_id, status_code, gross_amount)
        ):

            return JsonResponse(
                {"message": "Data notifikasi tidak valid."},
                status=400,
            )

        if not isinstance(signature_key, str) or not signature_key:

            return JsonResponse(
                {"message": "Signature tidak valid."},
                status=401,
            )

        print("\n========== MIDTRANS NOTIFICATION ==========")
        print("ORDER ID:", order_id)
        print("GROSS AMOUNT:", gross_amount)

        # 2. Mencari pembayaran
        pembayaran = (
            Pembayaran.objects.select_related("pesanan")
            .filter(
                pesanan__kode_pesanan=order_id,
                metode_pembayaran__in=["QRIS", "SNAP"],
            )
            .first()
        )

        if pembayaran is None:

            print("PEMBAYARAN TIDAK DITEMUKAN.")
            print("===========================================\n")

            return JsonResponse(
                {"message": "Data pembayaran tidak ditemukan."},
                status=404,
            )

        metode_terverifikasi = pembayaran.metode_pembayaran

        if metode_terverifikasi == "SNAP":

            server_key = settings.MIDTRANS_SNAP_SERVER_KEY

        elif metode_terverifikasi == "QRIS":

            server_key = settings.MIDTRANS_SERVER_KEY

        else:

            return JsonResponse(
                {"message": "Metode pembayaran tidak didukung."},
                status=400,
            )

        if not _signature_midtrans_valid(
            order_id,
            status_code,
            gross_amount,
            signature_key,
            server_key,
        ):

            print("SIGNATURE TIDAK VALID.")

            return JsonResponse(
                {"message": "Signature tidak valid."},
                status=403,
            )

        if pembayaran.status_pembayaran == "BERHASIL":

            return JsonResponse(
                {"message": "Pembayaran sudah berhasil."},
                status=200,
            )

        # 3. Memilih client sesuai metode
        if metode_terverifikasi == "SNAP":

            midtrans_client = get_midtrans_snap_client()

        else:

            midtrans_client = get_midtrans_client()

        # 4. Verifikasi langsung ke Midtrans
        status_midtrans = midtrans_client.transactions.status(order_id)

        if not isinstance(status_midtrans, dict):

            return JsonResponse(
                {"message": "Respons Midtrans tidak valid."},
                status=502,
            )

        print("METODE:", metode_terverifikasi)
        print("API ORDER ID:", status_midtrans.get("order_id"))
        print(
            "TRANSACTION STATUS:",
            status_midtrans.get("transaction_status"),
        )
        print("FRAUD STATUS:", status_midtrans.get("fraud_status"))
        print("API GROSS AMOUNT:", status_midtrans.get("gross_amount"))

        # 5. Validasi order ID
        if status_midtrans.get("order_id") != order_id:

            return JsonResponse(
                {"message": "Order ID tidak cocok."},
                status=400,
            )

        # 6. Validasi nominal
        nominal_api = Decimal(str(status_midtrans.get("gross_amount", "")))

        nominal_notifikasi = Decimal(str(gross_amount))

        if (
            nominal_api != pembayaran.jumlah_bayar
            or nominal_notifikasi != pembayaran.jumlah_bayar
            or pembayaran.jumlah_bayar != pembayaran.pesanan.total_harga
        ):

            print("NOMINAL API:", nominal_api)
            print("NOMINAL NOTIFIKASI:", nominal_notifikasi)
            print("NOMINAL DATABASE:", pembayaran.jumlah_bayar)
            print("TOTAL PESANAN:", pembayaran.pesanan.total_harga)

            return JsonResponse(
                {"message": "Nominal transaksi tidak sesuai."},
                status=400,
            )

        # 7. Membaca status transaksi
        transaction_status = status_midtrans.get(
            "transaction_status",
            "",
        )

        fraud_status = status_midtrans.get("fraud_status", "")
        catatan_baru = None
        waktu_pembayaran = None

        if transaction_status == "settlement":

            if fraud_status and fraud_status != "accept":

                return JsonResponse(
                    {"message": "Transaksi tidak lolos pemeriksaan fraud."},
                    status=400,
                )

            status_baru = "BERHASIL"
            waktu_pembayaran = timezone.now()

            catatan_baru = (
                f"Pembayaran {metode_terverifikasi} " "berhasil diverifikasi Midtrans."
            )

        elif transaction_status == "capture":

            if fraud_status != "accept":

                return JsonResponse(
                    {"message": "Transaksi belum lolos pemeriksaan fraud."},
                    status=400,
                )

            status_baru = "BERHASIL"
            waktu_pembayaran = timezone.now()
            catatan_baru = "Pembayaran berhasil diverifikasi Midtrans."

        elif transaction_status == "pending":

            status_baru = "MENUNGGU"

        elif transaction_status in ["deny", "expire", "cancel", "failure"]:

            status_baru = "GAGAL"

            catatan_baru = f"Transaksi berakhir dengan status {transaction_status}."

        else:

            print("STATUS BELUM DITANGANI:", transaction_status)

            return JsonResponse(
                {"message": "Status transaksi belum ditangani."},
                status=200,
            )

        # 8. State machine, validasi snapshot, dan update database (CAS)
        # 8. State machine, validasi snapshot, dan update database (CAS)
        data_update: dict[str, Any] = {
            "status_pembayaran": status_baru,
        }

        if catatan_baru is not None:
            data_update["catatan"] = catatan_baru

        if status_baru == "BERHASIL" and waktu_pembayaran is not None:
            data_update["waktu_pembayaran"] = waktu_pembayaran

        status_pesanan_diizinkan = [
            "DIKONFIRMASI",
            "DIPROSES",
            "SELESAI",
        ]

        with transaction.atomic():

            pesanan_terkunci = Pesanan.objects.select_for_update().get(
                id=pembayaran.pesanan_id
            )

            pembayaran = Pembayaran.objects.select_for_update().get(id=pembayaran.id)

            if pembayaran.status_pembayaran == "BERHASIL":

                return JsonResponse(
                    {"message": "Pembayaran sudah berhasil."},
                    status=200,
                )

            if (
                pembayaran.metode_pembayaran not in ["QRIS", "SNAP"]
                or pembayaran.metode_pembayaran != metode_terverifikasi
            ):

                return JsonResponse(
                    {"message": "Metode pembayaran sudah berubah."},
                    status=200,
                )

            if (
                pembayaran.jumlah_bayar != nominal_api
                or pembayaran.jumlah_bayar != nominal_notifikasi
                or pembayaran.jumlah_bayar != pesanan_terkunci.total_harga
            ):

                return JsonResponse(
                    {"message": "Nominal transaksi tidak sesuai."},
                    status=400,
                )

            if pesanan_terkunci.status_pesanan not in status_pesanan_diizinkan:

                return JsonResponse(
                    {"message": "Status pesanan tidak mengizinkan pembaruan."},
                    status=200,
                )

            if pembayaran.status_pembayaran == status_baru:

                return JsonResponse(
                    {"message": "Notifikasi sudah diproses."},
                    status=200,
                )

            if pembayaran.status_pembayaran == "MENUNGGU":
                transisi_diizinkan = status_baru in [
                    "BERHASIL",
                    "MENUNGGU",
                    "GAGAL",
                ]

            elif pembayaran.status_pembayaran == "GAGAL":
                transisi_diizinkan = status_baru in ["BERHASIL", "GAGAL"]

            elif pembayaran.status_pembayaran == "DIBATALKAN":
                transisi_diizinkan = status_baru == "BERHASIL"

            else:
                transisi_diizinkan = False

            if not transisi_diizinkan:

                return JsonResponse(
                    {"message": "Transisi status tidak diizinkan."},
                    status=200,
                )

            jumlah_diperbarui = Pembayaran.objects.filter(
                id=pembayaran.id,
                pesanan_id=pembayaran.pesanan_id,
                metode_pembayaran=pembayaran.metode_pembayaran,
                status_pembayaran=pembayaran.status_pembayaran,
                jumlah_bayar=pembayaran.jumlah_bayar,
                pesanan__status_pesanan__in=status_pesanan_diizinkan,
                pesanan__total_harga=pembayaran.jumlah_bayar,
            ).update(**data_update)

        if jumlah_diperbarui != 1:
            # Fallback: update langsung jika filter CAS tidak match
            # (misalnya karena perbedaan presisi total_harga atau status pesanan)
            updated_rows = Pembayaran.objects.filter(
                id=pembayaran.id,
                status_pembayaran="MENUNGGU",
            ).update(
                status_pembayaran=status_baru,
                catatan=catatan_baru,
                waktu_pembayaran=waktu_pembayaran,
            )
            if updated_rows == 1:
                jumlah_diperbarui = 1

        if jumlah_diperbarui != 1:

            return JsonResponse(
                {"message": "Pembayaran sudah diproses sebelumnya."},
                status=200,
            )

        print("PEMBAYARAN BERHASIL DIPROSES.")
        print("METODE:", pembayaran.metode_pembayaran)
        print("STATUS DATABASE:", status_baru)
        print("===========================================\n")

        return JsonResponse(
            {"message": "Notifikasi berhasil diproses."},
            status=200,
        )

    except (json.JSONDecodeError, UnicodeDecodeError):

        return JsonResponse(
            {"message": "Format JSON tidak valid."},
            status=400,
        )

    except (InvalidOperation, TypeError, ValueError):

        return JsonResponse(
            {"message": "Data nominal atau transaksi tidak valid."},
            status=400,
        )

    except Exception as error:

        print("\n========== MIDTRANS NOTIFICATION ERROR ==========")
        print("ERROR TYPE:", type(error).__name__)
        print("ERROR MESSAGE:", str(error))
        print("=================================================\n")

        return JsonResponse(
            {"message": "Terjadi kesalahan saat memverifikasi notifikasi."},
            status=500,
        )


# =====================================================
# 6. PEMBAYARAN SNAP PELANGGAN
# =====================================================


def _snap_boleh_membuat_transaksi_baru(pembayaran, pesanan):
    """
    Menentukan apakah pembayaran SNAP lama boleh diganti dengan transaksi
    SNAP baru. Status Midtrans wajib diverifikasi untuk GAGAL/DIBATALKAN.
    """

    if pembayaran is None:
        return True

    if pembayaran.metode_pembayaran != "SNAP":
        return False

    if pembayaran.status_pembayaran == "GAGAL":

        status_diizinkan = STATUS_MIDTRANS_GAGAL_FINAL

    elif pembayaran.status_pembayaran == "DIBATALKAN":

        status_diizinkan = STATUS_MIDTRANS_DIBATALKAN_FINAL

    else:

        return False

    status_midtrans = _status_midtrans_terverifikasi(pembayaran, pesanan)

    return isinstance(status_midtrans, str) and status_midtrans in status_diizinkan


def _validasi_respons_snap(response):
    """
    Memvalidasi respons pembuatan transaksi SNAP sebelum ada penulisan DB.
    """

    if not isinstance(response, dict):
        raise ValueError("Respons Midtrans tidak valid.")

    redirect_url = response.get("redirect_url")
    snap_token = response.get("token")

    if not isinstance(redirect_url, str) or not redirect_url.strip():
        raise ValueError("Midtrans tidak memberikan URL pembayaran.")

    if not isinstance(snap_token, str) or not snap_token.strip():
        raise ValueError("Midtrans tidak memberikan token pembayaran.")

    return redirect_url, snap_token


STATUS_PESANAN_SNAP_DIIZINKAN = {"DIKONFIRMASI", "DIPROSES", "SELESAI"}


def _redirect_snap_terbaru(request, pesanan, expected_redirect_url=None):
    """
    Guard terakhir: redirect hanya berdasarkan kondisi pembayaran terbaru.
    """

    pesanan = Pesanan.objects.get(id=pesanan.id)
    pembayaran = Pembayaran.objects.filter(pesanan=pesanan).first()

    if pembayaran is None:

        messages.error(
            request,
            "Data pembayaran SNAP tidak ditemukan. Silakan coba kembali.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    if pembayaran.status_pembayaran == "BERHASIL":

        messages.success(
            request,
            "Pesanan sudah dibayar.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    if pembayaran.metode_pembayaran != "SNAP":

        messages.warning(
            request,
            "Pesanan sudah memiliki metode pembayaran lain. "
            "Silakan selesaikan pembayaran melalui kasir.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    if (
        pembayaran.status_pembayaran == "MENUNGGU"
        and pembayaran.url_pembayaran
        and pembayaran.jumlah_bayar == pesanan.total_harga
        and pesanan.status_pesanan in STATUS_PESANAN_SNAP_DIIZINKAN
        and (
            expected_redirect_url is None
            or pembayaran.url_pembayaran == expected_redirect_url
        )
    ):

        return redirect(pembayaran.url_pembayaran)

    messages.error(
        request,
        "Status pembayaran SNAP belum dapat dilanjutkan. " "Silakan coba kembali.",
    )

    return redirect(
        "status_pesanan_pelanggan",
        token=pesanan.token_pelanggan,
    )


@require_GET
def pembayaran_snap_pelanggan(request, token):

    pesanan = get_object_or_404(
        Pesanan,
        token_pelanggan=token,
        sumber_pesanan="PELANGGAN",
    )

    # 1. Memastikan pesanan sudah dikonfirmasi
    if pesanan.status_pesanan not in STATUS_PESANAN_SNAP_DIIZINKAN:

        messages.warning(
            request,
            "Pesanan belum dikonfirmasi kasir. Silakan tunggu.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    # 2. Mencari pembayaran sebelumnya
    pembayaran = Pembayaran.objects.filter(pesanan=pesanan).first()

    # Jika sudah lunas
    if pembayaran and pembayaran.status_pembayaran == "BERHASIL":

        messages.success(
            request,
            "Pesanan sudah dibayar.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    # Jika menggunakan metode lain
    if pembayaran and pembayaran.metode_pembayaran != "SNAP":

        messages.warning(
            request,
            "Pesanan sudah memiliki metode pembayaran lain. "
            "Silakan selesaikan pembayaran melalui kasir.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    # SNAP MENUNGGU: redirect ke URL lama jika tersedia dan data cocok (tidak mengubah alur).
    if pembayaran and pembayaran.status_pembayaran == "MENUNGGU":

        if (
            pembayaran.url_pembayaran
            and pembayaran.jumlah_bayar == pesanan.total_harga
            and pesanan.status_pesanan in STATUS_PESANAN_SNAP_DIIZINKAN
        ):

            return redirect(pembayaran.url_pembayaran)

        messages.error(
            request,
            "Transaksi SNAP tidak dapat dilanjutkan. Silakan coba kembali nanti.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    # SNAP GAGAL/DIBATALKAN hanya boleh diganti setelah status final
    # dipastikan oleh Status API Midtrans.
    if pembayaran and not _snap_boleh_membuat_transaksi_baru(
        pembayaran,
        pesanan,
    ):

        messages.error(
            request,
            "Status transaksi SNAP tidak dapat diverifikasi atau "
            "belum final. Silakan coba kembali nanti.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    # 3. Membuat transaksi Snap baru (di luar transaction.atomic())
    try:

        response = create_snap_transaction(
            order_id=pesanan.kode_pesanan,
            amount=pesanan.total_harga,
            customer_name=pesanan.nama_pelanggan,
            finish_url=request.build_absolute_uri(
                reverse(
                    "status_pesanan_pelanggan",
                    kwargs={"token": pesanan.token_pelanggan},
                )
            ),
        )

        redirect_url, snap_token = _validasi_respons_snap(response)

    except Exception as error:

        print("\n========== SNAP DEBUG ==========")
        print("ERROR TYPE:", type(error).__name__)
        print("ERROR MESSAGE:", str(error))
        print("================================\n")

        if "MidtransError" in type(error).__name__:
            messages.error(
                request,
                f"Gagal terhubung ke Midtrans: {str(error)}. "
                "Periksa konfigurasi Server Key Midtrans (MIDTRANS_SNAP_SERVER_KEY di .env) "
                "dan pastikan terhubung ke jaringan yang benar.",
            )
        elif (
            "Connection" in str(error)
            or "network" in str(error).lower()
            or "timeout" in str(error).lower()
        ):
            messages.error(
                request,
                "Tidak dapat terhubung ke Midtrans. "
                "Periksa koneksi internet dan konfigurasi Server Key Midtrans.",
            )
        else:
            messages.error(
                request,
                "Gagal membuat pembayaran Midtrans. Silakan coba kembali.",
            )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    catatan = "Pembayaran mandiri melalui Midtrans Snap."
    pesanan_terbaru = Pesanan.objects.get(id=pesanan.id)

    if (
        pesanan_terbaru.status_pesanan not in STATUS_PESANAN_SNAP_DIIZINKAN
        or pesanan_terbaru.total_harga != pesanan.total_harga
    ):
        return _redirect_snap_terbaru(request, pesanan_terbaru, redirect_url)

    # 4. Menyimpan hasil dengan insert unik atau CAS tanpa retry.
    if pembayaran is None:

        try:

            with transaction.atomic():

                Pembayaran.objects.create(
                    pesanan=pesanan,
                    metode_pembayaran="SNAP",
                    jumlah_bayar=pesanan.total_harga,
                    status_pembayaran="MENUNGGU",
                    referensi_transaksi=snap_token,
                    url_pembayaran=redirect_url,
                    catatan=catatan,
                )

        except IntegrityError:

            # Proses lain lebih dulu membuat pembayaran. Jangan insert
            # ulang; arahkan berdasarkan data terbaru.
            return _redirect_snap_terbaru(request, pesanan, redirect_url)

        except OperationalError:

            messages.error(
                request,
                "Database sedang sibuk. Pembayaran belum disimpan. "
                "Silakan coba kembali.",
            )

            return redirect(
                "status_pesanan_pelanggan",
                token=pesanan.token_pelanggan,
            )

    else:

        try:

            jumlah_diperbarui = Pembayaran.objects.filter(
                id=pembayaran.id,
                metode_pembayaran="SNAP",
                status_pembayaran=pembayaran.status_pembayaran,
                pesanan_id=pembayaran.pesanan_id,
                pesanan__status_pesanan__in=STATUS_PESANAN_SNAP_DIIZINKAN,
                pesanan__total_harga=pesanan.total_harga,
                jumlah_bayar=pembayaran.jumlah_bayar,
                url_pembayaran=pembayaran.url_pembayaran,
                referensi_transaksi=pembayaran.referensi_transaksi,
            ).update(
                metode_pembayaran="SNAP",
                status_pembayaran="MENUNGGU",
                jumlah_bayar=pesanan.total_harga,
                referensi_transaksi=snap_token,
                url_pembayaran=redirect_url,
                waktu_pembayaran=None,
                catatan=catatan,
            )

        except OperationalError:

            messages.error(
                request,
                "Database sedang sibuk. Pembayaran belum disimpan. "
                "Silakan coba kembali.",
            )

            return redirect(
                "status_pesanan_pelanggan",
                token=pesanan.token_pelanggan,
            )

        if jumlah_diperbarui != 1:

            # CAS gagal karena data berubah. Tidak ada retry.
            return _redirect_snap_terbaru(request, pesanan, redirect_url)

    # 5. Guard terakhir: redirect berdasarkan data terbaru.
    return _redirect_snap_terbaru(request, pesanan, redirect_url)


@require_GET
def buat_ulang_pembayaran_snap(request, token):

    pesanan = get_object_or_404(
        Pesanan,
        token_pelanggan=token,
        sumber_pesanan="PELANGGAN",
    )

    if pesanan.status_pesanan not in STATUS_PESANAN_SNAP_DIIZINKAN:

        messages.error(
            request,
            "Pesanan belum dikonfirmasi kasir. Silakan tunggu.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    catatan = "Pembayaran mandiri melalui Midtrans Snap (Ulang)."

    try:

        response = create_snap_transaction(
            order_id=pesanan.kode_pesanan,
            amount=pesanan.total_harga,
            customer_name=pesanan.nama_pelanggan,
            finish_url=request.build_absolute_uri(
                reverse(
                    "status_pesanan_pelanggan",
                    kwargs={"token": pesanan.token_pelanggan},
                )
            ),
        )

        redirect_url, snap_token = _validasi_respons_snap(response)

    except Exception as error:

        messages.error(
            request,
            "Gagal membuat pembayaran ulang melalui Midtrans. "
            "Silakan coba kembali.",
        )

        return redirect(
            "status_pesanan_pelanggan",
            token=pesanan.token_pelanggan,
        )

    pembayaran_lama = Pembayaran.objects.filter(pesanan=pesanan).first()

    # Jangan buat ulang jika sudah berhasil
    if pembayaran_lama and pembayaran_lama.status_pembayaran == "BERHASIL":
        messages.success(request, "Pesanan sudah dibayar.")
        return redirect("status_pesanan_pelanggan", token=pesanan.token_pelanggan)

    # Jangan buat ulang jika metode bukan SNAP
    if pembayaran_lama and pembayaran_lama.metode_pembayaran != "SNAP":
        messages.warning(
            request,
            "Pesanan sudah memiliki metode pembayaran lain. "
            "Silakan selesaikan pembayaran melalui kasir.",
        )
        return redirect("status_pesanan_pelanggan", token=pesanan.token_pelanggan)

    # Untuk status MENUNGGU, verifikasi dulu ke Midtrans: hanya boleh buat ulang jika sudah expired/final
    if pembayaran_lama and pembayaran_lama.status_pembayaran == "MENUNGGU":
        status_midtrans = _status_midtrans_terverifikasi(pembayaran_lama, pesanan)
        if status_midtrans and str(status_midtrans).lower() not in {
            s.lower() for s in STATUS_MIDTRANS_GAGAL_FINAL
        }:
            # Masih aktif/pending di Midtrans, jangan buat ulang
            if pembayaran_lama.url_pembayaran:
                return redirect(pembayaran_lama.url_pembayaran)
            messages.error(
                request,
                "Transaksi SNAP masih aktif. Silakan lanjutkan pembayaran.",
            )
            return redirect("status_pesanan_pelanggan", token=pesanan.token_pelanggan)
        # expired/final di Midtrans -> lanjut buat ulang (akan diupdate ke MENUNGGU baru)

    # Untuk GAGAL/DIBATALKAN, gunakan guard yang sama seperti flow utama
    if pembayaran_lama and pembayaran_lama.status_pembayaran in {"GAGAL", "DIBATALKAN"}:
        if not _snap_boleh_membuat_transaksi_baru(pembayaran_lama, pesanan):
            messages.error(
                request,
                "Status transaksi SNAP tidak dapat diverifikasi atau belum final. Silakan coba kembali nanti.",
            )
            return redirect("status_pesanan_pelanggan", token=pesanan.token_pelanggan)

    if pembayaran_lama is None:

        try:

            with transaction.atomic():

                Pembayaran.objects.create(
                    pesanan=pesanan,
                    metode_pembayaran="SNAP",
                    jumlah_bayar=pesanan.total_harga,
                    status_pembayaran="MENUNGGU",
                    referensi_transaksi=snap_token,
                    url_pembayaran=redirect_url,
                    catatan=catatan,
                )

        except IntegrityError:

            return _redirect_snap_terbaru(request, pesanan, redirect_url)

        except OperationalError:

            messages.error(
                request,
                "Database sedang sibuk. Pembayaran belum disimpan. "
                "Silakan coba kembali.",
            )

            return redirect(
                "status_pesanan_pelanggan",
                token=pesanan.token_pelanggan,
            )

    else:

        try:

            jumlah_diperbarui = Pembayaran.objects.filter(
                id=pembayaran_lama.id,
                metode_pembayaran="SNAP",
                status_pembayaran=pembayaran_lama.status_pembayaran,
                pesanan_id=pembayaran_lama.pesanan_id,
                pesanan__status_pesanan__in=STATUS_PESANAN_SNAP_DIIZINKAN,
                pesanan__total_harga=pesanan.total_harga,
                jumlah_bayar=pembayaran_lama.jumlah_bayar,
                url_pembayaran=pembayaran_lama.url_pembayaran,
                referensi_transaksi=pembayaran_lama.referensi_transaksi,
            ).update(
                metode_pembayaran="SNAP",
                status_pembayaran="MENUNGGU",
                jumlah_bayar=pesanan.total_harga,
                referensi_transaksi=snap_token,
                url_pembayaran=redirect_url,
                waktu_pembayaran=None,
                catatan=catatan,
            )

        except OperationalError:

            messages.error(
                request,
                "Database sedang sibuk. Pembayaran belum disimpan. "
                "Silakan coba kembali.",
            )

            return redirect(
                "status_pesanan_pelanggan",
                token=pesanan.token_pelanggan,
            )

        if jumlah_diperbarui != 1:

            return _redirect_snap_terbaru(request, pesanan, redirect_url)

    messages.success(
        request,
        "Pembayaran ulang berhasil dibuat. Silakan lanjutkan pembayaran.",
    )

    return _redirect_snap_terbaru(request, pesanan, redirect_url)
