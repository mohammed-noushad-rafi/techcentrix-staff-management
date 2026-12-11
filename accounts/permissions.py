from rest_framework import permissions


class IsAdmin(permissions.BasePermission):
    """Only users with role='admin'."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'admin')


class IsAdminOrReadOnly(permissions.BasePermission):
    """Any authenticated user may read (their queryset is already scoped); only admins may write."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.method in permissions.SAFE_METHODS or request.user.role == 'admin'
