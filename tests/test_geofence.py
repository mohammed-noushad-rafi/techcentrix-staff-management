from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

import pytest

from attendance.models import AttendanceRecord, haversine_distance
from tests.conftest import OFFICE_LAT, OFFICE_LNG

IST = ZoneInfo('Asia/Kolkata')


def ist(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


class TestHaversine:
    def test_zero_distance(self):
        assert haversine_distance(OFFICE_LAT, OFFICE_LNG, OFFICE_LAT, OFFICE_LNG) == 0

    def test_known_distance_mysuru_to_bengaluru(self):
        # Mysuru Palace -> Bengaluru Vidhana Soudha is ~128 km as the crow flies.
        d = haversine_distance(12.3052, 76.6552, 12.9796, 77.5907)
        assert 125_000 < d < 130_000

    def test_symmetry(self):
        a = haversine_distance(12.30, 76.65, 12.31, 76.66)
        b = haversine_distance(12.31, 76.66, 12.30, 76.65)
        assert a == pytest.approx(b)


CHECK_IN = '/api/attendance/check-in/'
CHECK_OUT = '/api/attendance/check-out/'


@pytest.mark.django_db
class TestCheckIn:
    def test_inside_geofence_on_time_is_present(self, api, intern, office):
        with mock.patch('attendance.views.local_now', return_value=ist(2026, 7, 15, 9, 5)):
            r = api(intern).post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 200, r.data
        rec = AttendanceRecord.objects.get(user=intern)
        assert rec.status == 'present'
        assert rec.check_in_time.hour == 9 and rec.check_in_time.minute == 5

    def test_check_in_time_is_stored_in_local_time_not_utc(self, api, intern, office):
        # Regression: timezone.now().time() stored UTC (03:45) for a 09:15 IST check-in.
        with mock.patch('attendance.views.local_now', return_value=ist(2026, 7, 15, 9, 45)):
            api(intern).post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        rec = AttendanceRecord.objects.get(user=intern)
        assert rec.check_in_time.hour == 9
        assert rec.status == 'late'
        assert rec.late_minutes == 30  # 45 min after shift start minus 15 min grace

    def test_outside_geofence_rejected(self, api, intern, office):
        # ~1.1 km north of the office
        r = api(intern).post(CHECK_IN, {'lat': OFFICE_LAT + 0.01, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 400
        assert r.data['within_range'] is False
        assert r.data['distance_m'] > 1000
        assert not AttendanceRecord.objects.filter(user=intern).exists()

    @pytest.mark.parametrize('payload', [
        {}, {'lat': 'abc', 'lng': 76.6}, {'lat': 200, 'lng': 76.6}, {'lat': 12.3, 'lng': -500},
    ])
    def test_invalid_coordinates_return_400_not_500(self, api, intern, office, payload):
        r = api(intern).post(CHECK_IN, payload, format='json')
        assert r.status_code == 400

    def test_double_check_in_is_idempotent(self, api, intern, office):
        c = api(intern)
        with mock.patch('attendance.views.local_now', return_value=ist(2026, 7, 15, 9, 0)):
            c.post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        with mock.patch('attendance.views.local_now', return_value=ist(2026, 7, 15, 11, 0)):
            r = c.post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.data['detail'] == 'Already checked in today.'
        assert AttendanceRecord.objects.get(user=intern).check_in_time.hour == 9

    def test_admin_cannot_check_in(self, api, admin, office):
        r = api(admin).post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 400

    def test_no_office_configured(self, api, intern):
        r = api(intern).post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 400

    def test_unauthenticated_rejected(self, api, office):
        r = api().post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 401

    def test_check_out_computes_hours(self, api, intern, office):
        c = api(intern)
        with mock.patch('attendance.views.local_now', return_value=ist(2026, 7, 15, 9, 0)):
            c.post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        with mock.patch('attendance.views.local_now', return_value=ist(2026, 7, 15, 17, 30)):
            r = c.post(CHECK_OUT, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 200
        assert AttendanceRecord.objects.get(user=intern).total_hours == 8.5

    def test_department_office_takes_priority(self, api, make_user, office, admin):
        from attendance.models import OfficeLocation
        OfficeLocation.objects.create(name='Lab', latitude=12.40, longitude=76.70,
                                      radius_meters=50, department='R&D', created_by=admin)
        rd = make_user('rd1', department='R&D')
        # Standing at HQ is not enough for an R&D employee.
        r = api(rd).post(CHECK_IN, {'lat': OFFICE_LAT, 'lng': OFFICE_LNG}, format='json')
        assert r.status_code == 400
