# VAHO · Catálogo web

Catálogo de decants y botellas de VAHO, publicado con GitHub Pages.

## Cómo se actualiza

1. Los datos salen de la planilla **VAHO - Precios** (pestaña *Catálogo*, publicada como CSV).
2. Cada 30 minutos, el workflow `Actualizar catálogo` (`.github/workflows/actualizar.yml`):
   - lee la planilla (`scripts/build.py`),
   - descarga y normaliza las fotos nuevas de los decants (columna *Foto (link)*): 375×500, fondo transparente, misma altura,
   - regenera `data/catalogo.json` y `catalogo.pdf` si algo cambió,
   - guarda los cambios, y GitHub Pages publica la nueva versión.
3. También se puede correr a mano desde la pestaña **Actions → Actualizar catálogo → Run workflow**.

## Archivos

- `index.html`, `assets/`: la página.
- `config.json`: link de la planilla publicada, WhatsApp, Instagram y descuentos de los sets (`sets`: desde cuántos decants y qué porcentaje).
- `assets/compartir.jpg`: imagen que aparece al compartir el link.
- `decants/<perfume>/`: página de cada decant, generada por `scripts/fichas.py` a partir de `index.html` (no editar a mano). La imagen para compartir está en `assets/compartir/`.
- `marcas/<marca>/` y `perfumes-arabes/`: páginas por marca, generadas por `scripts/marcas.py` (no editar a mano). Para sumar una, agregarla en `PAGINAS` y en el pie de `index.html`.
- `https://vaho.com.ar/#elegir`: abre directo la guía "¿No sabés cuál elegir?".
- `data/catalogo.json`: datos generados (no editar a mano).
- `fotos/`: fotos normalizadas de los decants. `fotos/origen.json` guarda de qué link salió cada una.
- `catalogo.pdf`: versión PDF, generada desde la misma página.
