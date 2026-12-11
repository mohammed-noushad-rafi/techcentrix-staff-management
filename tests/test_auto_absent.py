from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from django.core.management import call_command

from attendance.models import AttendanceRecord
from attendance.services import mark_absent_for_date

IST = ZoneInfo('Asia/Kolkata')
WED = date(2026, 7, 15)


@pytest.mark.django_db
class TestMarkAbsent:
    def test_marks_staff_without_check_in(self, intern, employee, admin, office):
        n = mark_absent_for_date(WED, now=datetime(2026, 7, 15, 10, 30, tzinfo=IST))
        assert n == 2
        assert AttendanceRecord.objects.filter(date=WED, status='absent').count() == 2
        assert not AttendanceRecord.objects.filter(user=admin).exists()

    def test_not_before_grace_period(self, intern, office):
        assert mark_absent_for_date(WED, now=datetime(2026, 7, 15, 9, 10, tzinfo=IST)) == 0

    def test_skips_weekends(self, intern, office):
        sat = date(2026, 7, 18)
        assert mark_absent_for_date(sat, now=datetime(2026, 7, 18, 19, 0, tzinfo=IST)) == 0

    def test_does_not_override_leave_or_check_in(self, intern, employee, office):
        AttendanceRecord.objects.create(user=intern, date=WED, status='leave')
        AttendanceRecord.objects.create(user=employee, date=WED, status='present',
                                        check_in_time='09:01')
        assert mark_absent_for_date(WED, now=datetime(2026, 7, 15, 19, 0, tzinfo=IST)) == 0
        assert AttendanceRecord.objects.get(user=intern).status == 'leave'

    def test_idempotent(self, intern, office):
        now = datetime(2026, 7, 15, 19, 0, tzinfo=IST)
        assert mark_absent_for_date(WED, now=now) == 1
        assert mark_absent_for_date(WED, now=now) == 0

    def test_inactive_staff_ignored(self, intern, office):
        intern.staff_profile.status = 'inactive'
        intern.staff_profile.save()
        assert mark_absent_for_date(WED, now=datetime(2026, 7, 15, 19, 0, tzinfo=IST)) == 0

    def test_management_command(self, intern, office):
        call_command('mark_absent', date='2026-07-14')  # a past Tuesday
        assert AttendanceRecord.objects.get(user=intern).status == 'absent'


class TestScheduler:
    def test_registers_weekday_jobs_at_configured_times(self, settings):
        from attendance import scheduler
        settings.ABSENT_JOB_TIMES = ['10:30', '19:00']
        scheduler._scheduler = None
        sched = scheduler.start()
        try:
            jobs = {j.id: j for j in sched.get_jobs()}
            assert set(jobs) == {'auto_absent_0', 'auto_absent_1'}
            trig = str(jobs['auto_absent_0'].trigger)
            assert "hour='10'" in trig and "minute='30'" in trig and "day_of_week='mon-fri'" in trig
        finally:
            sched.shutdown(wait=False)
            scheduler._scheduler = None

    def test_not_started_during_tests(self):
        from attendance import scheduler
        assert scheduler.should_start() is False
