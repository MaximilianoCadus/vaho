"""Prueba la conexión con Instagram sin publicar nada. No imprime el token."""
import json, os, urllib.request, urllib.error

TOKEN = os.environ["IG_TOKEN"].strip()
IG = json.load(open("config.json"))["ig_user_id"]
V = "v25.0"
for nombre, url in {
    "cuenta": f"https://graph.facebook.com/{V}/{IG}?fields=id,username,followers_count,media_count",
    "cupo": f"https://graph.facebook.com/{V}/{IG}/content_publishing_limit?fields=quota_usage,config",
}.items():
    try:
        with urllib.request.urlopen(f"{url}&access_token={TOKEN}", timeout=30) as r:
            print(nombre, "OK", json.dumps(json.load(r), ensure_ascii=False))
    except urllib.error.HTTPError as e:
        print(nombre, "ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))

# Tipo de token, vencimiento y permisos (sin mostrar el token)
from datetime import datetime, timezone
try:
    with urllib.request.urlopen(f"https://graph.facebook.com/{V}/debug_token?input_token={TOKEN}&access_token={TOKEN}", timeout=30) as r:
        d = json.load(r)["data"]
    fecha = lambda t: "nunca" if not t else datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print("token OK", json.dumps({"tipo": d.get("type"), "valido": d.get("is_valid"), "app_id": d.get("app_id"),
          "vence": fecha(d.get("expires_at")), "acceso_a_datos_vence": fecha(d.get("data_access_expires_at")),
          "permisos": d.get("scopes")}, ensure_ascii=False))
except urllib.error.HTTPError as e:
    print("token ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))
