import pytest
from rest_framework.test import APIClient

from accounts.models import StaffProfile, User
from attendance.models import OfficeLocation
from boards.models import Board, Column, DEFAULT_COLUMNS
from workspaces.models import Workspace

# KR Mohalla, Mysuru (approx.) — used as the office geofence centre in tests.
OFFICE_LAT, OFFICE_LNG = 12.3051, 76.6551


@pytest.fixture
def make_user(db):
    def _make(username, role='intern', department='IT', password='pass12345'):
        user = User.objects.create_user(username=username, email=f'{username}@example.com',
                                        password=password, role=role)
        if role != 'admin':
            StaffProfile.objects.create(user=user, full_name=username.title(), department=department)
        return user
    return _make


@pytest.fixture
def admin(make_user):
    return make_user('admin', role='admin')


@pytest.fixture
def intern(make_user):
    return make_user('intern1', role='intern')


@pytest.fixture
def employee(make_user):
    return make_user('emp1', role='employee')


@pytest.fixture
def api():
    def _client(user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client
    return _client


@pytest.fixture
def office(db, admin):
    return OfficeLocation.objects.create(
        name='HQ', latitude=OFFICE_LAT, longitude=OFFICE_LNG, radius_meters=100,
        shift_start='09:00', shift_end='18:00', grace_minutes=15, created_by=admin,
    )


@pytest.fixture
def board(db, admin):
    ws = Workspace.objects.create(name='TC', owner=admin)
    b = Board.objects.create(workspace=ws, name='Sprint', created_by=admin)
    for i, name in enumerate(DEFAULT_COLUMNS):
        Column.objects.create(board=b, name=name, order=i)
    return b
