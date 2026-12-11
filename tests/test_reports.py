import pytest

from attendance.models import AttendanceRecord


@pytest.mark.django_db
def test_pdf_report_is_generated(api, admin, intern, office):
    AttendanceRecord.objects.create(user=intern, date='2026-07-14', status='present',
                                    check_in_time='09:02', check_out_time='18:00', total_hours=8.97)
    r = api(admin).get('/api/attendance/reports/pdf/',
                       {'staff_id': intern.id, 'from_date': '2026-07-13', 'to_date': '2026-07-17'})
    assert r.status_code == 200
    assert r['Content-Type'] == 'application/pdf'
    assert r.content[:4] == b'%PDF'


@pytest.mark.django_db
def test_admin_override_validates_status(api, admin, intern):
    url = '/api/attendance/admin/override/'
    r = api(admin).post(url, {'user_id': intern.id, 'date': '2026-07-14', 'status': 'vacation'}, format='json')
    assert r.status_code == 400
    r = api(admin).post(url, {'user_id': intern.id, 'date': '2026-07-14', 'status': 'wfh'}, format='json')
    assert r.status_code == 200 and r.data['status'] == 'wfh'
