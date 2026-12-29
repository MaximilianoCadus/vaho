"""Guarda en cada plan.json las métricas de Instagram de las piezas ya publicadas.

Corre en el workflow "Publicar en Instagram" (cada 15 minutos), pero solo llama a la API cuando toca:
- Historias: cada hora mientras están vivas (Instagram borra sus métricas a las 24 h).
- Posteos: cada 6 horas durante los primeros 7 días; después una última lectura y quedan fijas.

Escribe en la pieza "metricas" ({métrica: valor}) y "metricas_en" (hora de Argentina).
Necesita que el token tenga el permiso instagram_manage_insights; si no lo tiene, avisa y no toca nada.

  python scripts/ig_metricas.py
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
CONT = RAIZ / "contenido"
TOKEN = os.environ.get("IG_TOKEN", "").strip()
API = "https://graph.facebook.com/v25.0"
AR = ZoneInfo("America/Argentina/Buenos_Aires")

METRICAS = {
    "historia": ["views", "reach", "replies", "shares", "total_interactions", "follows", "profile_visits"],
    "post": ["views", "reach", "saved", "shares", "likes", "comments", "total_interactions", "follows", "profile_visits"],
}


class SinPermiso(Exception):
    pass


def insights(media_id, metricas):
    q = urllib.parse.urlencode({"metric": ",".join(metricas), "access_token": TOKEN})
    try:
        with urllib.request.urlopen(f"{API}/{media_id}/insights?{q}", timeout=60) as r:
            datos = json.load(r)["data"]
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode()[:300].replace(TOKEN, "***")
        if '"code":10' in cuerpo or "permission" in cuerpo.lower():
            raise SinPermiso(cuerpo)
        if len(metricas) > 1:  # alguna métrica no aplica a esta pieza: pruebo de a una
            res = {}
            for m in metricas:
                try:
                    res.update(insights(media_id, [m]))
                except RuntimeError:
                    pass
            return res
        raise RuntimeError(f"{e.code} {cuerpo}") from None
    return {d["name"]: (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value")) for d in datos}


def toca(p, ahora):
    publicada = datetime.fromisoformat(p["publicado_en"])
    edad = ahora - publicada
    ultima = datetime.fromisoformat(p["metricas_en"]) if p.get("metricas_en") else None
    if p.get("metricas_finales"):
        return False
    if p["tipo"] == "historia":
        if edad >= timedelta(hours=24):
            return False
        return ultima is None or ahora - ultima >= timedelta(hours=1)
    if edad >= timedelta(days=7):
        return True  # última lectura
    return ultima is None or ahora - ultima >= timedelta(hours=6)


def main():
    if not TOKEN:
        sys.exit("Falta IG_TOKEN")
    ahora = datetime.now(AR)
    leidas = 0
    for f in sorted(CONT.glob("*/plan.json")):
        plan = json.loads(f.read_text())
        cambio = False
        for p in plan["piezas"]:
            if p.get("estado") != "publicado" or not p.get("ig_id") or not p.get("publicado_en") or not toca(p, ahora):
                continue
            tipo = "historia" if p["tipo"] == "historia" else "post"
            try:
                m = insights(p["ig_id"], METRICAS[tipo])
            except SinPermiso:
                print("El token no tiene permiso de métricas (instagram_manage_insights): no se leyó nada.")
                return
            except RuntimeError as e:
                print(f"No pude leer métricas de {f.parent.name}/{p['id']}: {e}")
                continue
            p["metricas"] = m
            p["metricas_en"] = ahora.isoformat(timespec="minutes")
            if tipo == "post" and ahora - datetime.fromisoformat(p["publicado_en"]) >= timedelta(days=7):
                p["metricas_finales"] = True
            cambio = True; leidas += 1
            print(f"Métricas {f.parent.name}/{p['id']}: {m}")
        if cambio:
            f.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    print(f"Listo: métricas de {leidas} piezas.")


if __name__ == "__main__":
    main()
