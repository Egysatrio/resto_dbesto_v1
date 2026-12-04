from datetime import time

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from .decorators import role_required
from .forms import JadwalShiftForm, KaryawanForm, UserForm
from .models import User, Karyawan, ShiftKasir, JadwalShift

# =====================================================
# LOGIN
# =====================================================


def login_view(request):
    error = None

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user is not None:
            user = User.objects.get(pk=user.pk)
            login(request, user)

            if user.role == "ADMIN":
                return redirect("dashboard_admin")

            elif user.role == "GUDANG":
                return redirect("dashboard_inventory")

            elif user.role == "KASIR":
                karyawan = Karyawan.objects.filter(
                    user=user,
                ).first()

                if karyawan is None:
                    return redirect("login")

                shift_aktif = ShiftKasir.objects.filter(
                    karyawan=karyawan,
                    waktu_selesai__isnull=True,
                ).exists()

                if shift_aktif:
                    return redirect("dashboard_kasir")

                return redirect("mulai_shift")

            elif user.role == "DAPUR":
                return redirect("dashboard_dapur")

        error = "Username atau password salah."

    context = {
        "error": error,
    }

    return render(
        request,
        "accounts/login.html",
        context,
    )


# =====================================================
# LOGOUT
# =====================================================


def logout_view(request):
    logout(request)
    return redirect("login")


# =====================================================
# MANAJEMEN DATA KARYAWAN ADMIN
# =====================================================


@role_required("ADMIN")
def daftar_karyawan(request):
    semua_karyawan = Karyawan.objects.select_related("user").all()
    karyawan = semua_karyawan.order_by("nama")

    pencarian = request.GET.get("cari", "").strip()

    if pencarian:
        karyawan = karyawan.filter(
            nama__icontains=pencarian,
        )

    jabatan_filter = request.GET.get("jabatan", "").strip()

    if jabatan_filter:
        karyawan = karyawan.filter(
            jabatan__icontains=jabatan_filter,
        )

    status_filter = request.GET.get("status", "").strip()

    if status_filter == "aktif":
        karyawan = karyawan.filter(status_aktif=True)

    elif status_filter == "nonaktif":
        karyawan = karyawan.filter(status_aktif=False)

    context = {
        "karyawan": karyawan,
        "pencarian": pencarian,
        "jabatan_filter": jabatan_filter,
        "status_filter": status_filter,
        "jumlah_karyawan": semua_karyawan.count(),
        "jumlah_aktif": semua_karyawan.filter(status_aktif=True).count(),
        "jumlah_nonaktif": semua_karyawan.filter(status_aktif=False).count(),
    }

    return render(
        request,
        "karyawan/daftar_karyawan.html",
        context,
    )


@role_required("ADMIN")
def tambah_karyawan(request):
    if request.method == "POST":
        form = KaryawanForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Data karyawan berhasil ditambahkan.",
            )

            return redirect("daftar_karyawan")

    else:
        form = KaryawanForm()

    context = {
        "form": form,
        "judul": "Tambah Karyawan",
    }

    return render(
        request,
        "karyawan/form_karyawan.html",
        context,
    )


@role_required("ADMIN")
def detail_karyawan(request, id):
    karyawan = get_object_or_404(
        Karyawan.objects.select_related("user"),
        id=id,
    )

    context = {
        "karyawan": karyawan,
    }

    return render(
        request,
        "karyawan/detail_karyawan.html",
        context,
    )


@role_required("ADMIN")
def edit_karyawan(request, id):
    karyawan = get_object_or_404(
        Karyawan,
        id=id,
    )

    if request.method == "POST":
        form = KaryawanForm(
            request.POST,
            request.FILES,
            instance=karyawan,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Data karyawan berhasil diperbarui.",
            )

            return redirect("daftar_karyawan")

    else:
        form = KaryawanForm(
            instance=karyawan,
        )

    context = {
        "form": form,
        "judul": "Edit Karyawan",
        "karyawan": karyawan,
    }

    return render(
        request,
        "karyawan/form_karyawan.html",
        context,
    )


@role_required("ADMIN")
@require_POST
def ubah_status_karyawan(request, id):
    karyawan = get_object_or_404(
        Karyawan,
        id=id,
    )

    karyawan.status_aktif = not karyawan.status_aktif

    karyawan.save(
        update_fields=["status_aktif"],
    )

    if karyawan.status_aktif:
        messages.success(
            request,
            "Karyawan berhasil diaktifkan.",
        )
    else:
        messages.success(
            request,
            "Karyawan berhasil dinonaktifkan.",
        )

    return redirect("daftar_karyawan")


# =====================================================
# MANAJEMEN SHIFT ADMIN
# =====================================================


@role_required("ADMIN")
def daftar_shift(request):
    shift = JadwalShift.objects.all()

    tanggal_filter = request.GET.get("tanggal")

    if tanggal_filter:
        tanggal_valid = parse_date(tanggal_filter)

        if tanggal_valid:
            shift = shift.filter(
                tanggal=tanggal_valid,
            )

    shift = shift.order_by(
        "-tanggal",
        "jam_mulai",
    )

    jumlah_aktif = shift.filter(
        status_aktif=True,
    ).count()

    jumlah_nonaktif = shift.filter(
        status_aktif=False,
    ).count()

    context = {
        "shift": shift,
        "tanggal_filter": tanggal_filter,
        "jumlah_aktif": jumlah_aktif,
        "jumlah_nonaktif": jumlah_nonaktif,
    }

    return render(
        request,
        "shift/daftar_shift.html",
        context,
    )


@role_required("ADMIN")
def tambah_shift(request):
    if request.method == "POST":
        form = JadwalShiftForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Shift berhasil ditambahkan.",
            )

            return redirect("daftar_shift")

    else:
        form = JadwalShiftForm()

    context = {
        "form": form,
        "judul": "Tambah Shift",
    }

    return render(
        request,
        "shift/form_shift.html",
        context,
    )


@role_required("ADMIN")
def edit_shift(request, id):
    shift = get_object_or_404(
        JadwalShift,
        id=id,
    )

    if request.method == "POST":
        form = JadwalShiftForm(
            request.POST,
            instance=shift,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Data shift berhasil diperbarui.",
            )

            return redirect("daftar_shift")

    else:
        form = JadwalShiftForm(
            instance=shift,
        )

    context = {
        "form": form,
        "judul": "Edit Shift",
        "shift": shift,
    }

    return render(
        request,
        "shift/form_shift.html",
        context,
    )


@role_required("ADMIN")
@require_POST
def ubah_status_shift(request, id):
    shift = get_object_or_404(
        JadwalShift,
        id=id,
    )

    shift.status_aktif = not shift.status_aktif

    shift.save(
        update_fields=["status_aktif"],
    )

    if shift.status_aktif:
        messages.success(
            request,
            "Shift berhasil diaktifkan.",
        )
    else:
        messages.success(
            request,
            "Shift berhasil dinonaktifkan.",
        )

    return redirect("daftar_shift")


# =====================================================
# MULAI SHIFT KASIR
# =====================================================


def mulai_shift(request):
    if not request.user.is_authenticated:
        return redirect("login")

    if request.user.role != "KASIR":
        return redirect("login")

    karyawan = Karyawan.objects.filter(
        user=request.user,
    ).first()

    if karyawan is None:
        return redirect("login")

    # Periksa shift aktif milik kasir.
    shift_aktif = ShiftKasir.objects.filter(
        karyawan=karyawan,
        waktu_selesai__isnull=True,
    ).exists()

    if shift_aktif:
        return redirect("dashboard_kasir")

    # Ambil waktu lokal sekarang.
    waktu_sekarang = timezone.localtime().time()

    # Ambil jadwal aktif hari ini.
    semua_jadwal = JadwalShift.objects.filter(
        tanggal=timezone.localdate(),
        status_aktif=True,
    ).order_by("jam_mulai")

    # Filter berdasarkan waktu login.
    # 00.00 - 07.59: semua shift ditampilkan.
    # 08.00 - 14.59: Shift 2 dan Shift 3.
    # 15.00 - 23.59: Shift 3 saja.

    if waktu_sekarang >= time(15, 0):
        semua_jadwal = semua_jadwal.filter(
            shift="SHIFT_3",
        )

    elif waktu_sekarang >= time(8, 0):
        semua_jadwal = semua_jadwal.exclude(
            shift="SHIFT_1",
        )

    # Semua jadwal yang tersedia (multiple kasir diizinkan pada satu jadwal shift).
    jadwal_tersedia = list(semua_jadwal)

    if request.method == "POST":
        jadwal_id = request.POST.get("jadwal_shift")

        jadwal = JadwalShift.objects.filter(
            id=jadwal_id,
            tanggal=timezone.localdate(),
            status_aktif=True,
        ).first()

        # Pastikan jadwal sesuai batas waktu login.
        if jadwal is None:
            messages.error(
                request,
                "Jadwal shift tidak ditemukan atau tidak aktif.",
            )

        elif waktu_sekarang >= time(15, 0) and jadwal.shift != "SHIFT_3":
            messages.error(
                request,
                "Pada jam ini hanya Shift 3 yang dapat dipilih.",
            )

        elif (
            waktu_sekarang >= time(8, 0)
            and waktu_sekarang < time(15, 0)
            and jadwal.shift == "SHIFT_1"
        ):
            messages.error(
                request,
                "Shift 1 sudah tidak dapat dipilih.",
            )

        else:
            ShiftKasir.objects.create(
                karyawan=karyawan,
                shift=jadwal.shift,
                jadwal_shift=jadwal,
                waktu_mulai=timezone.now(),
                is_active=True,
            )

            messages.success(
                request,
                "Shift berhasil dimulai.",
            )

            return redirect("dashboard_kasir")

        # Perbarui waktu dan daftar jadwal jika form gagal.
        waktu_sekarang = timezone.localtime().time()

        semua_jadwal = JadwalShift.objects.filter(
            tanggal=timezone.localdate(),
            status_aktif=True,
        ).order_by("jam_mulai")

        if waktu_sekarang >= time(15, 0):
            semua_jadwal = semua_jadwal.filter(
                shift="SHIFT_3",
            )

        elif waktu_sekarang >= time(8, 0):
            semua_jadwal = semua_jadwal.exclude(
                shift="SHIFT_1",
            )

        jadwal_tersedia = list(semua_jadwal)

    context = {
        "karyawan": karyawan,
        "jadwal_tersedia": jadwal_tersedia,
    }

    return render(
        request,
        "kasir/mulai_shift.html",
        context,
    )


# =====================================================
# SELESAI SHIFT KASIR
# =====================================================


def selesai_shift(request):
    if not request.user.is_authenticated:
        return redirect("login")

    if request.user.role != "KASIR":
        return redirect("login")

    karyawan = Karyawan.objects.filter(
        user=request.user,
    ).first()

    if karyawan is None:
        return redirect("login")

    shift_aktif = ShiftKasir.objects.filter(
        karyawan=karyawan,
        waktu_selesai__isnull=True,
    ).first()

    if shift_aktif is None:
        return redirect("dashboard_kasir")

    if request.method == "POST":
        shift_aktif.waktu_selesai = timezone.now()
        shift_aktif.is_active = False

        shift_aktif.save(
            update_fields=[
                "waktu_selesai",
                "is_active",
            ],
        )

        messages.success(
            request,
            "Shift berhasil diselesaikan. Silakan pilih shift baru.",
        )

        return redirect("mulai_shift")

    context = {
        "shift": shift_aktif,
    }

    return render(
        request,
        "kasir/selesai_shift.html",
        context,
    )


# =====================================================
# MANAJEMEN DATA USER ADMIN
# =====================================================


@role_required("ADMIN")
def daftar_user(request):
    semua_user = User.objects.all().order_by("username")
    user = semua_user

    pencarian = request.GET.get("cari", "").strip()

    if pencarian:
        user = user.filter(
            Q(username__icontains=pencarian)
            | Q(first_name__icontains=pencarian)
            | Q(last_name__icontains=pencarian)
            | Q(email__icontains=pencarian)
        )

    role_filter = request.GET.get("role", "").strip()

    if role_filter:
        user = user.filter(
            role=role_filter,
        )

    status_filter = request.GET.get("status", "").strip()

    if status_filter == "aktif":
        user = user.filter(is_active=True)

    elif status_filter == "nonaktif":
        user = user.filter(is_active=False)

    context = {
        "user": user,
        "pencarian": pencarian,
        "role_filter": role_filter,
        "status_filter": status_filter,
        "role_choices": User.ROLE_CHOICES,
        "jumlah_user": semua_user.count(),
        "jumlah_aktif": semua_user.filter(is_active=True).count(),
        "jumlah_nonaktif": semua_user.filter(is_active=False).count(),
    }

    return render(
        request,
        "user/daftar_user.html",
        context,
    )


@role_required("ADMIN")
def tambah_user(request):
    if request.method == "POST":
        form = UserForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Akun pengguna berhasil ditambahkan.",
            )

            return redirect("daftar_user")

    else:
        form = UserForm()

    context = {
        "form": form,
        "judul": "Tambah User",
    }

    return render(
        request,
        "user/form_user.html",
        context,
    )


@role_required("ADMIN")
def detail_user(request, id):
    user = get_object_or_404(
        User,
        id=id,
    )

    context = {
        "user_detail": user,
    }

    return render(
        request,
        "user/detail_user.html",
        context,
    )


@role_required("ADMIN")
def edit_user(request, id):
    user = get_object_or_404(
        User,
        id=id,
    )

    if request.method == "POST":
        form = UserForm(
            request.POST,
            instance=user,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Data akun pengguna berhasil diperbarui.",
            )

            return redirect("daftar_user")

    else:
        form = UserForm(
            instance=user,
        )

    context = {
        "form": form,
        "judul": "Edit User",
        "user_data": user,
    }

    return render(
        request,
        "user/form_user.html",
        context,
    )


@role_required("ADMIN")
@require_POST
def ubah_status_user(request, id):
    user = get_object_or_404(
        User,
        id=id,
    )

    if user.pk == request.user.pk:
        messages.error(
            request,
            "Anda tidak dapat menonaktifkan akun sendiri.",
        )

        return redirect("daftar_user")

    if user.role == "ADMIN" and user.is_active:
        jumlah_admin_aktif = User.objects.filter(
            role="ADMIN",
            is_active=True,
        ).count()

        if jumlah_admin_aktif <= 1:
            messages.error(
                request,
                "Admin aktif terakhir tidak boleh dinonaktifkan.",
            )

            return redirect("daftar_user")

    user.is_active = not user.is_active

    user.save(
        update_fields=["is_active"],
    )

    if user.is_active:
        messages.success(
            request,
            "Akun pengguna berhasil diaktifkan.",
        )
    else:
        messages.success(
            request,
            "Akun pengguna berhasil dinonaktifkan.",
        )

    return redirect("daftar_user")


def ganti_shift(request):
    if not request.user.is_authenticated or request.user.role != "KASIR":
        return redirect("login")

    karyawan = Karyawan.objects.filter(user=request.user).first()
    if karyawan is None:
        return redirect("login")

    shift_aktif = ShiftKasir.objects.filter(
        karyawan=karyawan,
        waktu_selesai__isnull=True,
    ).first()

    if request.method == "POST":
        if shift_aktif is not None:
            shift_aktif.waktu_selesai = timezone.now()
            shift_aktif.is_active = False
            shift_aktif.save(update_fields=["waktu_selesai", "is_active"])

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            from django.http import JsonResponse
            from django.urls import reverse

            return JsonResponse(
                {
                    "status": "ok",
                    "redirect_url": reverse("mulai_shift"),
                }
            )

        messages.success(
            request,
            "Shift sebelumnya telah ditutup. Silakan pilih shift baru.",
        )
        return redirect("mulai_shift")

    return redirect("mulai_shift")
