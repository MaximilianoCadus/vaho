"""Genera catalogo.pdf a partir de la misma página web (versión de impresión)."""
import functools
import os
import http.server
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent


def main():
    class Silencioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Silencioso, directory=str(RAIZ))
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pagina = navegador.new_page()
            if os.environ.get("VAHO_SIN_FUENTES"):  # pruebas sin internet
                pagina.route("**/*", lambda r: r.abort() if "fonts.g" in r.request.url else r.continue_())
            pagina.goto("http://127.0.0.1:8765/index.html", wait_until="domcontentloaded")
            pagina.wait_for_selector("body[data-listo='1']", timeout=30000)
            # En la web las fotos cargan al bajar (lazy); para el PDF se fuerzan todas
            pagina.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
            # Espera fuentes e imágenes, pero nunca más de 30 segundos
            pagina.evaluate("""Promise.race([
                Promise.all([document.fonts.ready,
                             ...[...document.images].map(i => i.decode().catch(() => null))]),
                new Promise(r => setTimeout(r, 30000))])""")
            faltan = pagina.evaluate("[...document.images].filter(i => !i.complete || !i.naturalWidth).length")
            if faltan:
                print(f"Aviso: {faltan} imágenes no cargaron")
            pagina.emulate_media(media="print")
            pagina.pdf(path=str(RAIZ / "catalogo.pdf"), format="A4", print_background=True,
                       prefer_css_page_size=True)
            navegador.close()
    finally:
        servidor.shutdown()
    print("PDF generado: catalogo.pdf")


if __name__ == "__main__":
    main()
