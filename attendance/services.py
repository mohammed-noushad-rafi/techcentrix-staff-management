"""Attendance business logic shared by API views, the scheduler and management commands."""
from datetime import datetime, timedelta

from django.utils import timezone

from .models import AttendanceRecord, OfficeLocation

SKIP_STATUSES = ('leave', 'holiday', 'wfh', 'half_day', 'absent')


class InvalidCoordinates(ValueError):
    pass


def parse_coordinates(lat, lng):
    """Validate raw lat/lng from a request. Raises InvalidCoordinates."""
    if lat in (None, '') or lng in (None, ''):
        raise InvalidCoordinates('lat and lng are required.')
    try:
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        raise InvalidCoordinates('lat and lng must be numbers.')
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise InvalidCoordinates('lat/lng out of range.')
    return lat, lng


def local_now():
    """Current time in the project time zone (TIME_ZONE), not UTC."""
    return timezone.localtime()


def local_today():
    return timezone.localdate()


def office_for_user(user):
    """Department-specific active office, falling back to the global one."""
    profile = getattr(user, 'staff_profile', None)
    dept = profile.department if profile else ''
    return (
        OfficeLocation.objects.filter(is_active=True, department=dept).first()
        or OfficeLocation.objects.filter(is_active=True, department='').first()
    )


def mark_absent_for_date(target_date=None, now=None):
    """
    Mark every active, non-admin staff member absent for ``target_date`` if they
    have no check-in and no leave/holiday/WFH record. Weekends are skipped, and
    for today nobody is marked until their office's grace period has passed.
    Returns the number of records marked absent.
    """
    from accounts.models import StaffProfile

    now = now or local_now()
    target_date = target_date or now.date()
    if target_date.weekday() >= 5:
        return 0

    marked = 0
    profiles = (StaffProfile.objects.filter(status='active')
                .exclude(user__role='admin').select_related('user'))
    for profile in profiles:
        user = profile.user
        location = office_for_user(user)
        if not location:
            continue

        grace_deadline = (datetime.combine(target_date, location.shift_start)
                          + timedelta(minutes=location.grace_minutes)).time()
        if target_date == now.date() and now.time() < grace_deadline:
            continue

        existing = AttendanceRecord.objects.filter(user=user, date=target_date).first()
        if existing:
            if existing.check_in_time is not None or existing.status in SKIP_STATUSES:
                continue
            existing.status = 'absent'
            existing.notes = 'Auto-marked absent: no check-in recorded'
            existing.save(update_fields=['status', 'notes', 'updated_at'])
        else:
            AttendanceRecord.objects.create(
                user=user, date=target_date, status='absent', office_location=location,
                notes='Auto-marked absent: no check-in recorded',
            )
        marked += 1
    return marked
