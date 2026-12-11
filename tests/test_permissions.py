import pytest

from tasks.models import Task


@pytest.fixture
def task(db, board, admin, intern):
    return Task.objects.create(board=board, column=board.columns.first(), title='Build API',
                               created_by=admin, assignee=intern)


@pytest.mark.django_db
class TestRoleBasedAccess:
    def test_login_returns_jwt_pair(self, api, intern):
        r = api().post('/api/auth/login/', {'username': 'intern1', 'password': 'pass12345'}, format='json')
        assert r.status_code == 200
        assert {'access', 'refresh'} <= set(r.data)
        assert r.data['user']['role'] == 'intern'

    def test_login_wrong_password(self, api, intern):
        r = api().post('/api/auth/login/', {'username': 'intern1', 'password': 'nope'}, format='json')
        assert r.status_code == 401

    def test_jwt_protects_endpoints(self, api, intern):
        token = api().post('/api/auth/login/', {'username': 'intern1', 'password': 'pass12345'},
                           format='json').data['access']
        c = api()
        assert c.get('/api/auth/me/').status_code == 401
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        assert c.get('/api/auth/me/').status_code == 200

    @pytest.mark.parametrize('url', [
        '/api/staff/', '/api/admin/dashboard/', '/api/attendance/admin/today/',
        '/api/attendance/reports/all/', '/api/attendance/office-locations/',
    ])
    def test_admin_only_endpoints(self, api, intern, admin, url):
        assert api(intern).get(url).status_code == 403
        assert api(admin).get(url).status_code == 200

    def test_intern_cannot_self_complete_task(self, api, intern, task):
        # Regression: is_completed was writable via PATCH, bypassing admin verification.
        r = api(intern).patch(f'/api/tasks/{task.id}/', {'is_completed': True}, format='json')
        assert r.status_code == 403
        task.refresh_from_db()
        assert task.is_completed is False

    def test_submit_then_admin_verify(self, api, intern, admin, task):
        r = api(intern).post(f'/api/tasks/{task.id}/submit/')
        assert r.status_code == 200 and r.data['status'] == 'done_pending'
        assert api(intern).post(f'/api/tasks/{task.id}/verify/').status_code == 403
        r = api(admin).post(f'/api/tasks/{task.id}/verify/')
        assert r.status_code == 200 and r.data['is_completed'] is True

    def test_staff_cannot_see_others_tasks(self, api, employee, task):
        assert api(employee).get(f'/api/tasks/{task.id}/').status_code == 404

    def test_staff_cannot_modify_teams(self, api, admin, intern):
        team = api(admin).post('/api/teams/', {'name': 'Backend', 'member_ids': [intern.id]},
                               format='json').data
        assert api(intern).get('/api/teams/').status_code == 200
        assert api(intern).delete(f"/api/teams/{team['id']}/").status_code == 403
        assert api(intern).post(f"/api/teams/{team['id']}/add_member/",
                                {'user_id': intern.id}).status_code == 403

    def test_staff_cannot_change_own_department_or_status(self, api, intern):
        r = api(intern).patch('/api/auth/me/', {'department': 'Finance', 'status': 'inactive',
                                                 'phone': '9999999999'}, format='json')
        assert r.status_code == 200
        intern.staff_profile.refresh_from_db()
        assert intern.staff_profile.department == 'IT'
        assert intern.staff_profile.status == 'active'
        assert intern.staff_profile.phone == '9999999999'

    def test_staff_report_scoped_to_self(self, api, intern, employee):
        r = api(intern).get('/api/attendance/reports/', {'staff_id': employee.id})
        assert r.status_code == 200
        assert r.data['staff']['full_name'] == 'Intern1'


@pytest.mark.django_db
class TestQueryEfficiency:
    def test_staff_list_query_count_is_constant(self, api, admin, make_user, django_assert_max_num_queries):
        for i in range(15):
            make_user(f'staff{i}')
        with django_assert_max_num_queries(6):
            r = api(admin).get('/api/staff/')
        assert r.status_code == 200 and len(r.data) == 15

    def test_all_staff_report_query_count_is_constant(self, api, admin, make_user,
                                                      django_assert_max_num_queries):
        for i in range(15):
            make_user(f'staff{i}')
        with django_assert_max_num_queries(4):
            r = api(admin).get('/api/attendance/reports/all/')
        assert r.data['staff_count'] == 15


@pytest.mark.django_db
def test_openapi_schema_generates(api):
    r = api().get('/api/schema/')
    assert r.status_code == 200
    assert b'/api/attendance/check-in/' in r.content
