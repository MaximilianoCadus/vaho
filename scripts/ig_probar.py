"""Prueba la conexión con Instagram sin publicar nada. No imprime el token."""
import json, os, urllib.request, urllib.error

TOKEN = os.environ["IG_TOKEN"].strip()
V = "v25.0"
PRUEBAS = {}
try:
    with urllib.request.urlopen(f"https://graph.facebook.com/{V}/debug_token?input_token={TOKEN}&access_token={TOKEN}", timeout=30) as r:
        d = json.load(r)["data"]
    print("token OK tipo", d.get("type"), "vence", d.get("expires_at"))
    ids = set()
    for g in d.get("granular_scopes", []):
        print("alcance OK", g.get("scope"), g.get("target_ids"))
        ids.update(g.get("target_ids") or [])
    for i in ids:
        try:
            with urllib.request.urlopen(f"https://graph.facebook.com/{V}/{i}?fields=id,username,followers_count,media_count&access_token={TOKEN}", timeout=30) as r:
                print("cuenta OK", json.dumps(json.load(r), ensure_ascii=False))
        except urllib.error.HTTPError as e:
            print("cuenta ERROR", i, e.code, e.read().decode()[:200])
except urllib.error.HTTPError as e:
    print("debug ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))
for nombre, url in PRUEBAS.items():
    try:
        with urllib.request.urlopen(url + f"&access_token={TOKEN}" if "?" in url else url + f"?access_token={TOKEN}", timeout=30) as r:
            print(nombre, "OK", json.dumps(json.load(r), ensure_ascii=False)[:600])
    except urllib.error.HTTPError as e:
        print(nombre, "ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))

