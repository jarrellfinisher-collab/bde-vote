"""Configuration du projet BDE-Vote (Django 5.2)."""
import os
import sys
from pathlib import Path

from django.contrib.messages import constants as messages
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _charger_env():
    """Charge un fichier .env simple (CLE=valeur) sans dépendance externe."""
    fichier = BASE_DIR / ".env"
    if not fichier.exists():
        return
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip().strip('"').strip("'"))


_charger_env()


def env_bool(nom, defaut=False):
    return os.environ.get(nom, str(defaut)).strip().lower() in ("1", "true", "yes", "oui", "on")


def env_liste(nom, defaut=""):
    return [v.strip() for v in os.environ.get(nom, defaut).split(",") if v.strip()]


TESTING = "test" in sys.argv
DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or TESTING:
        SECRET_KEY = "cle-de-developpement-NON-SECURISEE-" + "x" * 30
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY est obligatoire quand DJANGO_DEBUG est désactivé.")

ALLOWED_HOSTS = env_liste("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_liste("DJANGO_CSRF_TRUSTED_ORIGINS")
_hote_render = os.environ.get("RENDER_EXTERNAL_HOSTNAME")  # fourni automatiquement par Render
if _hote_render:
    ALLOWED_HOSTS.append(_hote_render)
    CSRF_TRUSTED_ORIGINS.append("https://" + _hote_render)

# Site de DÉMONSTRATION : autorise demo_data / simuler_vote hors mode debug et affiche un bandeau d'avertissement.
# Les comptes de démonstration ont un mot de passe public : ne JAMAIS activer pour une vraie élection.
BDE_DEMO = env_bool("BDE_DEMO", False)
BDE_NOM = os.environ.get("BDE_NOM", "Bureau des Étudiants")
BDE_ETABLISSEMENT = os.environ.get("BDE_ETABLISSEMENT", "Dakar Institute of Technology")
BDE_VERSION = os.environ.get("BDE_VERSION", "2")  # incrémenter force la mise à jour du service worker
ADMIN_URL = os.environ.get("DJANGO_ADMIN_URL", "gestion-django/").strip("/") + "/"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "comptes",
    "elections",
    "campagnes",
    "vote",
    "resultats",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "comptes.middleware.DoubleAuthentificationAdminMiddleware",
    "comptes.middleware.ChangementMdpObligatoireMiddleware",
    "bde_vote.middleware.EnTetesSecuriteMiddleware",
]

ROOT_URLCONF = "bde_vote.urls"
WSGI_APPLICATION = "bde_vote.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "bde_vote.context.bandeau_election",
                "bde_vote.context.branding",
            ],
        },
    },
]

# --- Base de données : PostgreSQL (défaut) ou MySQL. SQLite : tests rapides uniquement.
DB_ENGINE = os.environ.get("DB_ENGINE", "postgresql").lower()
if os.environ.get("DATABASE_URL"):  # hébergeurs (Render, Neon...) : une seule variable
    from .dburl import parse_database_url
    DATABASES = {"default": {**parse_database_url(os.environ["DATABASE_URL"]),
                             "CONN_MAX_AGE": 60, "CONN_HEALTH_CHECKS": True, "ATOMIC_REQUESTS": False}}
elif DB_ENGINE == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
elif DB_ENGINE in ("postgresql", "mysql"):
    DATABASES = {
        "default": {
            "ENGINE": f"django.db.backends.{DB_ENGINE}",
            "NAME": os.environ.get("DB_NAME", "bde_vote"),
            "USER": os.environ.get("DB_USER", "bde_vote"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432" if DB_ENGINE == "postgresql" else "3306"),
            "CONN_MAX_AGE": 60,
            "ATOMIC_REQUESTS": False,
        }
    }
    if DB_ENGINE == "mysql":
        DATABASES["default"]["OPTIONS"] = {"charset": "utf8mb4"}
else:
    raise ImproperlyConfigured("DB_ENGINE doit valoir postgresql, mysql ou sqlite.")

# --- Authentification
if TESTING:  # hachage rapide pour la suite de tests uniquement
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
AUTH_USER_MODEL = "comptes.Utilisateur"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "comptes:connexion"
LOGIN_REDIRECT_URL = "accueil"
LOGOUT_REDIRECT_URL = "comptes:connexion"
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 3  # lien d'activation valable 3 jours

# --- Internationalisation
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Dakar"
USE_I18N = True
USE_TZ = True

# --- Fichiers
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Les fichiers téléversés sont privés : ils ne sont servis que par des vues contrôlées.
MEDIA_ROOT = BASE_DIR / "media"
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Sécurité
HTTPS = env_bool("DJANGO_HTTPS", not DEBUG and not TESTING)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 2
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = HTTPS
SECURE_REDIRECT_EXEMPT = [r"^hors-ligne/$"]  # contrôle de santé de l'hébergeur
SECURE_HSTS_SECONDS = 31536000 if HTTPS else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = HTTPS
SECURE_HSTS_PRELOAD = HTTPS
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
if env_bool("DJANGO_BEHIND_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Nombre de proxys inverses de confiance devant l'application (0 = aucun : X-Forwarded-For est ignoré).
# Avec N > 0, l'IP cliente est la N-ième adresse en partant de la droite de X-Forwarded-For (non falsifiable).
TRUSTED_PROXIES = int(os.environ.get("DJANGO_TRUSTED_PROXIES", "0"))

# Double authentification (TOTP) obligatoire pour le rôle administrateur.
BDE_2FA_ADMIN = env_bool("BDE_2FA_ADMIN", not TESTING)

# Cache partagé (compteurs anti force brute, limitation des e-mails) : Redis si REDIS_URL est défini
# (obligatoire dès qu'il y a plusieurs processus), sinon mémoire locale (développement).
if os.environ.get("REDIS_URL"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": os.environ["REDIS_URL"]}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- E-mail
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "BDE-Vote <no-reply@example.com>")

MESSAGE_TAGS = {messages.ERROR: "danger"}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    # Secret du vote : aucune requête de vote (/vote/...) n'est écrite dans les journaux applicatifs.
    "filters": {"pas_de_votes": {"()": "bde_vote.logging_filters.ExclureRequetesDeVote"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "filters": ["pas_de_votes"]}},
    "loggers": {"django.server": {"handlers": ["console"], "level": "INFO", "propagate": False}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
