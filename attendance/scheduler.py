"""
In-process APScheduler that runs the auto-absent job at the configured local
times (default 10:30 and 19:00 IST). Started from AttendanceConfig.ready() only
when the web server is actually running, never during migrate/test/shell.
"""
import logging
import os
import sys

from django.conf import settings

logger = logging.getLogger(__name__)
_scheduler = None


def _run_absent_job():
    from django.db import close_old_connections
    from .services import mark_absent_for_date

    close_old_connections()
    try:
        marked = mark_absent_for_date()
        logger.info('Auto-absent job marked %s staff absent', marked)
    finally:
        close_old_connections()


def should_start():
    if not getattr(settings, 'ENABLE_SCHEDULER', False):
        return False
    argv = ' '.join(sys.argv)
    if 'runserver' in argv:
        # Django's autoreloader spawns a child process; only start in the child.
        return os.environ.get('RUN_MAIN') == 'true'
    return 'gunicorn' in argv or 'uvicorn' in argv


def start():
    global _scheduler
    if _scheduler is not None:
        return _scheduler
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger

    _scheduler = BackgroundScheduler(timezone=settings.TIME_ZONE)
    for i, hhmm in enumerate(settings.ABSENT_JOB_TIMES):
        hour, minute = (int(x) for x in hhmm.split(':'))
        _scheduler.add_job(
            _run_absent_job, CronTrigger(day_of_week='mon-fri', hour=hour, minute=minute),
            id=f'auto_absent_{i}', replace_existing=True, max_instances=1, coalesce=True,
            misfire_grace_time=30 * 60,
        )
    _scheduler.start()
    logger.info('APScheduler started: auto-absent at %s', ', '.join(settings.ABSENT_JOB_TIMES))
    return _scheduler
