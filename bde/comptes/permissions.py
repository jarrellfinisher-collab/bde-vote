from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import Role


def role_requis(*roles):
    """Exige une connexion ET l'un des rôles indiqués (sinon 403)."""

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return login_required(enveloppe)

    return decorateur


admin_requis = role_requis(Role.ADMIN)
