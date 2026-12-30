"""Genera la página de cada decant (decants/<perfume>/) con su propia vista previa para compartir.

Cada página es una copia de index.html con otro título, descripción e imagen: al abrirla, app.js muestra la ficha.
También arma assets/compartir/<perfume>.jpg y sitemap.xml, y borra lo de los perfumes que ya no están.
"""
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

from marcas import PAGINAS as MARCAS

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
SITIO = CONFIG["pages_url"]
PAGINAS = RAIZ / "decants"
IMAGENES = RAIZ / "assets" / "compartir"
VERSION = "1"  # subirlo si cambia el diseño de la imagen

e = lambda t: html.escape(str(t), quote=True)


def frasco(d):
    hd = RAIZ / "fotos" / "hd" / f"{d['slug']}.webp"
    return hd if hd.exists() else RAIZ / d["foto"]


def descripcion(d):
    return (f"Decant de {d['perfume']} de {d['marca']} en 5 y 10 ml. Notas: {d['notas'].lower()}. "
            "Perfume original, desde Rosario a todo el país.")


def foto_hd(d):
    return frasco(d).relative_to(RAIZ).as_posix()


def producto(d, url):
    datos = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": f"Decant {d['perfume']} de {d['marca']}",
        "description": descripcion(d),
        "url": url,
        "brand": {"@type": "Brand", "name": d["marca"]},
    }
    if d["foto"]:
        datos["image"] = [f"{SITIO}/{foto_hd(d)}", f"{SITIO}/assets/compartir/{d['slug']}.jpg"]
    precios = [p for p in (d["p5"], d["p10"]) if p]
    if precios:
        datos["offers"] = {
            "@type": "AggregateOffer",
            "priceCurrency": "ARS",
            "lowPrice": min(precios),
            "highPrice": max(precios),
            "offerCount": len(precios),
            "availability": f"https://schema.org/{'InStock' if d['stock'] else 'OutOfStock'}",
        }
    return json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")


def cuerpo(d):
    foto = f'<div class="foto-ficha"><img src="/{foto_hd(d)}" alt="{e("Frasco de " + d["marca"] + " " + d["perfume"])}"></div>' if d["foto"] else ""
    return (f'{foto}<p class="marca-p">{e(d["marca"])}</p><h2 id="ficha-nombre">{e(d["perfume"])}</h2>'
            f'<p>{e(descripcion(d))}</p>')


def pagina(base, d):
    url = f"{SITIO}/decants/{d['slug']}/"
    titulo = e(f"Decant {d['perfume']} de {d['marca']} | VAHO")
    texto = e(descripcion(d))
    imagen = f"{SITIO}/assets/compartir/{d['slug']}.jpg" if d["foto"] else f"{SITIO}/assets/compartir.jpg"
    cambios = [
        (r"<title>.*?</title>", f"<title>{titulo}</title>"),
        (r'(<meta name="description" content=")[^"]*', rf"\g<1>{texto}"),
        (r'(<link rel="canonical" href=")[^"]*', rf"\g<1>{url}"),
        (r'(<meta property="og:url" content=")[^"]*', rf"\g<1>{url}"),
        (r'(<meta property="og:title" content=")[^"]*', rf"\g<1>{titulo}"),
        (r'(<meta property="og:description" content=")[^"]*', rf"\g<1>{texto}"),
        (r'(<meta property="og:image" content=")[^"]*', rf"\g<1>{imagen}"),
        (r'(<meta property="og:image:alt" content=")[^"]*', rf"\g<1>{e('Decant de ' + d['marca'] + ' ' + d['perfume'])}"),
    ]
    for patron, nuevo in cambios:
        base, n = re.subn(patron, nuevo, base, count=1)
        if not n:
            raise SystemExit(f"index.html cambió y no se encontró: {patron}")
    # Datos para Google y contenido propio de la página; app.js lo reemplaza por la ficha completa al cargar.
    for patron, nuevo in [
        (r'(<script type="application/ld\+json">).*?(</script>)', producto(d, url)),
        (r'(<div class="cuerpo" id="ficha-cuerpo">)(</div>)', cuerpo(d)),
    ]:
        base, n = re.subn(patron, lambda m: m[1] + nuevo + m[2], base, count=1, flags=re.S)
        if not n:
            raise SystemExit(f"index.html cambió y no se encontró: {patron}")
    return base


def placa(d):
    fuentes = (RAIZ / "assets" / "fonts").as_uri()
    largo = len(d["perfume"])
    cuerpo = 62 if largo <= 16 else 52 if largo <= 24 else 44
    return f"""<meta charset="utf-8"><style>
@font-face{{font-family:M;font-weight:300;src:url({fuentes}/montserrat-latin-300-normal.woff2)}}
@font-face{{font-family:L;src:url({fuentes}/lato-latin-400-normal.woff2)}}
*{{margin:0;box-sizing:border-box}}
body{{width:1200px;height:630px;background:#F2F0EB;color:#3E3C38;display:flex;font-family:L}}
.f{{width:520px;background:#E4DFD6;display:grid;place-items:center}}.f img{{height:520px}}
.t{{flex:1;min-width:0;padding:72px 60px;display:flex;flex-direction:column;justify-content:center}}
h1{{font:300 {cuerpo}px/1.2 M;letter-spacing:.08em;text-transform:uppercase;margin:12px 0 22px;overflow-wrap:break-word}}
.m{{font-size:30px;color:#6B6862}}.n{{font-size:32px;color:#8E5C45}}.l{{width:170px;margin-top:64px}}
</style><div class="f"><img src="{frasco(d).as_uri()}"></div>
<div class="t"><p class="m">{e(d['marca'])}</p><h1>{e(d['perfume'])}</h1><p class="n">{e(d['notas'])}</p>
<img class="l" src="{(RAIZ / 'assets' / 'logo.svg').as_uri()}"></div>"""


def imagenes(decants):
    IMAGENES.mkdir(parents=True, exist_ok=True)
    registro = IMAGENES / "huellas.json"
    huellas = json.loads(registro.read_text()) if registro.exists() else {}
    nuevas = {}
    pendientes = []
    for d in decants:
        if not d["foto"]:
            continue
        clave = VERSION + d["marca"] + d["perfume"] + d["notas"] + str(frasco(d).stat().st_size)
        nuevas[d["slug"]] = hashlib.sha256(clave.encode()).hexdigest()[:16]
        if huellas.get(d["slug"]) != nuevas[d["slug"]] or not (IMAGENES / f"{d['slug']}.jpg").exists():
            pendientes.append(d)
    if pendientes:
        tmp = IMAGENES / "_tmp.html"
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pag = navegador.new_page(viewport={"width": 1200, "height": 630})
            for d in pendientes:
                tmp.write_text(placa(d), encoding="utf-8")
                pag.goto(tmp.as_uri())
                pag.evaluate("Promise.all([document.fonts.ready, ...[...document.images].map(i => i.decode())])")
                pag.screenshot(path=str(IMAGENES / f"{d['slug']}.jpg"), type="jpeg", quality=86)
            navegador.close()
        tmp.unlink()
    for viejo in IMAGENES.glob("*.jpg"):
        if viejo.stem not in nuevas:
            viejo.unlink()
    registro.write_text(json.dumps(nuevas, indent=1, sort_keys=True))
    return len(pendientes)


def main():
    decants = json.loads((RAIZ / "data" / "catalogo.json").read_text(encoding="utf-8"))["decants"]
    base = (RAIZ / "index.html").read_text(encoding="utf-8")
    hechas = imagenes(decants)
    PAGINAS.mkdir(exist_ok=True)
    slugs = {d["slug"] for d in decants}
    for vieja in PAGINAS.iterdir():
        if vieja.is_dir() and vieja.name not in slugs:
            shutil.rmtree(vieja)
    for d in decants:
        carpeta = PAGINAS / d["slug"]
        carpeta.mkdir(exist_ok=True)
        (carpeta / "index.html").write_text(pagina(base, d), encoding="utf-8")
    urls = [f"{SITIO}/"] + [SITIO + ruta for ruta in MARCAS] + [f"{SITIO}/decants/{d['slug']}/" for d in decants]
    (RAIZ / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
    print(f"Fichas: {len(decants)} páginas, {hechas} imágenes nuevas.")


if __name__ == "__main__":
    main()
