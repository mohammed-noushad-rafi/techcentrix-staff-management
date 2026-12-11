from datetime import date

import pytest

from attendance.models import AttendanceRecord, LeaveRequest

LEAVES = '/api/attendance/leaves/'


@pytest.mark.django_db
class TestLeaveWorkflow:
    def _apply(self, api, user, **kw):
        body = {'leave_type': 'sick', 'from_date': '2026-08-03', 'to_date': '2026-08-05',
                'reason': 'Fever', **kw}
        return api(user).post(LEAVES, body, format='json')

    def test_staff_applies_and_admin_approves(self, api, intern, admin):
        r = self._apply(api, intern)
        assert r.status_code == 201 and r.data['status'] == 'pending'
        assert r.data['days_requested'] == 3
        r = api(admin).post(f"{LEAVES}{r.data['id']}/approve/", {'note': 'Get well'}, format='json')
        assert r.status_code == 200 and r.data['status'] == 'approved'
        days = AttendanceRecord.objects.filter(user=intern, status='leave').values_list('date', flat=True)
        assert sorted(days) == [date(2026, 8, 3), date(2026, 8, 4), date(2026, 8, 5)]

    def test_staff_cannot_approve_own_leave(self, api, intern):
        leave_id = self._apply(api, intern).data['id']
        r = api(intern).post(f'{LEAVES}{leave_id}/approve/')
        assert r.status_code == 403
        assert LeaveRequest.objects.get(id=leave_id).status == 'pending'

    def test_staff_cannot_set_status_on_create(self, api, intern):
        r = self._apply(api, intern, status='approved')
        assert r.data['status'] == 'pending'

    def test_end_before_start_rejected(self, api, intern):
        r = self._apply(api, intern, from_date='2026-08-05', to_date='2026-08-03')
        assert r.status_code == 400

    def test_cannot_approve_twice(self, api, intern, admin):
        leave_id = self._apply(api, intern).data['id']
        api(admin).post(f'{LEAVES}{leave_id}/reject/')
        r = api(admin).post(f'{LEAVES}{leave_id}/approve/')
        assert r.status_code == 400

    def test_cannot_edit_after_decision(self, api, intern, admin):
        leave_id = self._apply(api, intern).data['id']
        api(admin).post(f'{LEAVES}{leave_id}/approve/')
        r = api(intern).patch(f'{LEAVES}{leave_id}/', {'to_date': '2026-08-20'}, format='json')
        assert r.status_code == 400

    def test_staff_only_see_own_leaves(self, api, intern, employee, admin):
        self._apply(api, intern)
        self._apply(api, employee)
        assert len(api(intern).get(LEAVES).data) == 1
        assert len(api(admin).get(LEAVES).data) == 2
