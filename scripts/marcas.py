"""Genera las páginas por marca (marcas/<marca>/) y la de perfumes árabes (perfumes-arabes/).

Toman index.html como base y le cambian el contenido principal. Los nombres y precios van escritos en la página
para que Google los lea; app.js los convierte en los botones del pedido.
Para sumar una marca: agregarla en PAGINAS y en el pie de index.html (nav "marcas-pie").
"""
import base64
import hashlib
import html
import io
import json
import re
import shutil
from collections import Counter
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
SITIO = CONFIG["pages_url"]
IMAGENES = RAIZ / "assets" / "compartir" / "marcas"
ARABES = "/perfumes-arabes/"
VERSION = "2"  # subirlo si cambia el diseño de la imagen para compartir

PAGINAS = {
    ARABES: {
        "nombre": "árabes",
        "intro": "La perfumería árabe trabaja con aromas intensos, como la vainilla, el ámbar, las especias y el oud, y también "
                 "tiene opciones frescas y frutales.",
    },
    "/marcas/lattafa/": {
        "nombre": "Lattafa",
        "intro": "Lattafa es una casa de perfumes de Emiratos Árabes Unidos, creada en 1980. De ahí salen líneas como Khamrah, "
                 "Asad, Yara y Badee al Oud.",
    },
    "/marcas/armaf/": {
        "nombre": "Armaf",
        "intro": "Armaf es la marca de perfumes del grupo Sterling, de Dubái. Se hizo conocida por Club de Nuit y hoy suma líneas "
                 "como Odyssey y Check Mate.",
    },
    "/marcas/maison-alhambra/": {
        "nombre": "Maison Alhambra",
        "intro": "Maison Alhambra es una de las marcas de Lattafa, de Emiratos Árabes Unidos. Entre sus líneas están Salvo, "
                 "Sceptre, Jean Lowe y Your Touch.",
    },
    "/marcas/afnan/": {
        "nombre": "Afnan",
        "intro": "Afnan nació en 2007 en Emiratos Árabes Unidos. Es la casa de 9 PM y todas sus versiones, además de 9 AM, "
                 "Supremacy y Turathi.",
    },
}

e = lambda t: html.escape(str(t), quote=True)
pesos = lambda n: "$" + f"{round(n):,}".replace(",", ".")
plural = lambda n, uno, varios: f"{n} {uno if n == 1 else varios}"


def precio(texto, valor):
    tam = f'<span class="tam">{texto}</span>' if texto else ""
    return f'<div class="contador"><span class="sumar">{tam}<b>{pesos(valor)}</b></span></div>'


def tarjeta(d):
    foto = (f'<img src="/{e(d["foto"])}" alt="{e("Frasco de " + d["marca"] + " " + d["perfume"])}" loading="lazy" width="375" height="500">'
            if d["foto"] else "")
    precios = "".join(precio(t, v) for t, v in (("5 ml", d["p5"]), ("10 ml", d["p10"])) if v) if d["stock"] else '<span class="etiqueta">Sin stock</span>'
    return (f'<article class="tarjeta" data-decant="{e(d["slug"])}"><a class="a-ficha" href="/decants/{e(d["slug"])}/"><div class="foto">{foto}</div>'
            f'<div class="info"><span class="marca-p">{e(d["marca"])}</span><h3>{e(d["perfume"])}</h3><p class="notas">{e(d["notas"])}</p></div></a>'
            f'<div class="precios">{precios}</div></article>')


def fila(b):
    return f'<div class="item" data-botella="{e(b["marca"] + "|" + b["perfume"])}"><span class="nombre">{e(b["perfume"])}</span>{precio("", b["precio"])}</div>'


def por_genero(botellas):
    bloques = []
    for genero, titulo in (("Masculino", "Masculinos"), ("Femenino", "Femeninos"), ("Unisex", "Unisex")):
        items = [b for b in botellas if b["genero"] == genero]
        if items:
            bloques.append(f'<div class="genero"><h3>{titulo} <span class="cuantos">{len(items)}</span></h3>'
                           f'<div class="lista">{"".join(map(fila, items))}</div></div>')
    return "\n".join(bloques)


def por_marca(botellas):
    con_pagina = {p["nombre"]: ruta for ruta, p in PAGINAS.items() if ruta != ARABES}
    grupos = []
    for marca, n in Counter(b["marca"] for b in botellas).most_common():
        link = f'<a class="enlace" href="{con_pagina[marca]}">Ver la página de {e(marca)}</a>' if marca in con_pagina else ""
        grupos.append(f'<details class="grupo"><summary><h3>{e(marca)}</h3><span class="cuantos">{n}</span></summary>{link}'
                      + "".join(fila(b) for b in botellas if b["marca"] == marca) + "</details>")
    return f'<div class="lista">{"".join(grupos)}</div>'


def elegir(ruta, datos):
    """Decants y botellas que van en la página."""
    if ruta != ARABES:
        nombre = PAGINAS[ruta]["nombre"]
        decants = sorted((d for d in datos["decants"] if d["marca"] == nombre), key=lambda d: not d["stock"])
        return decants, [b for b in datos["botellas"] if b["marca"] == nombre]
    botellas = [b for b in datos["botellas"] if b["segmento"] == "Árabe"]
    marcas, vistas, decants = {b["marca"] for b in botellas}, set(), []
    for d in datos["decants"]:  # uno por marca, para mostrar variedad
        if d["stock"] and d["marca"] in marcas and d["marca"] not in vistas:
            vistas.add(d["marca"])
            decants.append(d)
    return decants[:8], botellas


def contenido(ruta, titulo, decants, botellas):
    p = PAGINAS[ruta]
    migas = '<a href="/">Inicio</a>' + ("" if ruta == ARABES else f' / <a href="{ARABES}">Perfumes árabes</a>') + \
            f' / <span aria-current="page">{"Perfumes árabes" if ruta == ARABES else e(p["nombre"])}</span>'
    cierre = ("Podés probarlos primero en decant o encargar la botella cerrada." if any(d["stock"] for d in decants)
              else "Las botellas se piden por encargue y llegan cerradas.")
    partes = [f"""    <section id="inicio" class="cabeza-marca">
      <nav class="migas" aria-label="Estás en">{migas}</nav>
      <h1>{e(titulo)}</h1>
      <p>{e(p["intro"])} {cierre}</p>
    </section>"""]
    if decants:
        escalas = CONFIG.get("sets", [])
        sets = " y ".join(f"con {s['desde']}{' decants tenés' if not i else ','} {s['descuento']}% off" for i, s in enumerate(escalas))
        sets = f" {sets[0].upper()}{sets[1:]}." if sets else ""
        todos = '\n      <a class="boton" href="/#decants">Ver todos los decants</a>' if ruta == ARABES else ""
        partes.append(f"""    <section id="decants" class="bloque">
      <div class="titulo"><h2>Decants</h2><p>{"Stock inmediato" if any(d["stock"] for d in decants) else "Sin stock por ahora"}</p></div>
      <p class="intro">Una fracción del perfume original, en 5 o 10 ml, para probarlo antes de elegir la botella.{sets}</p>
      <div class="grilla">{"".join(map(tarjeta, decants))}</div>{todos}
    </section>""")
    if botellas:
        cuantas = plural(len(botellas), "botella", "botellas")
        if ruta == ARABES:
            cuantas += f" de {len({b['marca'] for b in botellas})} marcas"
        partes.append(f"""    <section id="botellas" class="bloque">
      <div class="titulo"><h2>Botellas</h2><p>Por encargue</p></div>
      <p class="intro">{cuantas}. Llegan en 2 a 3 días hábiles y se encargan con una seña del 50%, que congela el precio.</p>
      {por_marca(botellas) if ruta == ARABES else por_genero(botellas)}
    </section>""")
    consulta = "perfumes árabes" if ruta == ARABES else p["nombre"]
    partes.append(f"""    <section class="bloque">
      <div class="titulo"><h2>Cómo comprar</h2></div>
      <p class="intro">Sumá lo que quieras a tu pedido y envialo por WhatsApp. En Rosario entregamos por cadetería o coordinamos el retiro, y al resto del país enviamos por correo.</p>
      <a id="wa-general" class="boton" href="https://wa.me/{CONFIG["whatsapp_numero"]}" data-mensaje="{e(f"Hola! Quiero consultar por {consulta}.")}" target="_blank" rel="noopener">Escribinos por WhatsApp</a>
      <a class="boton" href="/#preguntas">Preguntas frecuentes</a>
    </section>""")
    return "\n\n".join(partes)


def pagina(base, ruta, datos):
    p = PAGINAS[ruta]
    url = SITIO + ruta
    decants, botellas = elegir(ruta, datos)
    titulo = f"Perfumes {p['nombre']} en Rosario"
    en_stock = sum(d["stock"] for d in (decants if ruta != ARABES else []))
    texto = (f"Perfumes {p['nombre']} originales en Rosario: "
             + (f"{plural(en_stock, 'decant', 'decants')} de 5 y 10 ml en stock y " if en_stock else "decants de 5 y 10 ml y " if ruta == ARABES else "")
             + f"{plural(len(botellas), 'botella', 'botellas')} por encargue. Envíos a todo el país.")
    migas = [("Inicio", f"{SITIO}/")] + ([] if ruta == ARABES else [("Perfumes árabes", SITIO + ARABES)])
    migas.append(("Perfumes árabes" if ruta == ARABES else p["nombre"], url))
    estructura = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(migas, 1)]}
    imagen = f"{SITIO}/assets/compartir/marcas/{ruta.strip('/').split('/')[-1]}.jpg"
    fijo = lambda t: lambda m: m[1] + t + (m[2] if m.re.groups > 1 else "")
    cambios = [
        (r"(<title>).*?(</title>)", e(f"{titulo} | VAHO")),
        (r'(<meta name="description" content=")[^"]*', e(texto)),
        (r'(<link rel="canonical" href=")[^"]*', url),
        (r'(<meta property="og:url" content=")[^"]*', url),
        (r'(<meta property="og:title" content=")[^"]*', e(f"{titulo} | VAHO")),
        (r'(<meta property="og:description" content=")[^"]*', e(texto)),
        (r'(<meta property="og:image" content=")[^"]*', imagen),
        (r'(<meta property="og:image:alt" content=")[^"]*', e(titulo)),
        (r'(<script type="application/ld\+json">).*?(</script>)', json.dumps(estructura, ensure_ascii=False).replace("</", "<\\/")),
        (r"(<body)(>)", f' data-ruta="{ruta}"'),
        (r"(<main>\n).*?(\n  </main>)", contenido(ruta, titulo, decants, botellas)),
    ]
    for patron, nuevo in cambios:
        base, n = re.subn(patron, fijo(nuevo), base, count=1, flags=re.S)
        if not n:
            raise SystemExit(f"index.html cambió y no se encontró: {patron}")
    # El menú de arriba lleva a las secciones de la página principal
    barra = re.search(r'<header class="barra">.*?</header>', base, re.S)[0]
    return base.replace(barra, barra.replace('href="#inicio"', 'href="/"').replace('href="#', 'href="/#'))


def recortado(foto):
    """El frasco sin el margen transparente, para que los tres queden parejos."""
    im = Image.open(foto).convert("RGBA")
    salida = io.BytesIO()
    im.crop(im.getchannel("A").getbbox()).save(salida, "PNG")
    return "data:image/png;base64," + base64.b64encode(salida.getvalue()).decode()


def placa(ruta, frascos):
    fuentes = (RAIZ / "assets" / "fonts").as_uri()
    nombre = PAGINAS[ruta]["nombre"]
    return f"""<meta charset="utf-8"><style>
@font-face{{font-family:M;font-weight:300;src:url({fuentes}/montserrat-latin-300-normal.woff2)}}
@font-face{{font-family:L;src:url({fuentes}/lato-latin-400-normal.woff2)}}
*{{margin:0;box-sizing:border-box}}
body{{width:1200px;height:630px;background:#F2F0EB;color:#3E3C38;display:flex;font-family:L}}
.f{{width:{640 if len(frascos) > 1 else 520}px;background:#E4DFD6;display:grid;place-items:center}}
.f div{{display:flex;align-items:flex-end;gap:32px}}
.f img{{max-width:{160 if len(frascos) > 1 else 400}px;max-height:{400 if len(frascos) > 1 else 480}px}}
.t{{flex:1;min-width:0;padding:72px 56px;display:flex;flex-direction:column;justify-content:center}}
h1{{font:300 {52 if len(nombre) <= 10 else 46}px/1.2 M;letter-spacing:.08em;text-transform:uppercase;margin:12px 0 22px}}
.m{{font-size:30px;color:#6B6862}}.n{{font-size:30px;color:#8E5C45}}.l{{width:170px;margin-top:64px}}
</style><div class="f"><div>{"".join(f'<img src="{recortado(f)}">' for f in frascos)}</div></div>
<div class="t"><p class="m">Perfumes</p><h1>{e(nombre)}</h1><p class="n">Decants y botellas</p>
<img class="l" src="{(RAIZ / 'assets' / 'logo.svg').as_uri()}"></div>"""


def imagenes(datos):
    IMAGENES.mkdir(parents=True, exist_ok=True)
    registro = IMAGENES / "huellas.json"
    huellas = json.loads(registro.read_text()) if registro.exists() else {}
    nuevas, pendientes = {}, []
    for ruta in PAGINAS:
        decants, _ = elegir(ruta, datos)
        frascos = [f for d in decants if (f := RAIZ / "fotos" / "hd" / f"{d['slug']}.webp").exists()][:3]
        slug = ruta.strip("/").split("/")[-1]
        clave = VERSION + PAGINAS[ruta]["nombre"] + "".join(f"{f.name}{f.stat().st_size}" for f in frascos)
        nuevas[slug] = hashlib.sha256(clave.encode()).hexdigest()[:16]
        if huellas.get(slug) != nuevas[slug] or not (IMAGENES / f"{slug}.jpg").exists():
            pendientes.append((slug, placa(ruta, frascos)))
    if pendientes:
        tmp = IMAGENES / "_tmp.html"
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pag = navegador.new_page(viewport={"width": 1200, "height": 630})
            for slug, codigo in pendientes:
                tmp.write_text(codigo, encoding="utf-8")
                pag.goto(tmp.as_uri())
                pag.evaluate("Promise.all([document.fonts.ready, ...[...document.images].map(i => i.decode())])")
                pag.screenshot(path=str(IMAGENES / f"{slug}.jpg"), type="jpeg", quality=86)
            navegador.close()
        tmp.unlink()
    registro.write_text(json.dumps(nuevas, indent=1, sort_keys=True))
    return len(pendientes)


def main():
    datos = json.loads((RAIZ / "data" / "catalogo.json").read_text(encoding="utf-8"))
    base = (RAIZ / "index.html").read_text(encoding="utf-8")
    hechas = imagenes(datos)
    shutil.rmtree(RAIZ / "marcas", ignore_errors=True)
    for ruta in PAGINAS:
        carpeta = RAIZ / ruta.strip("/")
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "index.html").write_text(pagina(base, ruta, datos), encoding="utf-8")
    print(f"Marcas: {len(PAGINAS)} páginas, {hechas} imágenes nuevas.")


if __name__ == "__main__":
    main()
