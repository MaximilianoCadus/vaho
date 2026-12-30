"""Actualiza el catálogo de VAHO a partir de la pestaña "Catálogo" publicada de la planilla.

- Lee el CSV publicado (URL en config.json o --csv con un archivo local).
- Descarga y normaliza las fotos nuevas de los decants (columna "Foto").
- Escribe data/catalogo.json.
- Deja un archivo .cambios si algo cambió, para que el workflow regenere el PDF y haga commit.

Uso: python scripts/build.py [--csv archivo.csv]
"""
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
from normalizar_foto import normalizar  # noqa: E402

CONFIG = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
DATA = RAIZ / "data" / "catalogo.json"
FOTOS = RAIZ / "fotos"
MANIFIESTO = FOTOS / "origen.json"  # slug -> link de origen de cada foto


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def precio(valor):
    digitos = re.sub(r"[^\d]", "", valor or "")
    return int(digitos) if digitos else None


def leer_csv(origen):
    if re.match(r"https?://", origen):
        with urllib.request.urlopen(origen, timeout=60) as r:
            texto = r.read().decode("utf-8")
    else:
        texto = Path(origen).read_text(encoding="utf-8")
    return list(csv.reader(io.StringIO(texto)))


def parsear(filas):
    decants, botellas = [], []
    for f in filas[1:]:
        f = f + [""] * (14 - len(f))
        marca, perfume, notas, genero, stock, p5, p10, foto = f[0:8]
        if marca.strip() and perfume.strip() and precio(p5):
            decants.append({
                "marca": marca.strip(), "perfume": perfume.strip(), "notas": notas.strip(),
                "genero": genero.strip(), "stock": stock.strip().lower() in ("sí", "si"),
                "p5": precio(p5), "p10": precio(p10), "link_foto": foto.strip(),
            })
        bm, bp, bg, bs, bprecio = f[9:14]
        if bm.strip() and bp.strip() and precio(bprecio):
            botellas.append({
                "marca": bm.strip(), "perfume": bp.strip(), "genero": bg.strip(),
                "segmento": bs.strip(), "precio": precio(bprecio),
            })
    return decants, botellas


def link_directo(url):
    """Convierte un link para compartir de Google Drive en uno de descarga directa."""
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?.*id=)([\w-]+)", url)
    return f"https://drive.google.com/uc?export=download&id={m.group(1)}" if m else url


def mejor_calidad(url):
    """Algunas tiendas sirven la misma foto en más resolución cambiando la URL."""
    return url.replace("/detail_main_lq/", "/detail_main_hq/")  # Notino


def descargar(url, destino):
    url = link_directo(url.split("#")[0])
    for intento in dict.fromkeys([mejor_calidad(url), url]):  # primero la grande; si falla, la original
        try:
            req = urllib.request.Request(intento, headers={"User-Agent": "Mozilla/5.0 (VAHO catalogo)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                destino.write_bytes(r.read())
            return
        except Exception:
            if intento == url:
                raise


def procesar_fotos(decants):
    origen = json.loads(MANIFIESTO.read_text()) if MANIFIESTO.exists() else {}
    tmp = RAIZ / ".tmp"
    tmp.mkdir(exist_ok=True)
    for d in decants:
        s = slug(f"{d['marca']} {d['perfume']}")
        archivo = FOTOS / f"{s}.webp"
        hd = FOTOS / "hd" / f"{s}.webp"
        link = d.pop("link_foto")
        if link and (origen.get(s) != link or not hd.exists()):
            try:
                crudo = tmp / f"{s}.img"
                descargar(link, crudo)
                # Opcional al final del link: #recorte=x0,y0,x1,y1 (en %), si la foto trae algo más que el frasco
                m = re.search(r"#recorte=([\d.,]+)$", link)
                recorte = tuple(float(v) for v in m.group(1).split(",")) if m else None
                normalizar(crudo, s, FOTOS, solo_webp=True, recorte=recorte,
                           reflejo="notinoimg.com" in link and not recorte)
                origen[s] = link
                print(f"Foto actualizada: {s}")
            except Exception as e:  # una foto rota no frena el resto
                print(f"No se pudo procesar la foto de {s}: {e}")
        d["slug"] = s
        d["foto"] = f"fotos/{s}.webp" if archivo.exists() else ""
    MANIFIESTO.write_text(json.dumps(origen, indent=1, ensure_ascii=False))


def main():
    fuente = sys.argv[sys.argv.index("--csv") + 1] if "--csv" in sys.argv else CONFIG["csv_url"]
    if not fuente:
        print("Todavía no hay csv_url en config.json: no se actualiza nada.")
        return
    decants, botellas = parsear(leer_csv(fuente))
    if not decants and not botellas:
        sys.exit("El CSV no trajo datos: no se actualiza nada.")
    procesar_fotos(decants)
    contenido = {"decants": decants, "botellas": botellas}
    huella = hashlib.sha256(json.dumps(contenido, sort_keys=True).encode()).hexdigest()
    anterior = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
    ahora = datetime.now(timezone(timedelta(hours=-3)))
    # La fecha del catálogo es la del día: si no cambió nada, se renueva una vez por día
    if anterior.get("huella") == huella and anterior.get("actualizado") == ahora.strftime("%d/%m/%Y"):
        print("Sin cambios.")
        return
    DATA.write_text(json.dumps({"huella": huella, "actualizado": ahora.strftime("%d/%m/%Y"), **contenido},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    (RAIZ / ".cambios").write_text("1")
    print(f"Catálogo actualizado: {len(decants)} decants, {len(botellas)} botellas.")


if __name__ == "__main__":
    main()
