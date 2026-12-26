#!/usr/bin/env python3
"""Recorre la página Arma con Cubitos como en tablet, computadora y celular, antes de publicar.

  python3 cubitos/prueba.py            revisa public/cubitos/ y deja fotos en /tmp/cubitos/pantallas

Necesita Playwright y Chrome. Revisa que no haya errores, que nada se salga de lado y que las piezas
de cada nivel sumen el total. Termina con código 1 si algo falla.
"""
import functools, http.server, os, shutil, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

PUBLICO = Path(__file__).resolve().parent.parent / "public"
FOTOS = Path("/tmp/cubitos/pantallas")
TAMANOS = {"tablet-acostada": (1180, 820), "tablet-parada": (820, 1180), "computadora": (1280, 720), "celular": (390, 844)}


class Callado(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def numeros(pag, donde):
    return sum(int(t) for t in pag.eval_on_selector_all(donde, "a => a.map(x => x.textContent)"))


def main():
    FOTOS.mkdir(parents=True, exist_ok=True)
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Callado, directory=PUBLICO))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    liga = f"http://127.0.0.1:{servidor.server_port}/"
    chrome = next((r for r in map(shutil.which, ("google-chrome", "chromium", "chromium-browser")) if r), None)
    fallas = []
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"] if os.geteuid() == 0 else [])
        for nombre, (w, h) in TAMANOS.items():
            pag = nav.new_page(viewport={"width": w, "height": h})
            pag.on("pageerror", lambda e, n=nombre: fallas.append(f"{n}: {e}"))

            def ancho(paso, n=nombre, pag=pag):
                if pag.evaluate("document.documentElement.scrollWidth > innerWidth"):
                    fallas.append(f"{n}, {paso}: algo se sale de lado")
            pag.goto(liga)
            if not pag.locator('a[href="cubitos/"]').count():
                fallas.append("la portada no tiene la tarjeta de cubitos")
            pag.goto(liga + "cubitos/")
            ancho("elegir")
            pag.screenshot(path=FOTOS / f"{nombre}-elegir.png")
            planes = pag.eval_on_selector_all("#lista a", "a => a.map(x => x.getAttribute('href'))")
            for liga_plan in planes:
                pag.goto(liga + "cubitos/" + liga_plan)
                pag.click('#pasos [data-p="0"]')
                total, suma, pasos = numeros(pag, ".lista b"), 0, pag.locator("#pasos button").count()
                for paso in range(1, pasos):
                    pag.click("#sigue")
                    ancho(f"{liga_plan} paso {paso}")
                    if paso < pasos - 1:
                        piezas = numeros(pag, ".fichas b")
                        suma += piezas
                        if piezas != pag.locator("[data-c]").count():
                            fallas.append(f"{liga_plan} nivel {paso}: la lista no coincide con el plano")
                    if paso in (1, pasos // 2):
                        pag.screenshot(path=FOTOS / f"{nombre}-{liga_plan[1:]}-{paso}.png")
                if suma != total:
                    fallas.append(f"{liga_plan}: los niveles suman {suma} y el total dice {total}")
            pag.close()
        nav.close()
    servidor.shutdown()
    fallas = list(dict.fromkeys(fallas))
    print("\n".join("FALLA  " + f for f in fallas) or f"BIEN: {len(planes)} planos en {len(TAMANOS)} tamaños. Fotos en {FOTOS}")
    sys.exit(bool(fallas))


if __name__ == "__main__":
    main()
