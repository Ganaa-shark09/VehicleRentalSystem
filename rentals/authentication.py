from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

class EmailOrUsernameBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if username and '@' in username:
            matches = list(get_user_model().objects.filter(email__iexact=username.strip()).values_list('username', flat=True)[:2])
            if len(matches) > 1:
                return None
            if matches:
                username = matches[0]
        return super().authenticate(request, username=username, password=password, **kwargs)
