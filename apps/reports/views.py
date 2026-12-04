from datetime import datetime
from decimal import Decimal
from html import escape
from io import BytesIO

from django.conf import settings
from django.db.models import (
    Case,
    Count,
    DecimalField,
    ExpressionWrapper,
    F,
    Q,
    Sum,
    Value,
    When,
)
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from apps.accounts.decorators import role_required
from apps.accounts.models import JadwalShift, ShiftKasir
from apps.inventory.models import Barang, BarangKeluar, BarangMasuk
from apps.menus.models import KategoriMenu
from apps.orders.models import DetailPesanan, Pesanan
from apps.payments.models import Pembayaran

# =====================================================
# HELPERS: FORMAT & EXPORT PDF / EXCEL
# =====================================================


def _format_rupiah(value):
    """Format a numeric value as Indonesian rupiah."""
    return f"Rp {value or 0:,.0f}".replace(",", ".")


def _build_styled_excel(rows, sheet_title, filename, left_align_cols=None):
    """Create a styled Excel download from a list of rows with a header."""
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet_title[:31]

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(
        start_color="D9232E", end_color="D9232E", fill_type="solid"
    )
    border = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )
    left_align_cols = set(left_align_cols or [])

    for row_number, row in enumerate(rows, start=1):
        for column_number, value in enumerate(row, start=1):
            cell = worksheet.cell(row=row_number, column=column_number, value=value)
            cell.border = border
            if row_number == 1:
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(
                    horizontal="left" if column_number in left_align_cols else "center",
                    vertical="center",
                )

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _build_styled_pdf(rows, col_widths, filename, left_align_cols=None):
    """Create a styled PDF download from a list of rows with a header."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    header_style = styles["BodyText"].clone("ExportHeader")
    header_style.fontName = "Helvetica-Bold"
    header_style.fontSize = 8
    header_style.leading = 10
    header_style.textColor = colors.whitesmoke

    body_style = styles["BodyText"].clone("ExportBody")
    body_style.fontSize = 8
    body_style.leading = 10
    left_align_cols = set(left_align_cols or [])

    table_rows = []
    for row_index, row in enumerate(rows):
        style = header_style if row_index == 0 else body_style
        table_rows.append([Paragraph(escape(str(value)), style) for value in row])

    table = Table(table_rows, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9232E")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 1), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F8F9FB")],
                ),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
            + [
                ("ALIGN", (column, 1), (column, -1), "LEFT")
                for column in left_align_cols
            ]
        )
    )
    doc.build([table])
    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _barang_masuk_biaya_expression():
    """Return a consistent DecimalField expression for BarangMasuk total cost."""
    decimal_output = DecimalField(max_digits=14, decimal_places=2)
    return ExpressionWrapper(
        Case(
            When(
                harga_beli__isnull=True,
                then=Value(Decimal("0.00"), output_field=decimal_output),
            ),
            default=ExpressionWrapper(
                F("jumlah") * F("harga_beli"),
                output_field=decimal_output,
            ),
        ),
        output_field=decimal_output,
    )


# =====================================================
# DASHBOARD ADMIN
# =====================================================


@role_required("ADMIN")
def dashboard_admin(request):
    hari_ini = timezone.localdate()

    pendapatan_hari_ini = (
        Pembayaran.objects.filter(
            status_pembayaran="BERHASIL",
            waktu_pembayaran__date=hari_ini,
        ).aggregate(total=Sum("jumlah_bayar"))["total"]
        or 0
    )

    jumlah_pesanan_hari_ini = Pesanan.objects.filter(
        waktu_pesanan__date=hari_ini
    ).count()

    jumlah_pembayaran_hari_ini = Pembayaran.objects.filter(
        status_pembayaran="BERHASIL",
        waktu_pembayaran__date=hari_ini,
    ).count()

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

    stok_menipis = Barang.objects.filter(stok__lte=F("stok_minimum")).count()
    pesanan_terbaru = Pesanan.objects.select_related("meja").order_by("-waktu_pesanan")[
        :5
    ]

    shift_aktif = (
        JadwalShift.objects.filter(status_aktif=True).first()
    )
    if shift_aktif is None:
        shift_aktif = (
            ShiftKasir.objects.filter(is_active=True)
            .select_related("jadwal_shift")
            .order_by("-waktu_mulai")
            .first()
        )
        if shift_aktif is not None and shift_aktif.jadwal_shift is not None:
            shift_aktif = shift_aktif.jadwal_shift

    context = {
        "pendapatan_hari_ini": pendapatan_hari_ini,
        "jumlah_pesanan_hari_ini": jumlah_pesanan_hari_ini,
        "jumlah_pembayaran_hari_ini": jumlah_pembayaran_hari_ini,
        "stok_menipis": stok_menipis,
        "pendapatan_7_hari": pendapatan_7_hari,
        "pesanan_terbaru": pesanan_terbaru,
        "shift_aktif": shift_aktif,
    }

    return render(
        request,
        "admin_dashboard/dashboard.html",
        context,
    )


# =====================================================
# LAPORAN PESANAN
# =====================================================


def _build_pesanan_data(pesanan_queryset):
    """Build table data (header + rows) from a Pesanan queryset."""
    header = [
        "Kode Pesanan",
        "Nama Pelanggan",
        "Layanan",
        "Meja",
        "Status",
        "Total",
        "Waktu Pesanan",
    ]
    rows = [header]
    for p in pesanan_queryset:
        rows.append(
            [
                p.kode_pesanan,
                p.nama_pelanggan,
                p.get_jenis_layanan_display(),
                f"{p.meja.nomor}" if p.meja else "-",
                p.get_status_pesanan_display(),
                _format_rupiah(p.total_harga),
                p.waktu_pesanan.strftime("%d-%m-%Y %H:%M"),
            ]
        )
    return rows


def export_pesanan_pdf(pesanan_queryset):
    """Generate PDF response for pesanan export."""
    rows = _build_pesanan_data(pesanan_queryset)
    return _build_styled_pdf(
        rows,
        [110, 120, 75, 45, 85, 85, 95],
        "laporan_pesanan.pdf",
        left_align_cols=[0, 1],
    )


def export_pesanan_excel(pesanan_queryset):
    """Generate Excel (.xlsx) response for pesanan export."""
    rows = _build_pesanan_data(pesanan_queryset)
    return _build_styled_excel(
        rows,
        "Laporan Pesanan",
        "laporan_pesanan.xlsx",
        left_align_cols=[1, 2],
    )


@role_required("ADMIN")
def laporan_pesanan(request):
    pesanan = Pesanan.objects.select_related(
        "meja", "shift_kasir", "jadwal_shift"
    ).order_by("-waktu_pesanan")

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        pesanan = pesanan.filter(
            Q(kode_pesanan__icontains=pencarian)
            | Q(nama_pelanggan__icontains=pencarian)
        )

    status_filter = request.GET.get("status", "").strip()
    if status_filter:
        pesanan = pesanan.filter(status_pesanan=status_filter)

    tanggal_filter = request.GET.get("tanggal", "").strip()
    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            pesanan = pesanan.filter(waktu_pesanan__date=filter_date)
        except ValueError:
            pass

    shift_filter = request.GET.get("shift", "").strip()
    if shift_filter:
        pesanan = pesanan.filter(
            Q(jadwal_shift_id=shift_filter)
            | Q(shift_kasir__jadwal_shift_id=shift_filter)
        )

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_pesanan_pdf(pesanan)
    elif export_format == "excel":
        return export_pesanan_excel(pesanan)

    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            daftar_shift = JadwalShift.objects.filter(tanggal=filter_date).order_by(
                "jam_mulai"
            )
        except ValueError:
            daftar_shift = JadwalShift.objects.order_by("-tanggal", "jam_mulai")[:30]
    else:
        daftar_shift = JadwalShift.objects.order_by("-tanggal", "jam_mulai")[:30]

    status_counts_map = {
        row["status_pesanan"]: row["total"]
        for row in pesanan.order_by()
        .values("status_pesanan")
        .annotate(total=Count("id"))
    }

    status_palette_map = {
        "MENUNGGU_KONFIRMASI": "#F5B700",
        "DIKONFIRMASI": "#2563EB",
        "DIPROSES": "#E86F1C",
        "SELESAI": "#16A34A",
        "DIBATALKAN": "#D9232E",
    }
    fallback_palette = [
        "#D9232E",
        "#F5B700",
        "#E86F1C",
        "#16A34A",
        "#C81E1E",
        "#4B5563",
    ]

    status_labels = []
    status_counts = []
    status_colors = []

    for idx, (kode, label) in enumerate(Pesanan.STATUS_PESANAN_CHOICES):
        status_labels.append(str(label))
        status_counts.append(int(status_counts_map.get(kode, 0)))
        status_colors.append(
            status_palette_map.get(
                kode.upper(), fallback_palette[idx % len(fallback_palette)]
            )
        )

    ringkasan_agregat = pesanan.aggregate(total_omzet=Sum("total_harga"))
    total_pesanan_filtered = sum(status_counts)
    total_omzet_filtered = ringkasan_agregat["total_omzet"] or 0

    context = {
        "pesanan": pesanan,
        "pencarian": pencarian,
        "status_filter": status_filter,
        "tanggal_filter": tanggal_filter,
        "shift_filter": shift_filter,
        "daftar_shift": daftar_shift,
        "status_choices": Pesanan.STATUS_PESANAN_CHOICES,
        "chart_labels": status_labels,
        "chart_data": status_counts,
        "chart_colors": status_colors,
        "total_pesanan_filtered": total_pesanan_filtered,
        "total_omzet_filtered": total_omzet_filtered,
    }

    return render(
        request,
        "reports/laporan_pesanan.html",
        context,
    )


# =====================================================
# LAPORAN PEMBAYARAN
# =====================================================


def _build_pembayaran_data(pembayaran_queryset):
    """Build table data (header + rows) from a Pembayaran queryset."""
    header = [
        "Kode Pesanan",
        "Pelanggan",
        "Metode",
        "Jumlah Bayar",
        "Status",
        "Referensi",
        "Waktu Bayar",
    ]
    rows = [header]
    for p in pembayaran_queryset:
        waktu_str = (
            p.waktu_pembayaran.strftime("%d-%m-%Y %H:%M") if p.waktu_pembayaran else "-"
        )
        rows.append(
            [
                p.pesanan.kode_pesanan if p.pesanan else "-",
                p.pesanan.nama_pelanggan if p.pesanan else "-",
                p.get_metode_pembayaran_display(),
                _format_rupiah(p.jumlah_bayar),
                p.get_status_pembayaran_display(),
                p.referensi_transaksi or "-",
                waktu_str,
            ]
        )
    return rows


def export_pembayaran_pdf(pembayaran_queryset):
    """Generate PDF response for pembayaran export."""
    rows = _build_pembayaran_data(pembayaran_queryset)
    return _build_styled_pdf(
        rows,
        [100, 105, 80, 85, 75, 95, 90],
        "laporan_pembayaran.pdf",
        left_align_cols=[0, 1, 5],
    )


def export_pembayaran_excel(pembayaran_queryset):
    """Generate Excel (.xlsx) response for pembayaran export."""
    rows = _build_pembayaran_data(pembayaran_queryset)
    return _build_styled_excel(
        rows,
        "Laporan Pembayaran",
        "laporan_pembayaran.xlsx",
        left_align_cols=[1, 2, 6],
    )


@role_required("ADMIN")
def laporan_pembayaran(request):
    pembayaran = Pembayaran.objects.select_related(
        "pesanan",
        "pesanan__meja",
        "pesanan__jadwal_shift",
    ).order_by("-waktu_pembayaran", "-id")

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        pembayaran = pembayaran.filter(
            Q(pesanan__kode_pesanan__icontains=pencarian)
            | Q(pesanan__nama_pelanggan__icontains=pencarian)
            | Q(referensi_transaksi__icontains=pencarian)
        )

    metode_filter = request.GET.get("metode", "").strip()
    if metode_filter:
        pembayaran = pembayaran.filter(metode_pembayaran=metode_filter)

    status_filter = request.GET.get("status", "").strip()
    if status_filter:
        pembayaran = pembayaran.filter(status_pembayaran=status_filter)

    tanggal_filter = request.GET.get("tanggal", "").strip()
    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            pembayaran = pembayaran.filter(
                Q(waktu_pembayaran__date=filter_date)
                | Q(
                    waktu_pembayaran__isnull=True,
                    pesanan__waktu_pesanan__date=filter_date,
                )
            )
        except ValueError:
            pass

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_pembayaran_pdf(pembayaran)
    elif export_format == "excel":
        return export_pembayaran_excel(pembayaran)

    status_counts_map = {
        row["status_pembayaran"]: row["total"]
        for row in pembayaran.order_by()
        .values("status_pembayaran")
        .annotate(total=Count("id"))
    }

    status_palette_map = {
        "MENUNGGU": "#F5B700",
        "BERHASIL": "#16A34A",
        "GAGAL": "#E86F1C",
        "DIBATALKAN": "#D9232E",
    }
    fallback_palette = [
        "#D9232E",
        "#F5B700",
        "#16A34A",
        "#E86F1C",
        "#2563EB",
        "#4B5563",
    ]

    status_chart_labels = []
    status_chart_data = []
    status_chart_colors = []

    for idx, (kode, label) in enumerate(Pembayaran.STATUS_PEMBAYARAN_CHOICES):
        status_chart_labels.append(str(label))
        status_chart_data.append(int(status_counts_map.get(kode, 0)))
        status_chart_colors.append(
            status_palette_map.get(
                kode.upper(), fallback_palette[idx % len(fallback_palette)]
            )
        )

    metode_counts_map = {
        row["metode_pembayaran"]: row["total"]
        for row in pembayaran.order_by()
        .values("metode_pembayaran")
        .annotate(total=Count("id"))
    }

    metode_palette_map = {
        "TUNAI": "#16A34A",
        "QRIS": "#D9232E",
        "OVO": "#6D28D9",
        "DANA": "#2563EB",
        "GOPAY": "#0284C7",
        "LINKAJA": "#E11D48",
        "SHOPEEPAY": "#E86F1C",
        "BANK_TRANSFER": "#4B5563",
        "SNAP": "#F5B700",
    }

    metode_chart_labels = []
    metode_chart_data = []
    metode_chart_colors = []

    for idx, (kode, label) in enumerate(Pembayaran.METODE_PEMBAYARAN_CHOICES):
        metode_chart_labels.append(str(label))
        metode_chart_data.append(int(metode_counts_map.get(kode, 0)))
        metode_chart_colors.append(
            metode_palette_map.get(
                kode.upper(), fallback_palette[idx % len(fallback_palette)]
            )
        )

    total_pembayaran_filtered = sum(status_chart_data)
    total_nominal_berhasil = (
        pembayaran.filter(status_pembayaran="BERHASIL").aggregate(
            total=Sum("jumlah_bayar")
        )["total"]
        or 0
    )

    context = {
        "pembayaran": pembayaran,
        "pencarian": pencarian,
        "metode_filter": metode_filter,
        "status_filter": status_filter,
        "tanggal_filter": tanggal_filter,
        "metode_choices": Pembayaran.METODE_PEMBAYARAN_CHOICES,
        "status_choices": Pembayaran.STATUS_PEMBAYARAN_CHOICES,
        "status_chart_labels": status_chart_labels,
        "status_chart_data": status_chart_data,
        "status_chart_colors": status_chart_colors,
        "metode_chart_labels": metode_chart_labels,
        "metode_chart_data": metode_chart_data,
        "metode_chart_colors": metode_chart_colors,
        "total_pembayaran_filtered": total_pembayaran_filtered,
        "total_nominal_berhasil": total_nominal_berhasil,
    }

    return render(
        request,
        "reports/laporan_pembayaran.html",
        context,
    )


# =====================================================
# LAPORAN PENJUALAN
# =====================================================


def _build_penjualan_data(penjualan_queryset):
    """Build table data (header + rows) from a Penjualan queryset."""
    header = [
        "Kode Pesanan",
        "Nama Pelanggan",
        "Layanan",
        "Meja",
        "Status",
        "Total Penjualan",
        "Waktu Pesanan",
    ]
    rows = [header]
    for p in penjualan_queryset:
        rows.append(
            [
                p.kode_pesanan,
                p.nama_pelanggan,
                p.get_jenis_layanan_display(),
                f"Meja {p.meja.nomor}" if p.meja else "-",
                p.get_status_pesanan_display(),
                _format_rupiah(p.total_harga),
                p.waktu_pesanan.strftime("%d-%m-%Y %H:%M"),
            ]
        )
    return rows


def export_penjualan_pdf(penjualan_queryset):
    """Generate PDF response for penjualan export."""
    rows = _build_penjualan_data(penjualan_queryset)
    return _build_styled_pdf(
        rows,
        [110, 120, 75, 55, 80, 85, 95],
        "laporan_penjualan.pdf",
        left_align_cols=[0, 1],
    )


def export_penjualan_excel(penjualan_queryset):
    """Generate Excel (.xlsx) response for penjualan export."""
    rows = _build_penjualan_data(penjualan_queryset)
    return _build_styled_excel(
        rows,
        "Laporan Penjualan",
        "laporan_penjualan.xlsx",
        left_align_cols=[1, 2],
    )


@role_required("ADMIN")
def laporan_penjualan(request):
    penjualan = (
        Pesanan.objects.filter(pembayaran__status_pembayaran="BERHASIL")
        .select_related("meja", "shift_kasir", "jadwal_shift", "pembayaran")
        .order_by("-waktu_pesanan")
    )

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        penjualan = penjualan.filter(
            Q(kode_pesanan__icontains=pencarian)
            | Q(nama_pelanggan__icontains=pencarian)
        )

    layanan_filter = request.GET.get("layanan", "").strip()
    if layanan_filter:
        penjualan = penjualan.filter(jenis_layanan=layanan_filter)

    status_filter = request.GET.get("status", "").strip()
    if status_filter:
        penjualan = penjualan.filter(status_pesanan=status_filter)

    tanggal_filter = request.GET.get("tanggal", "").strip()
    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            penjualan = penjualan.filter(waktu_pesanan__date=filter_date)
        except ValueError:
            pass

    shift_filter = request.GET.get("shift", "").strip()
    if shift_filter:
        penjualan = penjualan.filter(
            Q(jadwal_shift_id=shift_filter)
            | Q(shift_kasir__jadwal_shift_id=shift_filter)
        )

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_penjualan_pdf(penjualan)
    elif export_format == "excel":
        return export_penjualan_excel(penjualan)

    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            daftar_shift = JadwalShift.objects.filter(tanggal=filter_date).order_by(
                "jam_mulai"
            )
        except ValueError:
            daftar_shift = JadwalShift.objects.order_by("-tanggal", "jam_mulai")[:30]
    else:
        daftar_shift = JadwalShift.objects.order_by("-tanggal", "jam_mulai")[:30]

    clean_qs = penjualan.order_by()
    layanan_counts_map = {
        row["jenis_layanan"]: row["total"]
        for row in clean_qs.values("jenis_layanan").annotate(total=Count("id"))
    }

    chart_labels = []
    chart_data = []
    chart_colors = ["#F5B700", "#D9232E", "#198754", "#0D6EFD", "#6C757D"]

    for kode, label in Pesanan.JENIS_LAYANAN_CHOICES:
        chart_labels.append(str(label))
        chart_data.append(int(layanan_counts_map.get(kode, 0)))

    ringkasan_agregat = penjualan.aggregate(total_omzet=Sum("total_harga"))
    total_transaksi_filtered = penjualan.count()
    total_omzet_filtered = ringkasan_agregat["total_omzet"] or 0

    context = {
        "penjualan": penjualan,
        "pencarian": pencarian,
        "layanan_filter": layanan_filter,
        "status_filter": status_filter,
        "tanggal_filter": tanggal_filter,
        "shift_filter": shift_filter,
        "daftar_shift": daftar_shift,
        "jenis_layanan_choices": Pesanan.JENIS_LAYANAN_CHOICES,
        "status_choices": Pesanan.STATUS_PESANAN_CHOICES,
        "chart_labels": chart_labels,
        "chart_data": chart_data,
        "chart_colors": chart_colors,
        "total_pesanan_filtered": total_transaksi_filtered,
        "total_transaksi_filtered": total_transaksi_filtered,
        "total_omzet_filtered": total_omzet_filtered,
    }

    return render(
        request,
        "reports/laporan_penjualan.html",
        context,
    )


# =====================================================
# LAPORAN STOK BARANG
# =====================================================


def _build_stok_data(stok_queryset):
    """Build table data (header + rows) from a Barang queryset."""
    header = [
        "Nama Barang",
        "Satuan",
        "Stok",
        "Stok Minimum",
        "Status",
    ]
    rows = [header]
    for b in stok_queryset:
        status_label = "Stok Menipis" if b.stok <= b.stok_minimum else "Aman"
        rows.append(
            [
                b.nama,
                b.satuan,
                f"{b.stok:g}",
                f"{b.stok_minimum:g}",
                status_label,
            ]
        )
    return rows


def export_stok_pdf(stok_queryset):
    """Generate PDF response for stok export."""
    rows = _build_stok_data(stok_queryset)
    return _build_styled_pdf(
        rows,
        [200, 85, 85, 95, 95],
        "laporan_stok.pdf",
        left_align_cols=[0],
    )


def export_stok_excel(stok_queryset):
    """Generate Excel (.xlsx) response for stok export."""
    rows = _build_stok_data(stok_queryset)
    return _build_styled_excel(
        rows,
        "Laporan Stok",
        "laporan_stok.xlsx",
        left_align_cols=[1],
    )


@role_required("ADMIN")
def laporan_stok(request):
    stok = Barang.objects.filter(status_aktif=True).order_by("nama")

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        stok = stok.filter(
            Q(nama__icontains=pencarian) | Q(satuan__icontains=pencarian)
        )

    status_filter = request.GET.get("status", "").strip().upper()
    if status_filter == "MENIPIS":
        stok = stok.filter(stok__lte=F("stok_minimum"))
    elif status_filter == "AMAN":
        stok = stok.filter(stok__gt=F("stok_minimum"))

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_stok_pdf(stok)
    elif export_format == "excel":
        return export_stok_excel(stok)

    jumlah_menipis = stok.filter(stok__lte=F("stok_minimum")).order_by().count()
    jumlah_aman = stok.filter(stok__gt=F("stok_minimum")).order_by().count()

    status_chart_labels = ["Stok Menipis", "Aman"]
    status_chart_data = [int(jumlah_menipis), int(jumlah_aman)]
    status_chart_colors = ["#D9232E", "#16A34A"]

    satuan_counts_map = {
        row["satuan"]: row["total"]
        for row in stok.order_by().values("satuan").annotate(total=Count("id"))
    }
    satuan_palette = [
        "#F5B700",
        "#2563EB",
        "#E86F1C",
        "#16A34A",
        "#6D28D9",
        "#4B5563",
    ]
    satuan_chart_labels = []
    satuan_chart_data = []
    satuan_chart_colors = []

    for idx, (satuan_nama, total_item) in enumerate(satuan_counts_map.items()):
        satuan_chart_labels.append(str(satuan_nama or "-"))
        satuan_chart_data.append(int(total_item))
        satuan_chart_colors.append(satuan_palette[idx % len(satuan_palette)])

    total_barang_filtered = int(jumlah_menipis + jumlah_aman)

    context = {
        "stok": stok,
        "pencarian": pencarian,
        "status_filter": status_filter,
        "status_chart_labels": status_chart_labels,
        "status_chart_data": status_chart_data,
        "status_chart_colors": status_chart_colors,
        "satuan_chart_labels": satuan_chart_labels,
        "satuan_chart_data": satuan_chart_data,
        "satuan_chart_colors": satuan_chart_colors,
        "total_barang_filtered": total_barang_filtered,
        "jumlah_menipis": jumlah_menipis,
    }

    return render(
        request,
        "reports/laporan_stok.html",
        context,
    )


# =====================================================
# LAPORAN BARANG MASUK
# =====================================================


def _build_barang_masuk_data(barang_masuk_queryset):
    """Build table data (header + rows) from a BarangMasuk queryset."""
    header = [
        "Nama Barang",
        "Satuan",
        "Jumlah Masuk",
        "Harga Beli",
        "Total Biaya",
        "Tanggal",
        "Keterangan",
    ]
    rows = [header]
    for bm in barang_masuk_queryset:
        nama_barang = bm.barang.nama if bm.barang else "-"
        satuan = bm.barang.satuan if bm.barang else "-"
        harga_beli = bm.harga_beli or Decimal("0.00")
        total_biaya = bm.jumlah * harga_beli
        tanggal_str = (
            bm.tanggal.strftime("%d-%m-%Y %H:%M")
            if getattr(bm, "tanggal", None)
            else "-"
        )
        rows.append(
            [
                nama_barang,
                satuan,
                f"{bm.jumlah:g}",
                _format_rupiah(harga_beli),
                _format_rupiah(total_biaya),
                tanggal_str,
                bm.keterangan or "-",
            ]
        )
    return rows


def export_barang_masuk_pdf(barang_masuk_queryset):
    """Generate PDF response for barang masuk export."""
    rows = _build_barang_masuk_data(barang_masuk_queryset)
    return _build_styled_pdf(
        rows,
        [135, 55, 70, 80, 85, 85, 110],
        "laporan_barang_masuk.pdf",
        left_align_cols=[0, 6],
    )


def export_barang_masuk_excel(barang_masuk_queryset):
    """Generate Excel (.xlsx) response for barang masuk export."""
    rows = _build_barang_masuk_data(barang_masuk_queryset)
    return _build_styled_excel(
        rows,
        "Laporan Barang Masuk",
        "laporan_barang_masuk.xlsx",
        left_align_cols=[1, 7],
    )


@role_required("ADMIN")
def laporan_barang_masuk(request):
    biaya_expr = _barang_masuk_biaya_expression()
    barang_masuk = (
        BarangMasuk.objects.select_related("barang")
        .annotate(total_biaya=biaya_expr)
        .order_by("-tanggal", "-id")
    )

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        barang_masuk = barang_masuk.filter(
            Q(barang__nama__icontains=pencarian) | Q(keterangan__icontains=pencarian)
        )

    barang_filter = request.GET.get("barang", "").strip()
    if barang_filter:
        barang_masuk = barang_masuk.filter(barang_id=barang_filter)

    tanggal_filter = request.GET.get("tanggal", "").strip()
    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            barang_masuk = barang_masuk.filter(tanggal__date=filter_date)
        except ValueError:
            pass

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_barang_masuk_pdf(barang_masuk)
    elif export_format == "excel":
        return export_barang_masuk_excel(barang_masuk)

    daftar_barang = Barang.objects.filter(status_aktif=True).order_by("nama")

    jumlah_per_barang = (
        barang_masuk.order_by()
        .values("barang__nama")
        .annotate(
            total_jumlah=Sum("jumlah"),
            total_biaya=Sum(biaya_expr),
        )
        .order_by("-total_jumlah")[:8]
    )

    barang_chart_labels = [str(row["barang__nama"] or "-") for row in jumlah_per_barang]
    barang_chart_data = [float(row["total_jumlah"] or 0) for row in jumlah_per_barang]
    biaya_chart_data = [float(row["total_biaya"] or 0) for row in jumlah_per_barang]

    palette = [
        "#D9232E",
        "#16A34A",
        "#F5B700",
        "#2563EB",
        "#E86F1C",
        "#6D28D9",
        "#0284C7",
        "#4B5563",
    ]
    barang_chart_colors = [
        palette[idx % len(palette)] for idx in range(len(barang_chart_labels))
    ]
    biaya_chart_colors = [
        palette[(idx + 1) % len(palette)] for idx in range(len(barang_chart_labels))
    ]

    ringkasan = barang_masuk.aggregate(
        total_unit=Sum("jumlah"),
        total_biaya=Sum(biaya_expr),
    )
    total_unit_masuk = ringkasan["total_unit"] or 0
    total_biaya_masuk = ringkasan["total_biaya"] or 0

    context = {
        "barang_masuk": barang_masuk,
        "daftar_barang": daftar_barang,
        "pencarian": pencarian,
        "barang_filter": barang_filter,
        "tanggal_filter": tanggal_filter,
        "barang_chart_labels": barang_chart_labels,
        "barang_chart_data": barang_chart_data,
        "barang_chart_colors": barang_chart_colors,
        "biaya_chart_data": biaya_chart_data,
        "biaya_chart_colors": biaya_chart_colors,
        "total_unit_masuk": total_unit_masuk,
        "total_biaya_masuk": total_biaya_masuk,
    }

    return render(
        request,
        "reports/laporan_barang_masuk.html",
        context,
    )


# =====================================================
# LAPORAN BARANG KELUAR
# =====================================================


def _build_barang_keluar_data(barang_keluar_queryset):
    """Build table data (header + rows) from a BarangKeluar queryset."""
    header = [
        "Nama Barang",
        "Satuan",
        "Jumlah Keluar",
        "Tanggal",
        "Keterangan",
    ]
    rows = [header]
    for bk in barang_keluar_queryset:
        nama_barang = bk.barang.nama if bk.barang else "-"
        satuan = bk.barang.satuan if bk.barang else "-"
        tanggal_str = (
            bk.tanggal.strftime("%d-%m-%Y %H:%M")
            if getattr(bk, "tanggal", None)
            else "-"
        )
        rows.append(
            [
                nama_barang,
                satuan,
                f"{bk.jumlah:g}",
                tanggal_str,
                getattr(bk, "keterangan", None) or "-",
            ]
        )
    return rows


def export_barang_keluar_pdf(barang_keluar_queryset):
    """Generate PDF response for barang keluar export."""
    rows = _build_barang_keluar_data(barang_keluar_queryset)
    return _build_styled_pdf(
        rows,
        [150, 65, 80, 100, 155],
        "laporan_barang_keluar.pdf",
        left_align_cols=[0, 4],
    )


def export_barang_keluar_excel(barang_keluar_queryset):
    """Generate Excel (.xlsx) response for barang keluar export."""
    rows = _build_barang_keluar_data(barang_keluar_queryset)
    return _build_styled_excel(
        rows,
        "Laporan Barang Keluar",
        "laporan_barang_keluar.xlsx",
        left_align_cols=[1, 5],
    )


@role_required("ADMIN")
def laporan_barang_keluar(request):
    barang_keluar = BarangKeluar.objects.select_related("barang").order_by(
        "-tanggal", "-id"
    )

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        barang_keluar = barang_keluar.filter(
            Q(barang__nama__icontains=pencarian) | Q(keterangan__icontains=pencarian)
        )

    barang_filter = request.GET.get("barang", "").strip()
    if barang_filter:
        barang_keluar = barang_keluar.filter(barang_id=barang_filter)

    tanggal_filter = request.GET.get("tanggal", "").strip()
    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            barang_keluar = barang_keluar.filter(tanggal__date=filter_date)
        except ValueError:
            pass

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_barang_keluar_pdf(barang_keluar)
    elif export_format == "excel":
        return export_barang_keluar_excel(barang_keluar)

    daftar_barang = Barang.objects.filter(status_aktif=True).order_by("nama")

    jumlah_per_barang = (
        barang_keluar.order_by()
        .values("barang__nama")
        .annotate(
            total_jumlah=Sum("jumlah"),
            total_transaksi=Count("id"),
        )
        .order_by("-total_jumlah")[:8]
    )

    barang_chart_labels = [str(row["barang__nama"] or "-") for row in jumlah_per_barang]
    barang_chart_data = [float(row["total_jumlah"] or 0) for row in jumlah_per_barang]
    frekuensi_chart_data = [
        int(row["total_transaksi"] or 0) for row in jumlah_per_barang
    ]

    palette = [
        "#D9232E",
        "#E86F1C",
        "#F5B700",
        "#2563EB",
        "#16A34A",
        "#6D28D9",
        "#0284C7",
        "#4B5563",
    ]
    barang_chart_colors = [
        palette[idx % len(palette)] for idx in range(len(barang_chart_labels))
    ]
    frekuensi_chart_colors = [
        palette[(idx + 2) % len(palette)] for idx in range(len(barang_chart_labels))
    ]

    ringkasan = barang_keluar.aggregate(
        total_unit=Sum("jumlah"),
        total_transaksi=Count("id"),
    )
    total_unit_keluar = ringkasan["total_unit"] or 0
    total_transaksi_keluar = ringkasan["total_transaksi"] or 0

    context = {
        "barang_keluar": barang_keluar,
        "daftar_barang": daftar_barang,
        "pencarian": pencarian,
        "barang_filter": barang_filter,
        "tanggal_filter": tanggal_filter,
        "barang_chart_labels": barang_chart_labels,
        "barang_chart_data": barang_chart_data,
        "barang_chart_colors": barang_chart_colors,
        "frekuensi_chart_data": frekuensi_chart_data,
        "frekuensi_chart_colors": frekuensi_chart_colors,
        "total_unit_keluar": total_unit_keluar,
        "total_transaksi_keluar": total_transaksi_keluar,
    }

    return render(
        request,
        "reports/laporan_barang_keluar.html",
        context,
    )


# =====================================================
# LAPORAN MENU TERLARIS
# =====================================================


def _build_menu_terlaris_data(menu_rows):
    """Build table data (header + rows) from aggregated menu rows."""
    header = [
        "Peringkat",
        "Nama Menu",
        "Kategori",
        "Harga Satuan",
        "Total Terjual",
        "Total Pendapatan",
    ]
    rows = [header]
    for idx, item in enumerate(menu_rows, start=1):
        rows.append(
            [
                f"#{idx}",
                item["menu__nama"] or "-",
                item["menu__kategori__nama"] or "-",
                _format_rupiah(item["menu__harga"]),
                f"{item['total_terjual'] or 0} porsi",
                _format_rupiah(item["total_pendapatan"]),
            ]
        )
    return rows


def export_menu_terlaris_pdf(menu_rows):
    """Generate PDF response for menu terlaris export."""
    rows = _build_menu_terlaris_data(menu_rows)
    return _build_styled_pdf(
        rows,
        [55, 160, 95, 80, 75, 90],
        "laporan_menu_terlaris.pdf",
        left_align_cols=[1, 2],
    )


def export_menu_terlaris_excel(menu_rows):
    """Generate Excel (.xlsx) response for menu terlaris export."""
    rows = _build_menu_terlaris_data(menu_rows)
    return _build_styled_excel(
        rows,
        "Laporan Menu Terlaris",
        "laporan_menu_terlaris.xlsx",
        left_align_cols=[2, 3],
    )


def _resolve_menu_media_url(raw_foto):
    """Normalize relative image path from Menu.foto into a valid media URL."""
    if not raw_foto:
        return ""
    cleaned_path = str(raw_foto).lstrip("/")
    media_prefix = settings.MEDIA_URL.lstrip("/")
    if media_prefix and cleaned_path.startswith(media_prefix):
        return "/" + cleaned_path
    return f"{settings.MEDIA_URL}{cleaned_path}"


@role_required("ADMIN")
def laporan_menu_terlaris(request):
    detail_qs = DetailPesanan.objects.filter(
        pesanan__pembayaran__status_pembayaran="BERHASIL"
    ).select_related("menu", "menu__kategori", "pesanan")

    pencarian = request.GET.get("cari", "").strip()
    if pencarian:
        detail_qs = detail_qs.filter(
            Q(menu__nama__icontains=pencarian)
            | Q(menu__kategori__nama__icontains=pencarian)
        )

    kategori_filter = request.GET.get("kategori", "").strip()
    if kategori_filter:
        detail_qs = detail_qs.filter(menu__kategori_id=kategori_filter)

    tanggal_filter = request.GET.get("tanggal", "").strip()
    if tanggal_filter:
        try:
            filter_date = datetime.strptime(tanggal_filter, "%Y-%m-%d").date()
            detail_qs = detail_qs.filter(pesanan__waktu_pesanan__date=filter_date)
        except ValueError:
            pass

    subtotal_expr = ExpressionWrapper(
        F("jumlah") * F("harga_satuan"),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )

    raw_rows = (
        detail_qs.order_by()
        .values(
            "menu_id",
            "menu__nama",
            "menu__harga",
            "menu__foto",
            "menu__kategori__nama",
        )
        .annotate(
            total_terjual=Sum("jumlah"),
            total_pendapatan=Sum(subtotal_expr),
            jumlah_transaksi=Count("pesanan_id", distinct=True),
        )
        .order_by("-total_terjual", "-total_pendapatan")
    )

    menu_terlaris = []
    for row in raw_rows:
        item = dict(row)
        item["gambar_url"] = _resolve_menu_media_url(row.get("menu__foto"))
        menu_terlaris.append(item)

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_menu_terlaris_pdf(menu_terlaris)
    elif export_format == "excel":
        return export_menu_terlaris_excel(menu_terlaris)

    daftar_kategori = KategoriMenu.objects.all().order_by("nama")

    top_menus = menu_terlaris[:8]
    chart_labels = [str(row["menu__nama"] or "-") for row in top_menus]
    porsi_chart_data = [int(row["total_terjual"] or 0) for row in top_menus]
    omzet_chart_data = [float(row["total_pendapatan"] or 0) for row in top_menus]

    palette = [
        "#D9232E",
        "#F5B700",
        "#16A34A",
        "#2563EB",
        "#E86F1C",
        "#6D28D9",
        "#0284C7",
        "#4B5563",
    ]
    porsi_chart_colors = [
        palette[idx % len(palette)] for idx in range(len(chart_labels))
    ]
    omzet_chart_colors = [
        palette[(idx + 1) % len(palette)] for idx in range(len(chart_labels))
    ]

    total_porsi_terjual = sum(int(r["total_terjual"] or 0) for r in menu_terlaris)
    total_pendapatan_menu = sum(
        float(r["total_pendapatan"] or 0) for r in menu_terlaris
    )

    context = {
        "menu_terlaris": menu_terlaris,
        "daftar_kategori": daftar_kategori,
        "pencarian": pencarian,
        "kategori_filter": kategori_filter,
        "tanggal_filter": tanggal_filter,
        "chart_labels": chart_labels,
        "porsi_chart_data": porsi_chart_data,
        "porsi_chart_colors": porsi_chart_colors,
        "omzet_chart_data": omzet_chart_data,
        "omzet_chart_colors": omzet_chart_colors,
        "total_porsi_terjual": total_porsi_terjual,
        "total_pendapatan_menu": total_pendapatan_menu,
    }

    return render(
        request,
        "reports/laporan_menu_terlaris.html",
        context,
    )


# =====================================================
# LAPORAN PEMASUKAN DAN PENGELUARAN
# =====================================================


def _build_arus_kas_data(arus_kas_rows):
    """Build table data (header + rows) for pemasukan & pengeluaran export."""
    header = [
        "Tanggal",
        "Jenis",
        "Keterangan",
        "Nominal",
    ]
    rows = [header]
    for item in arus_kas_rows:
        tanggal_str = (
            item["tanggal"].strftime("%d-%m-%Y %H:%M") if item["tanggal"] else "-"
        )
        rows.append(
            [
                tanggal_str,
                item["jenis"],
                item["keterangan"],
                _format_rupiah(item["nominal"]),
            ]
        )
    return rows


def export_arus_kas_pdf(arus_kas_rows):
    """Generate PDF response for pemasukan dan pengeluaran export."""
    rows = _build_arus_kas_data(arus_kas_rows)
    return _build_styled_pdf(
        rows,
        [105, 95, 240, 105],
        "laporan_pemasukan_pengeluaran.pdf",
        left_align_cols=[2],
    )


def export_arus_kas_excel(arus_kas_rows):
    """Generate Excel (.xlsx) response for pemasukan dan pengeluaran export."""
    rows = _build_arus_kas_data(arus_kas_rows)
    return _build_styled_excel(
        rows,
        "Pemasukan & Pengeluaran",
        "laporan_pemasukan_pengeluaran.xlsx",
        left_align_cols=[3],
    )


@role_required("ADMIN")
def laporan_pemasukan_pengeluaran(request):
    biaya_expr = _barang_masuk_biaya_expression()

    pembayaran_qs = Pembayaran.objects.filter(
        status_pembayaran="BERHASIL"
    ).select_related("pesanan")
    barang_masuk_qs = BarangMasuk.objects.select_related("barang").annotate(
        total_biaya=biaya_expr
    )

    tanggal_mulai = request.GET.get("tanggal_mulai", "").strip()
    tanggal_akhir = request.GET.get("tanggal_akhir", "").strip()
    jenis_filter = request.GET.get("jenis", "").strip().upper()

    if tanggal_mulai:
        try:
            start_date = datetime.strptime(tanggal_mulai, "%Y-%m-%d").date()
            pembayaran_qs = pembayaran_qs.filter(waktu_pembayaran__date__gte=start_date)
            barang_masuk_qs = barang_masuk_qs.filter(tanggal__date__gte=start_date)
        except ValueError:
            pass

    if tanggal_akhir:
        try:
            end_date = datetime.strptime(tanggal_akhir, "%Y-%m-%d").date()
            pembayaran_qs = pembayaran_qs.filter(waktu_pembayaran__date__lte=end_date)
            barang_masuk_qs = barang_masuk_qs.filter(tanggal__date__lte=end_date)
        except ValueError:
            pass

    pemasukan = pembayaran_qs.aggregate(total=Sum("jumlah_bayar"))["total"] or Decimal(
        "0.00"
    )
    pengeluaran = barang_masuk_qs.aggregate(total=Sum(biaya_expr))["total"] or Decimal(
        "0.00"
    )
    saldo = pemasukan - pengeluaran

    arus_kas = []
    if jenis_filter in ("", "PEMASUKAN"):
        for p in pembayaran_qs.order_by("-waktu_pembayaran")[:200]:
            kode = p.pesanan.kode_pesanan if p.pesanan else "-"
            pelanggan = p.pesanan.nama_pelanggan if p.pesanan else "-"
            arus_kas.append(
                {
                    "tanggal": p.waktu_pembayaran,
                    "jenis": "PEMASUKAN",
                    "jenis_label": "Pemasukan",
                    "keterangan": f"Penjualan #{kode} ({pelanggan}) - {p.get_metode_pembayaran_display()}",
                    "nominal": p.jumlah_bayar or Decimal("0.00"),
                }
            )

    if jenis_filter in ("", "PENGELUARAN"):
        for bm in barang_masuk_qs.order_by("-tanggal")[:200]:
            nama_barang = bm.barang.nama if bm.barang else "-"
            satuan = bm.barang.satuan if bm.barang else ""
            arus_kas.append(
                {
                    "tanggal": bm.tanggal,
                    "jenis": "PENGELUARAN",
                    "jenis_label": "Pengeluaran",
                    "keterangan": f"Pembelian {nama_barang} ({bm.jumlah:g} {satuan})".strip(),
                    "nominal": bm.total_biaya or Decimal("0.00"),
                }
            )

    arus_kas.sort(
        key=lambda item: item["tanggal"] or timezone.now(),
        reverse=True,
    )

    export_format = request.GET.get("export", "").strip().lower()
    if export_format == "pdf":
        return export_arus_kas_pdf(arus_kas)
    elif export_format == "excel":
        return export_arus_kas_excel(arus_kas)

    perbandingan_labels = ["Pemasukan", "Pengeluaran"]
    perbandingan_data = [float(pemasukan), float(pengeluaran)]
    perbandingan_colors = ["#16A34A", "#D9232E"]

    anchor_date = timezone.localdate()
    if tanggal_akhir:
        try:
            anchor_date = datetime.strptime(tanggal_akhir, "%Y-%m-%d").date()
        except ValueError:
            pass

    tren_labels = []
    tren_pemasukan_data = []
    tren_pengeluaran_data = []
    for i in range(6, -1, -1):
        tgl = anchor_date - timezone.timedelta(days=i)
        tren_labels.append(tgl.strftime("%d %b"))
        in_day = (
            Pembayaran.objects.filter(
                status_pembayaran="BERHASIL",
                waktu_pembayaran__date=tgl,
            ).aggregate(total=Sum("jumlah_bayar"))["total"]
            or 0
        )
        out_day = (
            BarangMasuk.objects.filter(tanggal__date=tgl).aggregate(
                total=Sum(biaya_expr)
            )["total"]
            or 0
        )
        tren_pemasukan_data.append(float(in_day))
        tren_pengeluaran_data.append(float(out_day))

    context = {
        "pemasukan": pemasukan,
        "pengeluaran": pengeluaran,
        "saldo": saldo,
        "arus_kas": arus_kas,
        "tanggal_mulai": tanggal_mulai,
        "tanggal_akhir": tanggal_akhir,
        "jenis_filter": jenis_filter,
        "perbandingan_labels": perbandingan_labels,
        "perbandingan_data": perbandingan_data,
        "perbandingan_colors": perbandingan_colors,
        "tren_labels": tren_labels,
        "tren_pemasukan_data": tren_pemasukan_data,
        "tren_pengeluaran_data": tren_pengeluaran_data,
    }

    return render(
        request,
        "reports/laporan_pemasukan_pengeluaran.html",
        context,
    )

# =====================================================
# LAPORAN KASIR (SHIFT AKTIF)
# =====================================================


@role_required("KASIR")
def laporan_kasir(request):
    from apps.accounts.models import Karyawan

    karyawan = Karyawan.objects.filter(user=request.user).first()
    shift_kasir_aktif = None
    if karyawan is not None:
        shift_kasir_aktif = (
            ShiftKasir.objects.filter(
                karyawan=karyawan,
                waktu_selesai__isnull=True,
            )
            .select_related("jadwal_shift")
            .first()
        )

    jadwal_aktif = (
        shift_kasir_aktif.jadwal_shift
        if shift_kasir_aktif and shift_kasir_aktif.jadwal_shift
        else JadwalShift.objects.filter(
            tanggal=timezone.localdate(),
            status_aktif=True,
        ).first()
    )

    if jadwal_aktif is not None:
        pesanan_shift = (
            Pesanan.objects.filter(
                Q(shift_kasir__jadwal_shift=jadwal_aktif)
                | Q(jadwal_shift=jadwal_aktif)
            )
            .select_related("meja")
            .distinct()
            .order_by("-waktu_pesanan")
        )
    elif shift_kasir_aktif is not None:
        pesanan_shift = (
            Pesanan.objects.filter(shift_kasir=shift_kasir_aktif)
            .select_related("meja")
            .order_by("-waktu_pesanan")
        )
    else:
        hari_ini = timezone.localdate()
        pesanan_shift = (
            Pesanan.objects.filter(waktu_pesanan__date=hari_ini)
            .select_related("meja")
            .order_by("-waktu_pesanan")
        )

    pembayaran_berhasil = (
        Pembayaran.objects.filter(
            pesanan__in=pesanan_shift,
            status_pembayaran="BERHASIL",
        )
        .select_related("pesanan")
        .order_by("-waktu_pembayaran", "-id")
    )

    total_pesanan = pesanan_shift.count()
    total_pembayaran = pembayaran_berhasil.count()
    total_pendapatan = (
        pembayaran_berhasil.aggregate(total=Sum("jumlah_bayar"))["total"]
        or Decimal("0.00")
    )

    context = {
        "shift_aktif": shift_kasir_aktif,
        "total_pesanan": total_pesanan,
        "total_pembayaran": total_pembayaran,
        "total_pendapatan": total_pendapatan,
        "pembayaran_berhasil": pembayaran_berhasil,
        "pesanan_shift": pesanan_shift,
    }

    return render(
        request,
        "kasir/laporan_kasir.html",
        context,
    )
