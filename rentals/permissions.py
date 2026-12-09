from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from functools import wraps
from .models import Profile

def is_owner(user):
    return user.is_authenticated and user.is_active and not user.is_staff and Profile.objects.filter(user=user, role=Profile.Role.OWNER).exists()

def is_customer(user):
    return user.is_authenticated and user.is_active and not user.is_staff and not is_owner(user)

def role_required(predicate):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not predicate(request.user):
                raise PermissionDenied('Your account does not have access to this page.')
            return view(request, *args, **kwargs)
        return wrapped
    return decorator

owner_required = role_required(is_owner)
customer_required = role_required(is_customer)
