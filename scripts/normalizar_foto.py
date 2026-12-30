"""Normaliza fotos de frascos al estándar VAHO: 375x500, fondo transparente,
frasco recortado, misma altura y apoyado en la misma base.
Además guarda una versión grande (1200x1600) en hd/ para el contenido de Instagram.
Si la imagen no tiene transparencia, le saca el fondo: primero como fondo blanco y, si no lo es, con rembg."""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

W, H = 375, 500          # lienzo final
TOP, BASE = 16, 486      # margen superior y línea de apoyo
MAX_W = 345              # ancho máximo del frasco
_sesion = None
HD = 3.2                 # la versión grande es 3,2 veces la web: 1200x1600


def base_con_reflejo(d):
    """Fila donde apoya el frasco cuando debajo hay un reflejo: una copia espejada que se va aclarando."""
    alto = d.shape[0]
    n = max(12, int(alto * .04))
    mejor, base = .45, None
    peso = np.linspace(1, .3, n)[:, None]
    for r in range(int(alto * .85), alto - n + 1):
        arriba, abajo = d[r - n:r][::-1].astype(float), d[r:r + n].astype(float)
        if abajo.mean() < .8 or abajo.mean() > .8 * arriba.mean():
            continue
        x, y = (arriba - arriba.mean()) * peso, (abajo - abajo.mean()) * peso
        parecido = (x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-6)
        if parecido > mejor:
            mejor, base = parecido, r
    return base


def quitar_blanco(im, reflejo=False, recortada=False, tol=4):
    """Recorta un frasco sobre fondo blanco: saca solo el blanco conectado con el borde, así el interior
    queda sólido aunque el frasco sea blanco o transparente. Devuelve None si el fondo no es blanco."""
    rgb = np.asarray(im.convert("RGB"))
    d = 255 - rgb.min(axis=2)  # cuánto se aleja del blanco
    if max(np.median(d[:4, :4]), np.median(d[:4, -4:])) > tol:
        return None
    base = base_con_reflejo(d) if reflejo else None
    if base:
        rgb, d = rgb[:base], d[:base]
    alto = d.shape[0]
    limite = np.full(d.shape, tol, float)
    pie = int(alto * .95)
    cols = np.where(d[pie] > 25)[0]
    if (base or recortada) and cols.size > 30 and min(np.median(d[pie, cols[4:14]]), np.median(d[pie, cols[-14:-4]])) > 90:
        limite[pie:] = 45  # costados oscuros: limpia el reflejo que queda en las esquinas de la base
    claro = np.pad(ndi.gaussian_filter(d.astype(float), .8) <= limite, ((4, 0), (4, 4)), constant_values=True)
    zonas, _ = ndi.label(claro)
    fondo = (zonas == zonas[0, 0])[4:, 4:-4]
    m = ndi.binary_opening(~fondo, iterations=1)
    partes, k = ndi.label(m)
    if k > 1:  # descarta motas sueltas
        tam = ndi.sum(m, partes, range(1, k + 1))
        m = np.isin(partes, [i + 1 for i, t in enumerate(tam) if t > .002 * m.size])
    m = ndi.binary_fill_holes(m)
    if not .05 < m.mean() < .999:
        return None
    m = np.pad(m, 12)
    rgb = np.pad(rgb, ((12, 12), (12, 12), (0, 0)), constant_values=255)
    d = 255. - rgb.min(axis=2)

    def interior(px):
        """Color y oscuridad del punto más cercano que está al menos px píxeles adentro del frasco."""
        dentro = ndi.binary_erosion(m, iterations=px)
        y, x = ndi.distance_transform_edt(~dentro, return_distances=False, return_indices=True)
        return dentro, d[y, x], rgb[y, x]

    # Ruido del JPG alrededor de un frasco oscuro: casi blanco y pegado al fondo, así que es fondo
    dentro, ref, _ = interior(10)
    ruido = m & ~dentro & (ref > 60) & (d < .2 * ref)
    zonas, _ = ndi.label(ruido | ~m)
    antes = m
    m = ndi.binary_opening(m & (zonas != zonas[0, 0]), iterations=1)
    m |= ndi.binary_closing(m, iterations=9) & antes  # devuelve los brillos del frasco que tocaban el borde
    # Contorno sin halo: cuanto más se acerca al blanco respecto del interior, más transparente
    dentro, ref, color = interior(3)
    franja = m & ~dentro & (ref > 40)
    alfa = m.astype(float)
    alfa[franja] = np.clip(d[franja] / ref[franja], 0, 1)
    color = np.where((franja & (alfa < .9))[..., None], color, rgb)
    alfa = np.minimum(alfa, ndi.gaussian_filter(m.astype(float), .7)) * 255
    return Image.fromarray(np.dstack([color, alfa.round()]).astype(np.uint8), "RGBA")


def quitar_fondo(im):
    global _sesion
    try:
        from rembg import new_session, remove
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rembg[cpu]"], check=True)
        from rembg import new_session, remove
    # Modelo fijo: liviano y de licencia libre (el que trae por defecto no permite uso comercial)
    _sesion = _sesion or new_session("isnet-general-use")
    return remove(im, session=_sesion)


def encajar(im, esc_lienzo):
    w, h = round(W * esc_lienzo), round(H * esc_lienzo)
    top, base, max_w = TOP * esc_lienzo, BASE * esc_lienzo, MAX_W * esc_lienzo
    esc = min((base - top) / im.height, max_w / im.width)
    chico = im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)
    lienzo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lienzo.alpha_composite(chico, ((w - chico.width) // 2, round(base) - chico.height))
    return lienzo, esc


def normalizar(src, nombre, out_dir, solo_webp=False, recorte=None, reflejo=False):
    """recorte: (x0, y0, x1, y1) en porcentaje, para fotos que traen algo más que el frasco."""
    im = Image.open(src).convert("RGBA")
    if recorte:
        im = im.crop(tuple(round(v / 100 * lado) for v, lado in zip(recorte, (im.width, im.height) * 2)))
    if im.getchannel("A").getextrema()[0] == 255:  # sin transparencia
        im = quitar_blanco(im, reflejo, recortada=bool(recorte)) or quitar_fondo(im)
    mask = im.getchannel("A").point(lambda a: 255 if a > 8 else 0)
    im = im.crop(mask.getbbox())
    out = Path(out_dir)
    (out / "hd").mkdir(parents=True, exist_ok=True)
    lienzo, _ = encajar(im, 1)
    lienzo.save(out / f"{nombre}.webp", quality=88, method=6)
    if not solo_webp:
        lienzo.save(out / f"{nombre}.png")
    grande, esc = encajar(im, HD)
    grande.save(out / "hd" / f"{nombre}.webp", quality=92, method=6)
    if im.height < 700:  # Instagram muestra el frasco hasta 640 px de alto
        print(f"Aviso: la foto de origen de {nombre} es chica ({im.width}x{im.height}); en Instagram se ve algo blanda.")
    return out / f"{nombre}.webp"


if __name__ == "__main__":
    print(normalizar(sys.argv[1], sys.argv[2], sys.argv[3]))
