from datetime import date

from django.core.management.base import BaseCommand, CommandError

from attendance.services import mark_absent_for_date


class Command(BaseCommand):
    help = 'Mark absent for staff who did not check in after the grace period.'

    def add_arguments(self, parser):
        parser.add_argument('--date', type=str, default=None, help='YYYY-MM-DD (defaults to today)')

    def handle(self, *args, **options):
        target = None
        if options.get('date'):
            try:
                target = date.fromisoformat(options['date'])
            except ValueError:
                raise CommandError('--date must be YYYY-MM-DD')
        marked = mark_absent_for_date(target)
        self.stdout.write(self.style.SUCCESS(f'Done: {marked} marked absent.'))
