from datetime import time

from django.utils import timezone

from .models import JadwalShift

SHIFT_DEFINITIONS = {
    "SHIFT_1": {"label": "Shift 1", "start": time(0, 0), "end": time(8, 0)},
    "SHIFT_2": {"label": "Shift 2", "start": time(8, 0), "end": time(15, 0)},
    "SHIFT_3": {"label": "Shift 3", "start": time(15, 0), "end": time(0, 0)},
}


def get_shift_code_for_time(dt=None):
    """Return SHIFT_1/2/3 for given aware datetime (local) or now."""
    current = timezone.localtime(dt) if dt else timezone.localtime()
    t = current.time()
    if time(0, 0) <= t < time(8, 0):
        return "SHIFT_1"
    if time(8, 0) <= t < time(15, 0):
        return "SHIFT_2"
    return "SHIFT_3"


def get_shift_bounds_for_code(shift_code):
    return SHIFT_DEFINITIONS[shift_code]


def get_or_create_jadwal_shift_for_now(dt=None):
    """Get or create today's JadwalShift matching current time slot."""
    current = timezone.localtime(dt) if dt else timezone.localtime()
    shift_code = get_shift_code_for_time(current)
    bounds = SHIFT_DEFINITIONS[shift_code]
    jadwal, _ = JadwalShift.objects.get_or_create(
        tanggal=current.date(),
        shift=shift_code,
        defaults={
            "jam_mulai": bounds["start"],
            "jam_selesai": bounds["end"],
            "status_aktif": True,
        },
    )
    # If admin created with different times/status, still return it (mapping by date+shift unique)
    if not jadwal.status_aktif:
        jadwal.status_aktif = True
        jadwal.save(update_fields=["status_aktif"])
    return jadwal


def get_jadwal_shift_aktif(dt=None):
    """Return JadwalShift for current time slot today (create if missing)."""
    return get_or_create_jadwal_shift_for_now(dt)
