from .settings import *

DEBUG = False
ALLOWED_HOSTS = []
data = Path(os.environ["TRIP_DATA"])
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": data / "trips.sqlite3"}}
MEDIA_ROOT = data / "uploads"
STATIC_ROOT = data / "static"
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
MIDDLEWARE.insert(2, "django.middleware.gzip.GZipMiddleware")
WHITENOISE_MIMETYPES = {".webmanifest": "application/manifest+json"}
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
