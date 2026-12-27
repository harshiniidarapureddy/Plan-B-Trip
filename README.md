# Plan B Trip

## Share a temporary public preview from Windows

Install Cloudflare cloudflared and Python dependencies with `python -m pip install -r requirements.txt waitress`. Run `python share_trip.py` in the VS Code terminal. Open the HTTPS address printed beside **Public website**. Press Ctrl+C in that terminal to stop sharing.

Anyone with the link can access the preview while the laptop and tunnel are running. The address changes on restart. Accounts and uploads stay on this PC under `%LOCALAPPDATA%/PlanBTrip/preview`, separate from any hosted service. Use test data only.

Plan B Trip is a Django 5.2 travel discovery and community app. It includes the India place catalogue, responsive templates, private-by-default social features, local media moderation hooks, and an installable PWA shell.

## Run locally (Windows PowerShell)

From this folder:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python add_places.py --dry-run
python add_places.py
python setup_local_moderation.py
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

The catalog import is the only command above that inserts destination rows; the dry run only validates. A fresh database is used in this release folder. For an existing database, back it up and review the dry run before importing. The moderation setup downloads pinned/public model files to the ignored `models/moderation` folder; those large binary files are not in this source repository. The app never sends user post text or media to a remote moderation service. If local inference is unavailable, new content remains private to its owner with a clear pending message.

## Install on a device

Open `http://127.0.0.1:8000/` locally, or the HTTPS production site. Android and desktop browsers can offer **Install app**. On iPhone/iPad, open in Safari, tap Share, then **Add to Home Screen**. `/install/` contains the same instructions. The service worker only caches the generic static PWA shell. It never stores account pages, place cards, media, or location.

## Production readiness

Set `DJANGO_SETTINGS_MODULE=config.settings_production`, a random `DJANGO_SECRET_KEY` of at least 50 characters, exact `ALLOWED_HOSTS`, HTTPS `CSRF_TRUSTED_ORIGINS`, a persistent PostgreSQL `DATABASE_URL`, and a persistent private `MEDIA_ROOT` mount. Run migrations and `collectstatic`, then serve through an HTTPS reverse proxy. Do not expose the development server or SQLite as a public service. `Procfile` is a generic Gunicorn start command, not a deployment. No hosting provider is configured by this package.

## Data and privacy

- `IndiaPlaces.csv` contains the 4,587-entry catalog and its credited source fields. GeoNames requests credit and attribution: see [ATTRIBUTION.md](ATTRIBUTION.md).
- `db.sqlite3`, uploaded media, user profiles, credentials, secret keys, backups, virtual environments, local AI models, and logs are excluded from the repository archive.
- Existing views serve user media through permission checks. Do not add a public media route.
- Public posts still depend on the existing staff review flow. Moderation is a local safety screen; it is not a guarantee that content is accurate or appropriate.

## Checks

```powershell
python manage.py check
python manage.py test
```

Run these in a disposable development copy before changing production data.


## Free Render web service and Supabase

Use a dedicated Supabase Free project. Create a **private** bucket named `planb-private` with no public policies. Keep the planb schema outside the exposed Data API schemas. Use the session pooler (port 5432) with the password URL-encoded. Transaction pooling does not support the session search path. Create server-only S3 credentials for this project. Never include them in Git or client code.

Create a Render Blueprint from this repo. Check the plan is Free. Enter the session pooler URI as DATABASE_URL, the project reference and region, and the two Storage S3 keys in the Render secret fields. Django uses the assigned Render hostname. Startup creates the planb schema, migrates tables and imports missing catalog rows. No local accounts or uploads are copied.

Check the home page, /install/, signup, save, and a private upload after a restart. Confirm a different account cannot access it. Back up both the database and storage independently. Free services can sleep or pause. Local AI weights are excluded, so content requiring unavailable review must stay private.
