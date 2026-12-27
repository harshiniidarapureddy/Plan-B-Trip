"""Production-only Django settings. Set DJANGO_SECRET_KEY and DATABASE_URL first."""
import os
from pathlib import Path
from .settings import *  # noqa: F403
SECRET_KEY=os.environ.get("DJANGO_SECRET_KEY","")
if len(SECRET_KEY)<50:raise RuntimeError("Set DJANGO_SECRET_KEY to a unique random value of at least 50 characters.")
DEBUG=False
host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
ALLOWED_HOSTS=[x.strip() for x in os.environ.get("ALLOWED_HOSTS",host).split(",") if x.strip()]
if not ALLOWED_HOSTS:raise RuntimeError("Set ALLOWED_HOSTS to exact production hostnames.")
CSRF_TRUSTED_ORIGINS=[x.strip() for x in os.environ.get("CSRF_TRUSTED_ORIGINS","https://"+host if host else "").split(",") if x.strip()]
if not CSRF_TRUSTED_ORIGINS or any(not x.startswith("https://") for x in CSRF_TRUSTED_ORIGINS):raise RuntimeError("Set CSRF_TRUSTED_ORIGINS to HTTPS origins.")
DATABASE_URL=os.environ.get("DATABASE_URL","")
if not DATABASE_URL.startswith(("postgres://","postgresql://")):raise RuntimeError("Production requires a persistent PostgreSQL DATABASE_URL.")
try:import dj_database_url
except ImportError as exc:raise RuntimeError("Install release requirements before using production settings.") from exc
DATABASES={"default":dj_database_url.parse(DATABASE_URL,conn_max_age=600,ssl_require=True)}
MIDDLEWARE.insert(1,"whitenoise.middleware.WhiteNoiseMiddleware")
MIDDLEWARE.insert(2, "django.middleware.gzip.GZipMiddleware")
STATIC_ROOT=BASE_DIR/"staticfiles"
STORAGES={"default":{"BACKEND":"django.core.files.storage.FileSystemStorage"},"staticfiles":{"BACKEND":"whitenoise.storage.CompressedManifestStaticFilesStorage"}}
if os.getenv("SUPABASE_PROJECT_REF"):
    import re
    from botocore.config import Config

    project = os.environ["SUPABASE_PROJECT_REF"]
    if not re.fullmatch("[a-z0-9]+", project):
        raise RuntimeError("Invalid project reference")
    # Keep Django tables out of the Supabase public Data API.
    db = DATABASES["default"]
    from django.db.backends.signals import connection_created

    def select_schema(sender, connection, **kwargs):
        with connection.cursor() as cursor:
            cursor.execute("SET search_path TO planb")

    connection_created.connect(select_schema)
    db["CONN_MAX_AGE"] = 60
    db["CONN_HEALTH_CHECKS"] = True
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "endpoint_url": f"https://{project}.storage.supabase.co/storage/v1/s3",
            "region_name": os.environ["SUPABASE_REGION"],
            "access_key": os.environ["S3_ACCESS_KEY_ID"],
            "secret_key": os.environ["S3_SECRET_ACCESS_KEY"],
            "bucket_name": "planb-private",
            "file_overwrite": False,
            "default_acl": None,
            "querystring_auth": True,
            "max_memory_size": 2097152,
            "client_config": Config(
                signature_version="s3v4", s3={"addressing_style": "path"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        },
    }
elif os.getenv("RENDER"):
    raise RuntimeError("Configure private Supabase storage before deploying")
else:
    MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", "/var/lib/plan-b-trip/media")).resolve()
    if MEDIA_ROOT == BASE_DIR:
        raise RuntimeError("Use a private media directory outside the project")
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SECURE_HSTS_PRELOAD=True
SECURE_CONTENT_TYPE_NOSNIFF=True
X_FRAME_OPTIONS="DENY"
SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO","https")

WHITENOISE_MIMETYPES = {".webmanifest": "application/manifest+json"}
