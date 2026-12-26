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
