"""Normaliza fotos de frascos al estándar VAHO: 375x500, fondo transparente,
frasco recortado, misma altura y apoyado en la misma base.
Además guarda una versión grande (1200x1600) en hd/ para el contenido de Instagram.
Si la imagen no tiene transparencia, le saca el fondo con rembg."""
import subprocess
import sys
from pathlib import Path
from PIL import Image

W, H = 375, 500          # lienzo final
TOP, BASE = 16, 486      # margen superior y línea de apoyo
MAX_W = 345              # ancho máximo del frasco
HD = 3.2                 # la versión grande es 3,2 veces la web: 1200x1600


def quitar_fondo(im):
    try:
        from rembg import remove
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rembg[cpu]"], check=True)
        from rembg import remove
    return remove(im)


def encajar(im, esc_lienzo):
    w, h = round(W * esc_lienzo), round(H * esc_lienzo)
    top, base, max_w = TOP * esc_lienzo, BASE * esc_lienzo, MAX_W * esc_lienzo
    esc = min((base - top) / im.height, max_w / im.width)
    chico = im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)
    lienzo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lienzo.alpha_composite(chico, ((w - chico.width) // 2, round(base) - chico.height))
    return lienzo, esc


def normalizar(src, nombre, out_dir, solo_webp=False):
    im = Image.open(src).convert("RGBA")
    if im.getchannel("A").getextrema()[0] == 255:  # sin transparencia
        im = quitar_fondo(im)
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
