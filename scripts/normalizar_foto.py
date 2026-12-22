"""Normaliza fotos de frascos al estándar VAHO: 375x500, fondo transparente,
frasco recortado, misma altura y apoyado en la misma base.
Si la imagen no tiene transparencia, le saca el fondo con rembg."""
import subprocess
import sys
from pathlib import Path
from PIL import Image

W, H = 375, 500          # lienzo final
TOP, BASE = 16, 486      # margen superior y línea de apoyo
MAX_W = 345              # ancho máximo del frasco


def quitar_fondo(im):
    try:
        from rembg import remove
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rembg[cpu]"], check=True)
        from rembg import remove
    return remove(im)


def normalizar(src, nombre, out_dir, solo_webp=False):
    im = Image.open(src).convert("RGBA")
    if im.getchannel("A").getextrema()[0] == 255:  # sin transparencia
        im = quitar_fondo(im)
    mask = im.getchannel("A").point(lambda a: 255 if a > 8 else 0)
    im = im.crop(mask.getbbox())
    esc = min((BASE - TOP) / im.height, MAX_W / im.width)
    im = im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)
    lienzo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lienzo.alpha_composite(im, ((W - im.width) // 2, BASE - im.height))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    lienzo.save(out / f"{nombre}.webp", quality=88, method=6)
    if not solo_webp:
        lienzo.save(out / f"{nombre}.png")
    return out / f"{nombre}.webp"


if __name__ == "__main__":
    print(normalizar(sys.argv[1], sys.argv[2], sys.argv[3]))
