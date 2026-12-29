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

# Tipo de token y permiso de métricas (sin mostrar el token)
def get(url):
    try:
        with urllib.request.urlopen(f"{url}&access_token={TOKEN}", timeout=30) as r:
            return "OK", json.load(r)
    except urllib.error.HTTPError as e:
        return "ERROR", e.read().decode()[:300].replace(TOKEN, "***")

est, d = get(f"https://graph.facebook.com/{V}/me?fields=id,name")
print("token", est, json.dumps(d, ensure_ascii=False)[:300])
est, d = get(f"https://graph.facebook.com/{V}/me/permissions?limit=50")
print("permisos", est, json.dumps(d, ensure_ascii=False)[:700])
est, d = get(f"https://graph.facebook.com/{V}/{IG}/media?fields=id,media_type,timestamp&limit=1")
print("ultimo_post", est, json.dumps(d, ensure_ascii=False)[:300])
if est == "OK" and d.get("data"):
    mid = d["data"][0]["id"]
    est, d = get(f"https://graph.facebook.com/{V}/{mid}/insights?metric=reach,saved,shares,total_interactions,views")
    print("metricas_post", est, json.dumps(d, ensure_ascii=False)[:400])
est, d = get(f"https://graph.facebook.com/{V}/{IG}/stories?fields=id,timestamp")
print("historias", est, json.dumps(d, ensure_ascii=False)[:300])
