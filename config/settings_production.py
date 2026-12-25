"""Production-only Django settings. Set DJANGO_SECRET_KEY and DATABASE_URL first."""
import os
from pathlib import Path
from .settings import *  # noqa: F403
SECRET_KEY=os.environ.get("DJANGO_SECRET_KEY","")
if len(SECRET_KEY)<50:raise RuntimeError("Set DJANGO_SECRET_KEY to a unique random value of at least 50 characters.")
DEBUG=False
ALLOWED_HOSTS=[x.strip() for x in os.environ.get("ALLOWED_HOSTS","").split(",") if x.strip()]
if not ALLOWED_HOSTS:raise RuntimeError("Set ALLOWED_HOSTS to exact production hostnames.")
CSRF_TRUSTED_ORIGINS=[x.strip() for x in os.environ.get("CSRF_TRUSTED_ORIGINS","").split(",") if x.strip()]
if not CSRF_TRUSTED_ORIGINS or any(not x.startswith("https://") for x in CSRF_TRUSTED_ORIGINS):raise RuntimeError("Set CSRF_TRUSTED_ORIGINS to HTTPS origins.")
DATABASE_URL=os.environ.get("DATABASE_URL","")
if not DATABASE_URL.startswith(("postgres://","postgresql://")):raise RuntimeError("Production requires a persistent PostgreSQL DATABASE_URL.")
try:import dj_database_url
except ImportError as exc:raise RuntimeError("Install release requirements before using production settings.") from exc
DATABASES={"default":dj_database_url.parse(DATABASE_URL,conn_max_age=600,ssl_require=True)}
MIDDLEWARE.insert(1,"whitenoise.middleware.WhiteNoiseMiddleware")
STATIC_ROOT=BASE_DIR/"staticfiles"
STORAGES={"default":{"BACKEND":"django.core.files.storage.FileSystemStorage"},"staticfiles":{"BACKEND":"whitenoise.storage.CompressedManifestStaticFilesStorage"}}
MEDIA_ROOT=Path(os.environ.get("MEDIA_ROOT","/var/lib/plan-b-trip/media")).resolve()
if not MEDIA_ROOT.is_absolute() or MEDIA_ROOT==BASE_DIR:raise RuntimeError("MEDIA_ROOT must be a persistent private writable mount outside code.")
MEDIA_ROOT.mkdir(parents=True,exist_ok=True)
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SECURE_HSTS_PRELOAD=True
SECURE_CONTENT_TYPE_NOSNIFF=True
X_FRAME_OPTIONS="DENY"
SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO","https")
