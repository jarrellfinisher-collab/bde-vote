from django.conf import settings


class EnTetesSecuriteMiddleware:
    """CSP stricte (aucun script/style inline), pas de cache pour les pages connectées."""

    CSP = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        reponse = self.get_response(request)
        if not request.path.startswith("/" + settings.ADMIN_URL):
            reponse.headers.setdefault("Content-Security-Policy", self.CSP)
        if settings.BDE_DEMO:
            reponse.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"  # démo : ne pas référencer
        reponse.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.user.is_authenticated:
            reponse.headers["Cache-Control"] = "no-store, private"
        return reponse
