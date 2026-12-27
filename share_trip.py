"""Standalone public preview. Never expose the development server or its database."""
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

from waitress import create_server

root = Path(__file__).resolve().parent
os.chdir(root)
private = Path(os.environ["LOCALAPPDATA"]) / "PlanBTrip" / "preview"
private.mkdir(parents=True, exist_ok=True)
key = private / "secret"
if not key.exists():
    key.write_text(secrets.token_urlsafe(64))
os.environ.update(DJANGO_SETTINGS_MODULE="config.settings_preview", DJANGO_SECRET_KEY=key.read_text(), TRIP_DATA=str(private))
for args in (["manage.py","migrate","--noinput"], ["add_places.py"], ["manage.py","collectstatic","--noinput","-v","0"]):
    subprocess.run([sys.executable,*args],check=True)

from config.wsgi import application
from django.conf import settings

def secure(environ, start_response):
    environ["wsgi.url_scheme"] = "https"
    if environ.get("PATH_INFO","").startswith("/admin"):
        start_response("404 Not Found", [])
        return [b"Not found"]
    return application(environ, start_response)

server = create_server(secure, host="127.0.0.1", port=0, max_request_body_size=32000000)
with subprocess.Popen(["cloudflared","tunnel","--protocol","http2","--url","http://127.0.0.1:"+str(server.effective_port)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace") as tunnel:
    try:
        for line in tunnel.stdout:
            match = re.search(r"https://([a-z0-9-]+\.trycloudflare\.com)",line)
            if match:
                settings.ALLOWED_HOSTS.append(match[1])
                (root / ".vscode").mkdir(exist_ok=True)
                (root / ".vscode" / "preview.md").write_text(
                    "# Plan B Trip temporary link\n\n" + match[0] + "/\n", encoding="utf8")
                print("Public website",match[0],flush=True)
                import threading
                threading.Thread(target=server.run,daemon=True).start()
                break
            print(line.strip(),flush=True)
        for line in tunnel.stdout:
            print(line.strip(),flush=True)
    finally:
        tunnel.terminate()
        server.close()
