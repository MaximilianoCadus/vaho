"""Genera las imágenes de Instagram de cada semana a partir de contenido/<semana>/plan.json.

Uso: python scripts/contenido.py            (todas las semanas con cambios)
     python scripts/contenido.py 2026-12-28 (una semana)

Cada pieza del plan tiene una o más "placas"; cada placa usa una plantilla de PLANTILLAS.
Las imágenes salen en contenido/<semana>/render/ y la vista previa en contenido/<semana>/index.html.
"""
import hashlib, html, io, json, sys
from datetime import date
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
CONT = RAIZ / "contenido"
PLANT = CONT / "plantillas"
VERSION = "5"  # subir si cambia el diseño de las plantillas, para regenerar todo

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def e(t):
    return html.escape(str(t or "")).replace("\n", "<br>")


def uri(p: Path) -> str:
    return p.resolve().as_uri()


class Ctx:
    def __init__(self, semana_dir: Path):
        self.dir = semana_dir

    def foto(self, nombre):
        p = (self.dir / nombre)
        if not p.exists():
            raise FileNotFoundError(f"No existe la foto {p}")
        return uri(p)

    def frasco(self, slug):
        p = RAIZ / "fotos" / "hd" / f"{slug}.webp"  # la grande, si ya está
        if not p.exists():
            p = RAIZ / "fotos" / f"{slug}.webp"
        if not p.exists():
            raise FileNotFoundError(f"No hay foto de catálogo para '{slug}' (fotos/{slug}.webp)")
        return uri(p)

    def logo(self, oscuro=False):
        return uri(PLANT / ("vaho-logo-hueso.svg" if oscuro else "vaho-logo-cafe.svg"))


# ---------- Plantillas ----------
# Cada una devuelve (clases, html interno). Formato: "post" 1080x1350 o "historia" 1080x1920.

def post_producto(p, c):
    foco = p.get("foco", "50% 55%")
    return "post claro", f"""
<img src="{c.foto(p['foto'])}" alt="" style="position:absolute;left:0;top:0;width:1080px;height:1000px;object-fit:cover;object-position:{foco}">
<img class="logo" src="{c.logo(p.get('logo_claro', False))}" alt="" style="position:absolute;left:64px;top:60px">
<div style="position:absolute;left:0;right:0;bottom:0;height:350px;padding:54px 64px 56px;display:flex;flex-direction:column;justify-content:space-between;background:var(--hueso)">
  <div style="display:flex;flex-direction:column;gap:14px">
    <p class="marca">{e(p.get('marca'))}</p>
    <h2 class="titulo" style="font-size:{p.get('tamano', 72)}px;letter-spacing:0.2em;line-height:1">{e(p['nombre'])}</h2>
    <p class="notas">{e(p.get('notas'))}</p>
  </div>
  <div style="display:flex;justify-content:space-between;align-items:flex-end;border-top:1px solid var(--linea);padding-top:22px">
    <p style="margin:0;font-size:26px">{e(p.get('pie', 'Tu firma invisible.'))}</p>
    <p class="pie">{e(p.get('pie_der', ''))}</p>
  </div>
</div>"""


def post_frase(p, c):
    return "post oscuro", f"""
<div style="display:grid;grid-template-columns:1fr 1fr;height:100%">
  <img src="{c.foto(p['foto'])}" alt="" style="width:540px;height:1350px;object-fit:cover;object-position:{p.get('foco', '50% 50%')}">
  <div style="padding:80px 64px 72px;display:flex;flex-direction:column;justify-content:space-between">
    <img class="logo" src="{c.logo(True)}" alt="" style="width:140px">
    <div style="display:flex;flex-direction:column;gap:36px">
      <div class="raya"></div>
      <h2 class="titulo" style="font-size:{p.get('tamano', 60)}px;letter-spacing:0.18em;line-height:1.25">{e(p['titulo'])}</h2>
      <p class="texto">{e(p.get('texto'))}</p>
    </div>
    <p class="pie">{e(p.get('pie', 'Decants · Rosario'))}</p>
  </div>
</div>"""


def placa(p, c):
    oscuro = p.get("fondo") == "oscuro"
    frascos = "".join(f'<img src="{c.frasco(s)}" alt="">' for s in p.get("frascos", []))
    medio = f'<div class="frascos" style="gap:40px;height:520px">{frascos}</div>' if frascos else '<div></div>'
    deslizar = ""
    if p.get("deslizar"):
        col = "#F2F0EB" if oscuro else "#3E3C38"
        deslizar = f"""<p class="pie" style="color:inherit">Deslizá</p>
      <svg width="56" height="16" viewBox="0 0 56 16" aria-hidden="true"><path d="M0 8h54M46 1l8 7-8 7" fill="none" stroke="{col}" stroke-width="1.5"/></svg>"""
    return f"post {'oscuro' if oscuro else 'claro'}", f"""
<div style="height:100%;padding:80px 80px 72px;display:flex;flex-direction:column;justify-content:space-between">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <p class="pie">{e(p.get('etiqueta'))}</p>
    <p class="pie" style="letter-spacing:0.2em">{e(p.get('contador'))}</p>
  </div>
  {medio}
  <div style="display:flex;flex-direction:column;gap:28px">
    <h2 class="titulo" style="font-size:{p.get('tamano', 80)}px">{e(p['titulo'])}</h2>
    <p class="texto" style="font-size:32px;max-width:860px">{e(p.get('texto'))}</p>
    <div style="display:flex;align-items:center;gap:16px;border-top:1px solid {'#5A5751' if oscuro else 'var(--linea)'};padding-top:26px;min-height:60px">
      {deslizar}
      <img class="logo" src="{c.logo(oscuro)}" alt="" style="margin-left:auto;width:120px">
    </div>
  </div>
</div>"""


def post_seleccion(p, c):
    oscuro = p.get("fondo", "oscuro") == "oscuro"
    fr = p.get("frascos", [])
    imgs = ""
    for i, s in enumerate(fr):
        alto = 560 if (len(fr) % 2 == 1 and i == len(fr) // 2) else 440
        imgs += f'<img src="{c.frasco(s)}" alt="" style="position:relative;height:{alto}px">'
    circulo = '<div style="position:absolute;left:50%;top:20px;width:520px;height:520px;margin-left:-260px;border-radius:50%;background:var(--terracota);opacity:.9"></div>' if p.get("circulo", True) else ""
    return f"post {'oscuro' if oscuro else 'claro'}", f"""
<div style="height:100%;padding:80px 80px 72px;display:flex;flex-direction:column;justify-content:space-between">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <img class="logo" src="{c.logo(oscuro)}" alt="" style="width:140px">
    <p class="pie">{e(p.get('arriba'))}</p>
  </div>
  <div class="frascos solapados" style="position:relative;height:620px">{circulo}{imgs}</div>
  <div style="display:flex;flex-direction:column;gap:22px">
    <p class="etiqueta" style="font-size:22px;font-weight:400">{e(p.get('etiqueta'))}</p>
    <h2 class="titulo" style="font-size:{p.get('tamano', 64)}px;letter-spacing:0.14em;line-height:1.2">{e(p['titulo'])}</h2>
    <p class="texto" style="font-size:28px">{e(p.get('texto'))}</p>
  </div>
</div>"""


def historia_producto(p, c):
    oscuro = p.get("fondo") == "oscuro"
    img = c.frasco(p["frasco"]) if p.get("frasco") else c.foto(p["foto"])
    precio = f'<p style="margin:12px 0 0;font-size:32px">{e(p["precio"])}</p>' if p.get("precio") else ""
    return f"historia {'oscuro' if oscuro else 'claro'}", f"""
<div style="height:100%;padding:260px 90px 320px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;text-align:center">
  <div style="display:flex;flex-direction:column;align-items:center;gap:18px">
    <p class="etiqueta" style="font-size:26px">{e(p.get('etiqueta', 'Nuevo ingreso'))}</p>
    <div class="raya"></div>
  </div>
  <img src="{img}" alt="" style="height:640px;width:auto;max-width:900px;object-fit:contain">
  <div style="display:flex;flex-direction:column;align-items:center;gap:18px">
    <p class="marca" style="font-size:24px">{e(p.get('marca'))}</p>
    <h2 class="titulo" style="font-size:{p.get('tamano', 76)}px">{e(p['nombre'])}</h2>
    <p class="notas" style="font-size:34px">{e(p.get('notas'))}</p>
    {precio}
    <p class="pie" style="margin-top:26px;font-size:22px">{e(p.get('pie', 'Escribinos para pedirlo'))}</p>
  </div>
</div>"""


def historia_pregunta(p, c):
    ops = ""
    for o in p.get("opciones", [])[:2]:
        ops += f"""<div style="display:flex;flex-direction:column;align-items:center;gap:26px">
      <div style="height:560px;width:100%;border-radius:8px;background:#4A4843;display:flex;align-items:center;justify-content:center">
        <img src="{c.frasco(o['frasco'])}" alt="" style="height:480px;width:auto">
      </div>
      <p class="titulo" style="font-size:40px;letter-spacing:0.14em">{e(o.get('nombre'))}</p>
      <p class="texto" style="font-size:28px">{e(o.get('notas'))}</p>
    </div>"""
    return "historia oscuro", f"""
<div style="height:100%;padding:260px 80px 320px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;text-align:center">
  <div style="display:flex;flex-direction:column;align-items:center;gap:24px">
    <p class="etiqueta">{e(p.get('etiqueta'))}</p>
    <h2 class="titulo" style="font-size:{p.get('tamano', 80)}px;letter-spacing:0.14em;line-height:1.15">{e(p['pregunta'])}</h2>
  </div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:32px;width:100%">{ops}</div>
  <p class="pie" style="font-size:24px">{e(p.get('pie', ''))}</p>
</div>"""


def historia_foto(p, c):
    return "historia claro", f"""
<img src="{c.foto(p['foto'])}" alt="" style="position:absolute;left:0;top:0;width:1080px;height:1420px;object-fit:cover;object-position:{p.get('foco', '50% 45%')}">
<div style="position:absolute;left:0;right:0;bottom:0;height:500px;padding:60px 90px 200px;display:flex;flex-direction:column;gap:22px;background:var(--hueso)">
  <p class="etiqueta">{e(p.get('etiqueta'))}</p>
  <h2 class="titulo" style="font-size:{p.get('tamano', 64)}px;letter-spacing:0.14em;line-height:1.1">{e(p['titulo'])}</h2>
  <p class="texto">{e(p.get('texto'))}</p>
</div>"""


def historia_catalogo(p, c):
    fr = p.get("frascos", [])
    imgs = ""
    for i, s in enumerate(fr):
        centro = len(fr) // 2
        alto = 540 - abs(i - centro) * 90
        imgs += f'<img src="{c.frasco(s)}" alt="" style="height:{alto}px">'
    return "historia oscuro", f"""
<div style="height:100%;padding:260px 80px 320px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;text-align:center">
  <img src="{c.logo(True)}" alt="" style="width:260px">
  <div class="frascos solapados" style="height:560px;gap:0">{imgs}</div>
  <div style="display:flex;flex-direction:column;align-items:center;gap:22px">
    <h2 class="titulo" style="font-size:{p.get('tamano', 72)}px">{e(p.get('titulo', 'Catálogo actualizado'))}</h2>
    <p class="texto" style="font-size:32px">{e(p.get('texto'))}</p>
    <div style="margin-top:18px;border:1.5px solid var(--terracota);border-radius:999px;padding:22px 48px">
      <p class="etiqueta" style="font-weight:400;letter-spacing:0.28em">{e(p.get('boton', 'Link en la bio'))}</p>
    </div>
  </div>
</div>"""


PLANTILLAS = {f.__name__: f for f in [post_producto, post_frase, placa, post_seleccion,
                                       historia_producto, historia_pregunta, historia_foto, historia_catalogo]}


def pagina(clases, cuerpo):
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<link rel="stylesheet" href="{uri(PLANT / 'base.css')}"></head>
<body><div class="pieza {clases}">{cuerpo}</div></body></html>"""


# ---------- Render ----------

def precio_vigente(pl):
    """Si la placa muestra precio de un frasco del catálogo, usa siempre el precio actual, no el escrito en el plan."""
    if not (pl.get("precio") and pl.get("frasco")):
        return pl
    datos = json.loads((RAIZ / "data" / "catalogo.json").read_text(encoding="utf-8"))
    d = next((d for d in datos["decants"] if d["foto"] == f"fotos/{pl['frasco']}.webp"), None)
    if not d:
        return pl
    pesos = lambda n: "$" + f"{n:,}".replace(",", ".")
    return {**pl, "precio": " · ".join(f"{ml} ml {pesos(d[k])}" for ml, k in ((5, "p5"), (10, "p10")) if d.get(k))}


def huella(placa_):
    # Incluye qué foto de frasco se usa: cuando llega la versión HD, la pieza se regenera sola
    texto = json.dumps(placa_, sort_keys=True, ensure_ascii=False)
    hd = sorted(f"{f.stem}:{f.stat().st_size}" for f in (RAIZ / "fotos" / "hd").glob("*.webp") if f'"{f.stem}"' in texto)
    return hashlib.sha256((VERSION + texto + ",".join(hd)).encode()).hexdigest()[:16]


def renderizar_semana(sem: Path, page):
    plan = json.loads((sem / "plan.json").read_text())
    out = sem / "render"; out.mkdir(exist_ok=True)
    hf = out / ".huellas.json"
    huellas = json.loads(hf.read_text()) if hf.exists() else {}
    ctx = Ctx(sem)
    hechos = 0
    tmp = PLANT / "_tmp.html"
    for pz in plan["piezas"]:
        pz["imagenes"] = []
        for n, pl in enumerate(pz["placas"], 1):
            nombre = f"{pz['id']}-{n}.jpg"
            pz["imagenes"].append(nombre)
            if pz.get("estado") == "publicado" and (out / nombre).exists():
                continue  # lo ya publicado queda como salió
            pl = precio_vigente(pl)
            h = huella(pl)
            if huellas.get(nombre) == h and (out / nombre).exists():
                continue
            plantilla = PLANTILLAS[pl["plantilla"]]
            clases, cuerpo = plantilla(pl, ctx)
            alto = 1920 if "historia" in clases else 1350
            tmp.write_text(pagina(clases, cuerpo))
            page.set_viewport_size({"width": 1080, "height": alto})
            page.goto(tmp.as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_function("[...document.images].every(i => i.complete)", timeout=20000)
            # Se captura al doble y se achica: textos finos más limpios. JPG sin submuestreo de color.
            crudo = page.screenshot(type="png", clip={"x": 0, "y": 0, "width": 1080, "height": alto})
            img = Image.open(io.BytesIO(crudo)).convert("RGB").resize((1080, alto), Image.LANCZOS)
            img.save(out / nombre, "JPEG", quality=95, subsampling=0, optimize=True)
            huellas[nombre] = h
            hechos += 1
    tmp.unlink(missing_ok=True)
    validos = {i for pz in plan["piezas"] for i in pz["imagenes"]}
    for f in out.glob("*.jpg"):
        if f.name not in validos:
            f.unlink(); huellas.pop(f.name, None)
    hf.write_text(json.dumps(huellas, indent=1))
    (sem / "index.html").write_text(vista_previa(plan))
    print(f"{sem.name}: {hechos} imágenes nuevas, {len(validos)} en total")


ESTADOS = {"pendiente": ("Para aprobar", "#8E5C45"), "aprobado": ("Aprobado", "#3E6B4A"), "retenido": ("Retenida", "#A36A2A"),
           "publicado": ("Publicado", "#6B6862"), "error": ("Error", "#A33A2A"), "descartado": ("Descartado", "#9E9B95")}


def vista_previa(plan):
    filas = ""
    for pz in sorted(plan["piezas"], key=lambda x: (x["fecha"], x["hora"])):
        d = date.fromisoformat(pz["fecha"])
        est, col = ESTADOS.get(pz.get("estado", "pendiente"), ("?", "#000"))
        imgs = "".join(f'<img src="render/{i}" alt="" loading="lazy" class="{"h" if pz["tipo"] == "historia" else "p"}">' for i in pz["imagenes"])
        cap = f'<p class="cap">{e(pz.get("caption"))}</p>' if pz.get("caption") else ""
        nota = "".join(f'<p class="nota">{e(pz.get(k))}</p>' for k in ("nota", "error") if pz.get(k))
        tipo = {"post": "Posteo", "carrusel": "Carrusel", "historia": "Historia"}.get(pz["tipo"], pz["tipo"])
        filas += f"""<article><header><span class="dia">{DIAS[d.weekday()].capitalize()} {d.day}/{d.month} · {pz['hora']} h</span>
<span class="tipo">{tipo} · {e(pz['id'])}</span><span class="est" style="color:{col};border-color:{col}">{est}</span></header>
<div class="imgs">{imgs}</div>{cap}{nota}</article>"""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>VAHO · Semana del {e(plan['semana'])}</title><meta name="robots" content="noindex">
<style>
@font-face{{font-family:Montserrat;font-weight:300;src:url(../../assets/fonts/montserrat-latin-300-normal.woff2)}}
@font-face{{font-family:Lato;font-weight:400;src:url(../../assets/fonts/lato-latin-400-normal.woff2)}}
body{{margin:0;background:#F2F0EB;color:#3E3C38;font-family:Lato,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:32px 20px 80px}}
h1{{font-family:Montserrat,sans-serif;font-weight:300;letter-spacing:.12em;text-transform:uppercase;font-size:28px;margin:0 0 6px}}
.sub{{color:#6B6862;margin:0 0 28px}}
article{{background:#fff;border-radius:10px;padding:18px;margin-bottom:18px}}
header{{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin-bottom:14px}}
.dia{{font-weight:700}} .tipo{{color:#6B6862}} .est{{margin-left:auto;border:1px solid;border-radius:99px;padding:3px 12px;font-size:14px}}
.imgs{{display:flex;gap:10px;overflow-x:auto}} .imgs img{{border-radius:6px;flex:none}} .p{{height:340px}} .h{{height:420px}}
.cap{{white-space:pre-wrap;line-height:1.5;margin:14px 0 0}} .nota{{color:#8E5C45;margin:8px 0 0;font-size:14px}}
</style></head><body><main><h1>Semana del {e(plan['semana'])}</h1>
<p class="sub">Vista previa de lo programado. Nada se publica sin aprobación.</p>{filas}</main></body></html>"""


def main():
    from playwright.sync_api import sync_playwright
    semanas = [CONT / a for a in sys.argv[1:]] or sorted(p.parent for p in CONT.glob("*/plan.json"))
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(device_scale_factor=2)
        for s in semanas:
            renderizar_semana(s, page)
        b.close()


if __name__ == "__main__":
    main()
