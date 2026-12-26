"""Prueba la conexión con Instagram sin publicar nada. No imprime el token."""
import json, os, urllib.request, urllib.error

TOKEN = os.environ["IG_TOKEN"].strip()
V = "v25.0"
PRUEBAS = {
    "me_businesses": f"https://graph.facebook.com/{V}/me/businesses?fields=id,name",
    "me_ig_accounts": f"https://graph.facebook.com/{V}/me/instagram_accounts?fields=id,username",
    "me_ig_field": f"https://graph.facebook.com/{V}/me?fields=instagram_accounts{{id,username}}",
    "me_assigned": f"https://graph.facebook.com/{V}/me/assigned_business_asset_groups",
}
for nombre, url in PRUEBAS.items():
    try:
        with urllib.request.urlopen(url + f"&access_token={TOKEN}" if "?" in url else url + f"?access_token={TOKEN}", timeout=30) as r:
            print(nombre, "OK", json.dumps(json.load(r), ensure_ascii=False)[:600])
    except urllib.error.HTTPError as e:
        print(nombre, "ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))

# Si aparece el portafolio, listar sus cuentas de Instagram
try:
    with urllib.request.urlopen(f"https://graph.facebook.com/{V}/me/businesses?fields=id&access_token={TOKEN}", timeout=30) as r:
        for b in json.load(r).get("data", []):
            for ruta in ("instagram_accounts", "owned_instagram_accounts", "instagram_business_accounts"):
                try:
                    with urllib.request.urlopen(f"https://graph.facebook.com/{V}/{b['id']}/{ruta}?fields=id,username&access_token={TOKEN}", timeout=30) as r2:
                        print("negocio", ruta, "OK", json.dumps(json.load(r2))[:400])
                except urllib.error.HTTPError as e:
                    print("negocio", ruta, "ERROR", e.code, e.read().decode()[:200].replace(TOKEN, "***"))
except Exception as e:
    print("negocio ERROR", e)
