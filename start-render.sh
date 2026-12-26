set -eu
python manage.py shell -c "from django.db import connection; connection.cursor().execute('CREATE SCHEMA IF NOT EXISTS planb')"
python manage.py migrate --noinput
python add_places.py
exec gunicorn config.wsgi:application --bind "0.0.0.0:$PORT" --workers 1 --threads 2 --timeout 120
