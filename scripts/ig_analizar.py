"""Análisis puntual: publicaciones propias y de cuentas de referencia. No publica nada."""
import json, os, io, urllib.request, urllib.error
from PIL import Image

TOKEN = os.environ["IG_TOKEN"].strip()
IG = json.load(open("config.json"))["ig_user_id"]
V = "v25.0"
CAMPOS = "id,caption,media_type,media_product_type,like_count,comments_count,timestamp,permalink,media_url,thumbnail_url"
os.makedirs("analisis", exist_ok=True)

def get(url):
    with urllib.request.urlopen(f"{url}&access_token={TOKEN}", timeout=60) as r:
        return json.load(r)

def hoja(media, nombre):
    ims = []
    for m in media[:36]:
        u = m.get("thumbnail_url") or m.get("media_url")
        if not u: continue
        try:
            with urllib.request.urlopen(u, timeout=60) as r:
                im = Image.open(io.BytesIO(r.read())).convert("RGB")
            im.thumbnail((300, 375)); c = Image.new("RGB", (300, 375), "white"); c.paste(im, ((300-im.width)//2, (375-im.height)//2)); ims.append(c)
        except Exception as e:
            print("img error", e)
    if not ims: return
    cols = 6; filas = (len(ims)+cols-1)//cols
    s = Image.new("RGB", (300*cols, 375*filas), "white")
    for i, im in enumerate(ims): s.paste(im, ((i % cols)*300, (i//cols)*375))
    s.save(f"analisis/{nombre}.jpg", quality=80)

propias = get(f"https://graph.facebook.com/{V}/{IG}/media?fields={CAMPOS}&limit=50")["data"]
json.dump(propias, open("analisis/propias.json", "w"), ensure_ascii=False, indent=1)
hoja(propias, "propias")
print("propias", len(propias))

for u in ["lumia.concept", "esenzziaperfumes2", "blossom_fragancias"]:
    try:
        d = get(f"https://graph.facebook.com/{V}/{IG}?fields=business_discovery.username({u}){{followers_count,media_count,biography,media.limit(36){{{CAMPOS.replace('media_url,thumbnail_url','media_url')}}}}}")
        bd = d["business_discovery"]; media = bd.get("media", {}).get("data", [])
        json.dump(bd, open(f"analisis/{u}.json", "w"), ensure_ascii=False, indent=1)
        hoja(media, u)
        print(u, "OK", bd.get("followers_count"), len(media))
    except urllib.error.HTTPError as e:
        print(u, "ERROR", e.code, e.read().decode()[:300].replace(TOKEN, "***"))
