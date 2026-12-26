"""Publica en Instagram las piezas APROBADAS cuyo horario ya llegó.

Lee contenido/*/plan.json. Solo toca piezas con "estado": "aprobado" y fecha/hora (hora de Argentina)
ya cumplida, con hasta 2 días de atraso. Al publicar guarda "estado": "publicado", "ig_id" y "publicado_en".
Si algo falla guarda "estado": "error" y "error": "<detalle>" para revisarlo (no reintenta solo).

  python scripts/ig_publicar.py                 publica lo que corresponda
  python scripts/ig_publicar.py --probar <semana> <id>
        crea el contenedor de esa pieza y verifica que Instagram acepta las imágenes, SIN publicar
"""
import json, os, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
CONT = RAIZ / "contenido"
CFG = json.loads((RAIZ / "config.json").read_text())
IG = CFG["ig_user_id"]
BASE = CFG.get("pages_url", "https://maximilianocadus.github.io/vaho").rstrip("/")
TOKEN = os.environ.get("IG_TOKEN", "").strip()
API = "https://graph.facebook.com/v25.0"
AR = ZoneInfo("America/Argentina/Buenos_Aires")


def llamar(metodo, ruta, **params):
    params["access_token"] = TOKEN
    datos = urllib.parse.urlencode(params).encode()
    url = f"{API}/{ruta}"
    if metodo == "GET":
        req = urllib.request.Request(f"{url}?{datos.decode()}")
    else:
        req = urllib.request.Request(url, data=datos, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode()[:400].replace(TOKEN, "***")
        raise RuntimeError(f"{e.code} {cuerpo}") from None


def esperar(contenedor):
    for _ in range(30):
        st = llamar("GET", contenedor, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram rechazó el contenedor: {st}")
        time.sleep(5)
    raise RuntimeError("El contenedor no terminó de procesarse a tiempo")


def url_imagen(semana, nombre):
    u = f"{BASE}/contenido/{semana}/render/{nombre}"
    try:
        with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30) as r:
            if r.status != 200:
                raise RuntimeError
    except Exception:
        raise RuntimeError(f"La imagen todavía no está en la web: {u}")
    return u


def contenedor(pieza, semana):
    imgs = [url_imagen(semana, f"{pieza['id']}-{n}.jpg") for n in range(1, len(pieza["placas"]) + 1)]
    tipo = pieza["tipo"]
    if tipo == "historia":
        c = llamar("POST", f"{IG}/media", image_url=imgs[0], media_type="STORIES")["id"]
    elif len(imgs) == 1:
        c = llamar("POST", f"{IG}/media", image_url=imgs[0], caption=pieza.get("caption", ""))["id"]
    else:
        hijos = []
        for u in imgs[:10]:
            h = llamar("POST", f"{IG}/media", image_url=u, is_carousel_item="true")["id"]
            esperar(h); hijos.append(h)
        c = llamar("POST", f"{IG}/media", media_type="CAROUSEL", children=",".join(hijos), caption=pieza.get("caption", ""))["id"]
    esperar(c)
    return c


def vence(pieza):
    return datetime.fromisoformat(f"{pieza['fecha']}T{pieza['hora']}").replace(tzinfo=AR)


def main():
    if not TOKEN:
        sys.exit("Falta IG_TOKEN")
    if len(sys.argv) == 4 and sys.argv[1] == "--probar":
        semana, pid = sys.argv[2], sys.argv[3]
        plan = json.loads((CONT / semana / "plan.json").read_text())
        pieza = next(p for p in plan["piezas"] if p["id"] == pid)
        c = contenedor(pieza, semana)
        print(f"PRUEBA OK: Instagram aceptó la pieza {pid} (contenedor {c}). No se publicó nada.")
        return
    ahora = datetime.now(AR)
    publicadas = 0
    for f in sorted(CONT.glob("*/plan.json")):
        plan = json.loads(f.read_text())
        cambio = False
        for p in sorted(plan["piezas"], key=vence):
            if p.get("estado") != "aprobado":
                continue
            v = vence(p)
            if v > ahora:
                continue
            if ahora - v > timedelta(days=2):
                p["estado"] = "error"; p["error"] = "Se pasó el horario por más de 2 días; reprogramar."
                cambio = True; continue
            try:
                c = contenedor(p, f.parent.name)
                r = llamar("POST", f"{IG}/media_publish", creation_id=c)
                p["estado"] = "publicado"; p["ig_id"] = r["id"]; p["publicado_en"] = datetime.now(AR).isoformat(timespec="minutes")
                p.pop("error", None); publicadas += 1
                print(f"Publicado {f.parent.name}/{p['id']} ({p['tipo']})")
            except RuntimeError as e:
                if "todavía no está en la web" in str(e):
                    print(f"Espero a la web para {p['id']}: {e}")
                    continue
                p["estado"] = "error"; p["error"] = str(e)[:300]
                print(f"ERROR en {p['id']}: {e}")
            cambio = True
        if cambio:
            f.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    print(f"Listo: {publicadas} publicaciones.")


if __name__ == "__main__":
    main()
