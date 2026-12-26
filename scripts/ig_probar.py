"""Prueba la conexión con Instagram sin publicar nada. No imprime el token."""
import json, os, urllib.request, urllib.error

TOKEN = os.environ["IG_TOKEN"].strip()
V = "v25.0"
PRUEBAS = {
    "instagram_me": f"https://graph.instagram.com/{V}/me?fields=user_id,username,account_type",
    "facebook_me": f"https://graph.facebook.com/{V}/me?fields=id,name",
    "facebook_cuentas": f"https://graph.facebook.com/{V}/me/accounts?fields=name,instagram_business_account{{id,username}}",
    "permisos": f"https://graph.facebook.com/{V}/me/permissions",
}
for nombre, url in PRUEBAS.items():
    try:
        with urllib.request.urlopen(url + f"&access_token={TOKEN}" if "?" in url else url + f"?access_token={TOKEN}", timeout=30) as r:
            print(nombre, "OK", json.dumps(json.load(r), ensure_ascii=False)[:600])
    except urllib.error.HTTPError as e:
        print(nombre, "ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))
