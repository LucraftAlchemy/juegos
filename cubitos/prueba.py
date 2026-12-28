#!/usr/bin/env python3
"""Recorre la página Arma con Cubitos como en tablet, computadora y celular, antes de publicar.

  python3 cubitos/prueba.py            revisa public/cubitos/ y deja fotos en /tmp/cubitos/pantallas

Necesita Playwright y Chrome. Revisa que no haya errores, que nada se salga de lado, que las piezas de cada nivel
sumen el total, que «con lo que sobra» nunca ofrezca algo que no alcanza y que el avance de un jugador pase de un
aparato a otro. Termina con código 1 si algo falla.
"""
import functools, http.server, json, os, shutil, sys, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PUBLICO = Path(__file__).resolve().parent.parent / "public"
FOTOS = Path("/tmp/cubitos/pantallas")
TAMANOS = {"tablet-acostada": (1180, 820), "tablet-parada": (820, 1180), "computadora": (1280, 720), "celular": (390, 844)}

# Con cualquier cosa armada (hasta tres a la vez), lo que ofrece la página tiene que alcanzar y conservar su forma
SOBRAS = """() => {
  const {L, P, uso, adaptar, conCambios, tercias} = cubitos, K = Object.keys(P), mal = new Set(), grupos = [[]];
  L.forEach((_, a) => { grupos.push([a]); for (let b = 0; b < a; b++) { grupos.push([a, b]); for (let c = 0; c < b; c++) grupos.push([a, b, c]); } });
  for (const g of grupos) {
    const hay = Object.fromEntries(K.map(k => [k, P[k].hay])), armado = g.map(i => L[i].nombre).join(' + ') || 'nada', exactas = [];
    for (const i of g) for (const [k, c] of Object.entries(uso(L[i]))) hay[k] -= c;
    if (K.some(k => hay[k] < 0)) continue;
    L.forEach((p, i) => {
      const m = g.includes(i) ? null : adaptar(p, hay); if (!m) return;
      if (!m.length) exactas.push(p);
      const v = conCambios(p, m), u = uso(v);
      if (K.some(k => u[k] > hay[k])) mal.add(`con ${armado}, no alcanza para ${p.nombre}`);
      if (v.cubos.length !== p.cubos.length || v.cubos.some((c, j) => c.slice(0, 3).join() !== p.cubos[j].slice(0, 3).join())) mal.add(`${p.nombre} pierde su forma con los cambios`);
    });
    for (const t of tercias(exactas, hay)) {
      const u = {}; for (const p of t) for (const [k, c] of Object.entries(uso(p))) u[k] = (u[k] || 0) + c;
      if (K.some(k => u[k] > hay[k])) mal.add(`con ${armado}, no caben juntas ${t.map(p => p.nombre).join(', ')}`);
    }
  }
  return [...mal].slice(0, 8);
}"""


class Servidor(http.server.SimpleHTTPRequestHandler):
    """Sirve public/ y hace las veces de functions/api/cubitos.js: gana lo más reciente y lo terminado no se borra."""
    jugadores = {}

    def log_message(self, *a):
        pass

    def do_POST(self):
        p = json.loads(self.rfile.read(int(self.headers["content-length"])))
        clave, crear = p["jugador"].strip().lower(), bool(p.get("crear"))
        existe = clave in self.jugadores or crear
        suyos = self.jugadores.setdefault(clave, {}) if existe else {}
        for plan, d in (p.get("planes") or {}).items() if existe else ():
            antes = suyos.get(plan, {"t": 0})
            suyos[plan] = {**(d if d["t"] >= antes["t"] else antes), "listo": bool(d.get("listo") or antes.get("listo"))}
        r = json.dumps({"existe": existe, "id": clave, "nombre": clave.title(), "planes": suyos, "ahora": int(time.time() * 1000)}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(r)))
        self.end_headers()
        self.wfile.write(r)


def numeros(pag, donde):
    return sum(int(t) for t in pag.eval_on_selector_all(donde, "a => a.map(x => x.textContent)"))


def con_lo_que_sobra(nav, liga, planes, fallas):
    pag = nav.new_page(viewport={"width": 820, "height": 1180})
    pag.on("pageerror", lambda e: fallas.append(f"con lo que sobra: {e}"))
    pag.goto(liga)
    fallas += pag.evaluate(SOBRAS)
    pag.goto(liga + planes[0])
    pag.click("#pasos button:last-child")
    pag.click("#otra")
    pag.wait_for_selector("#alcanza a")
    if pag.locator("#armados [aria-pressed=true]").count() != 1:
        fallas.append("al terminar un plano no queda marcado en «con lo que sobra»")
    pag.click("#alcanza a")
    pag.wait_for_timeout(300)
    if not pag.locator("#armar").is_visible() or pag.get_attribute("#volver", "href") != "#sobras":
        fallas.append("«con lo que sobra» no abre el plano que ofrece")


def jugador_en_dos_aparatos(nav, liga, planes, fallas):
    """La tablet ya tenía algo guardado sin nombre; al entrar con nombre, el celular lo ve, y lo del celular llega a la tablet."""
    tablet, celular = (nav.new_context(viewport={"width": w, "height": h}).new_page() for w, h in ((820, 1180), (390, 844)))
    for n, pag in (("tablet", tablet), ("celular", celular)):
        pag.on("pageerror", lambda e, n=n: fallas.append(f"jugador en {n}: {e}"))
        pag.goto(liga)
    estrella = lambda pag: pag.locator(f'#lista a[href="{planes[0]}"] .ya').is_visible()
    tablet.goto(liga + planes[0])
    tablet.click("#pasos button:last-child")
    tablet.goto(liga + "#jugador")
    tablet.fill("#nombre", "prueba")
    tablet.click("#entrar button")
    tablet.click("[data-crea]")
    tablet.click("[data-mias]")
    tablet.wait_for_timeout(500)
    if not estrella(tablet):
        fallas.append("al poner nombre se pierde lo que ya estaba armado en el aparato")
    celular.goto(liga + "#jugador")
    celular.fill("#nombre", "PRUEBA")
    celular.click("#entrar button")
    celular.wait_for_selector("#elegir:not([hidden])")
    if not estrella(celular):
        fallas.append("el celular no ve lo que el jugador armó en la tablet")
    celular.goto(liga + planes[1])
    celular.click("#sigue")
    celular.locator("[data-c]").first.click()
    celular.wait_for_timeout(1800)
    tablet.reload()
    tablet.wait_for_timeout(500)
    tablet.goto(liga + planes[1])
    if tablet.locator('#pasos [data-p="1"][aria-current]').count() != 1 or tablet.locator('.hoja path[stroke="#2E9E4F"]').count() != 1:
        fallas.append("la tablet no sigue donde se quedó el celular")


def main():
    FOTOS.mkdir(parents=True, exist_ok=True)
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Servidor, directory=PUBLICO))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    portada = f"http://127.0.0.1:{servidor.server_port}/"
    liga = portada + "cubitos/"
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
            pag.goto(portada)
            if not pag.locator('a[href="cubitos/"]').count():
                fallas.append("la portada no tiene la tarjeta de cubitos")
            for pantalla in ("elegir", "sobras", "jugador"):
                pag.goto(f"{liga}#{pantalla}")
                ancho(pantalla)
                pag.screenshot(path=FOTOS / f"{nombre}-{pantalla}.png")
            planes = pag.eval_on_selector_all("#lista a", "a => a.map(x => x.getAttribute('href'))")
            for liga_plan in planes:
                pag.goto(liga + liga_plan)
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
        con_lo_que_sobra(nav, liga, planes, fallas)
        jugador_en_dos_aparatos(nav, liga, planes, fallas)
        nav.close()
    servidor.shutdown()
    fallas = list(dict.fromkeys(fallas))
    print("\n".join("FALLA  " + f for f in fallas) or f"BIEN: {len(planes)} planos en {len(TAMANOS)} tamaños, lo que sobra y jugadores. Fotos en {FOTOS}")
    sys.exit(bool(fallas))


if __name__ == "__main__":
    main()
