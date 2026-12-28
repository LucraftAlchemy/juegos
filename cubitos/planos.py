#!/usr/bin/env python3
"""Revisa planos de cubitos, dibuja una vista previa y arma la página paso a paso.

  python3 cubitos/planos.py               revisa todos los planos y arma public/cubitos/index.html
  python3 cubitos/planos.py nuevo.json    revisa solo ese y dibuja su vista; no toca la página

Opciones:
  --vistas CARPETA      dónde dejar las vistas previas PNG (por defecto /tmp/cubitos)
  --pagina ARCHIVO      arma la página en otro lugar, con los planos indicados
  --inventario ARCHIVO  otro inventario
  --iman N              cubitos seguidos que aguantan colgando de lado: 0, 1 o 2 (por defecto, el del inventario)

Si un plano tiene errores, no se arma la página y el programa termina con código 1.
"""
import argparse, json, re, sys, unicodedata
from collections import Counter, deque
from html import escape
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FICHA = re.compile(r"^([A-ZÑ][a-zñ])([v^<>|\-]?)$")
PASO = {"v": (0, 1), "^": (0, -1), "<": (-1, 0), ">": (1, 0)}
MIRA = {"v": "al frente", "^": "atrás", "<": "a la izquierda", ">": "a la derecha"}
LADOS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "plan"


def lugar(x, y, z=None):
    """Nombre de una casilla como se ve en el plano: fila con letra, columna con numero."""
    casilla = f"{chr(65 + y)}{x + 1}"
    return casilla if z is None else f"nivel {z + 1}, {casilla}"


def leer_json(ruta):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"No encuentro {ruta}")
    except json.JSONDecodeError as e:
        sys.exit(f"{ruta}: JSON mal escrito en la línea {e.lineno}, columna {e.colno}: {e.msg}")


def leer_inventario(ruta):
    datos = leer_json(ruta)
    piezas = {}
    for p in datos["piezas"]:
        if not FICHA.match(p["clave"]):
            sys.exit(f"Inventario: la clave {p['clave']!r} debe ser una mayúscula y una minúscula.")
        if p["clave"] in piezas:
            sys.exit(f"Inventario: la clave {p['clave']} está repetida.")
        piezas[p["clave"]] = p
    for p in piezas.values():
        for otra in p.get("cambia", []):
            if otra not in piezas or otra == p["clave"]:
                sys.exit(f"Inventario: {p['clave']} no se puede cambiar por {otra!r}.")
    return piezas, datos.get("iman", 1)


def leer_plan(ruta, piezas):
    """Convierte los mapas en {(x, y, z): (clave, giro)} y junta los errores de escritura."""
    plan = leer_json(ruta)
    err, cubos, medida = [], {}, None
    for z, nivel in enumerate(plan["niveles"]):
        filas = [f.split() for f in nivel["mapa"]]
        anchos = {len(f) for f in filas}
        if len(anchos) != 1:
            det = ", ".join(f"{chr(65 + i)}={len(f)}" for i, f in enumerate(filas))
            err.append(f"nivel {z + 1}: las filas no miden lo mismo ({det}).")
            continue
        esta = (len(filas[0]), len(filas))
        medida = medida or esta
        if esta != medida:
            err.append(f"nivel {z + 1}: mide {esta[0]} × {esta[1]} y el primero mide {medida[0]} × {medida[1]}.")
            continue
        for y, fila in enumerate(filas):
            for x, ficha in enumerate(fila):
                if ficha == ".":
                    continue
                m = FICHA.match(ficha)
                if not m or m[1] not in piezas:
                    err.append(f"{lugar(x, y, z)}: no conozco la pieza {ficha!r}.")
                    continue
                clave, giro = m[1], m[2]
                tipo = piezas[clave]["tipo"]
                if tipo == "cara" and giro not in PASO:
                    err.append(f"{lugar(x, y, z)}: a {clave} le falta hacia dónde mira (v ^ < >).")
                elif tipo == "tronco" and giro not in ("", "-", "|"):
                    err.append(f"{lugar(x, y, z)}: {clave} solo acepta nada (parado), - o |.")
                elif tipo in ("libre", "arriba") and giro:
                    err.append(f"{lugar(x, y, z)}: {clave} no lleva giro.")
                cubos[x, y, z] = (clave, giro)
    if medida and (medida[0] > 26 or medida[1] > 26):
        err.append("El plano pasa de 26 casillas por lado.")
    return plan, cubos, medida or (0, 0), err


def apoyos(cubos):
    """Distancia al apoyo: 0 = tiene un cubito (o la mesa) debajo; 1 = pegado de lado a uno de esos;
    2 = pegado a uno de 1, etc. Los que no llegan a nada quedan en None (flotan)."""
    dist = {c: 0 for c in cubos if c[2] == 0 or (c[0], c[1], c[2] - 1) in cubos}
    cola = deque(dist)
    while cola:
        x, y, z = cola.popleft()
        for dx, dy in LADOS:
            v = (x + dx, y + dy, z)
            if v in cubos and v not in dist:
                dist[v] = dist[x, y, z] + 1
                cola.append(v)
    return {c: dist.get(c) for c in cubos}


def ladeados(cubos):
    """Grupos unidos arriba del piso cuyo peso cae fuera de su base: se pueden ladear."""
    arriba = {c for c in cubos if c[2] > 0}
    vistos, malos = set(), []
    for inicio in arriba:
        if inicio in vistos:
            continue
        grupo, cola = [], deque([inicio])
        vistos.add(inicio)
        while cola:
            x, y, z = c = cola.popleft()
            grupo.append(c)
            for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                v = (x + d[0], y + d[1], z + d[2])
                if v in arriba and v not in vistos:
                    vistos.add(v)
                    cola.append(v)
        base = [c for c in grupo if c[2] == 1]
        if not base:
            continue
        for eje in (0, 1):
            centro = sum(c[eje] for c in grupo) / len(grupo)
            if not min(c[eje] for c in base) - .5 <= centro <= max(c[eje] for c in base) + .5:
                malos.append(min(base))
                break
    return malos


def revisar(plan, cubos, medida, piezas, iman):
    err, avi = [], []
    usa = Counter(c for c, _ in cubos.values())
    for clave, n in usa.items():
        hay = piezas[clave]["hay"]
        if n > hay:
            otras = sorted(((p["hay"] - usa[k], p["nombre"]) for k, p in piezas.items()
                            if p["tipo"] in ("libre", "arriba", "tronco") and p["hay"] - usa[k] >= n - hay), reverse=True)
            sirve = ", ".join(f"{b} ({a} libres)" for a, b in otras[:3]) or "ninguna alcanza"
            err.append(f"{piezas[clave]['nombre']}: usa {n} y hay {hay}, faltan {n - hay}. Para cambiarlas: {sirve}.")
    dist = apoyos(cubos)
    for c in sorted(cubos, key=lambda c: (c[2], c[1], c[0])):
        clave, giro = cubos[c]
        x, y, z = c
        if dist[c] is None:
            err.append(f"{lugar(x, y, z)}: {clave} flota, no toca nada abajo ni a los lados.")
        elif dist[c] > iman:
            err.append(f"{lugar(x, y, z)}: {clave} cuelga a {dist[c]} cubitos del apoyo y el límite es {iman}.")
        if giro in PASO:
            dx, dy = PASO[giro]
            if (x + dx, y + dy, z) in cubos:
                avi.append(f"{lugar(x, y, z)}: la cara de {clave} mira {MIRA[giro]} y ahí hay otro cubito que la tapa.")
            elif clave == "Pu" and z:
                piso = cubos.get((x + dx, y + dy, z - 1))
                if not piso or piso[0] == "Ag":
                    avi.append(f"{lugar(x, y, z)}: al salir por la puerta no hay piso firme.")
    for x, y, z in ladeados(cubos):
        avi.append(f"{lugar(x, y, z)}: lo que se levanta aquí pesa más de un lado y se puede ladear.")
    return usa, dist, err, avi


def informe(plan, cubos, medida, piezas, usa, dist, err, avi):
    alto = max((c[2] for c in cubos), default=-1) + 1
    print(f"\n=== {plan['nombre']} · base {medida[0]} × {medida[1]} · {alto} niveles · {len(cubos)} cubitos ===")
    for z, nivel in enumerate(plan["niveles"]):
        n = Counter(cubos[c][0] for c in cubos if c[2] == z)
        cuelgan = sum(1 for c in cubos if c[2] == z and dist and dist.get(c))
        lista = ", ".join(f"{v} {k}" for k, v in n.most_common())
        print(f"  Nivel {z + 1} ({sum(n.values())}): {lista}" + (f" · {cuelgan} cuelgan de lado" if cuelgan else ""))
    if usa:
        print("  Usa/hay: " + ", ".join(f"{k} {usa[k]}/{p['hay']}" for k, p in piezas.items() if usa[k]))
        print("  Libres: " + ", ".join(f"{k} {p['hay'] - usa[k]}" for k, p in piezas.items() if p["hay"] > usa[k]))
        tapados = sum(all((x + a, y + b, z + c) in cubos for a, b, c in
                          ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))) and (z == 0 or (x, y, z - 1) in cubos)
                      for x, y, z in cubos)
        print(f"  Cubitos que no se ven por ningún lado: {tapados}")
    for e in err:
        print("  ERROR  " + e)
    for a in avi:
        print("  AVISO  " + a)
    print("  " + ("LISTO" if not err else "NO ESTÁ LISTO") + f": {len(err)} errores, {len(avi)} avisos")


# ---------- vista previa ----------

def girar(cubos, medida, k):
    w, d = medida
    vuelta = {0: "v<^>", 1: "<^>v", 2: "^>v<", 3: ">v<^"}[k]
    cambia = dict(zip("v<^>", vuelta))
    sale = {}
    for (x, y, z), (clave, giro) in cubos.items():
        p = [(x, y), (d - 1 - y, x), (w - 1 - x, d - 1 - y), (y, w - 1 - x)][k]
        if giro in cambia:
            giro = cambia[giro]
        elif k % 2 and giro in "-|" and giro:
            giro = "|" if giro == "-" else "-"
        sale[p[0], p[1], z] = (clave, giro)
    return sale, (w, d) if k % 2 == 0 else (d, w)


def vista(plan, cubos, medida, piezas, dist, ruta):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("  (sin Pillow no hay vista previa: pip install pillow)")
        return
    try:
        letra = ImageFont.load_default(size=13)
        titulo = ImageFont.load_default(size=22)
    except TypeError:
        letra = titulo = ImageFont.load_default()

    def rgb(h, f=1.0):
        return tuple(min(255, int(int(h[i:i + 2], 16) * f)) for i in (1, 3, 5))

    alto = max(c[2] for c in cubos) + 1
    s, a, b = 26, 22, 12
    lado = sum(medida)
    ancho_iso, alto_iso = lado * a + 40, lado * b + alto * s + 50

    def iso(k):
        im = Image.new("RGB", (ancho_iso, alto_iso), "#dbeefa")
        dr = ImageDraw.Draw(im)
        c2, (w, d) = girar(cubos, medida, k)

        def pt(x, y, z):
            return (20 + (x - y + d) * a, 30 + (x + y) * b + (alto - z) * s)
        for (x, y, z), (clave, giro) in sorted(c2.items(), key=lambda t: (t[0][2], t[0][0] + t[0][1])):
            col = piezas[clave]["color"]
            borde = rgb(col, .55)
            anillo = "#ecdcae" if piezas[clave]["tipo"] == "tronco" else None
            caras = []
            if (x, y, z + 1) not in c2:
                caras.append((anillo if anillo and not giro else col, 1.06, [pt(x, y, z + 1), pt(x + 1, y, z + 1), pt(x + 1, y + 1, z + 1), pt(x, y + 1, z + 1)], "t"))
            tierra = "#6f4526" if clave == "Pa" else None
            if (x, y + 1, z) not in c2:
                caras.append((anillo if anillo and giro == "|" else tierra or col, .9, [pt(x, y + 1, z + 1), pt(x + 1, y + 1, z + 1), pt(x + 1, y + 1, z), pt(x, y + 1, z)], "v"))
            if (x + 1, y, z) not in c2:
                caras.append((anillo if anillo and giro == "-" else tierra or col, .74, [pt(x + 1, y + 1, z + 1), pt(x + 1, y, z + 1), pt(x + 1, y, z), pt(x + 1, y + 1, z)], ">"))
            for color, luz, puntos, cual in caras:
                dr.polygon(puntos, fill=rgb(color, luz), outline=borde)
                if cual == giro or (clave == "Ve" and cual != "t"):
                    mx, my = sum(p[0] for p in puntos) / 4, sum(p[1] for p in puntos) / 4
                    dr.text((mx, my), clave, font=letra, fill="black", anchor="mm")
        return im

    q, por_fila = 25, 4
    pw, ph = medida[0] * q + 40, medida[1] * q + 56
    filas = -(-alto // por_fila)
    total = Image.new("RGB", (max(ancho_iso * 2, pw * por_fila) + 20, 40 + alto_iso + filas * ph + 10), "white")
    dt = ImageDraw.Draw(total)
    dt.text((12, 8), f"{slug(plan['nombre'])}: frente y derecha / detras e izquierda", font=titulo, fill="black")
    total.paste(iso(0), (5, 40))
    total.paste(iso(2), (15 + ancho_iso, 40))
    for z in range(alto):
        ox, oy = 28 + (z % por_fila) * pw, 40 + alto_iso + 34 + (z // por_fila) * ph
        dt.text((ox, oy - 30), f"Nivel {z + 1}", font=letra, fill="black")
        for y in range(medida[1]):
            dt.text((ox - 14, oy + y * q + 5), chr(65 + y), font=letra, fill="#666666")
            for x in range(medida[0]):
                if y == 0:
                    dt.text((ox + x * q + 8, oy - 15), str(x + 1), font=letra, fill="#666666")
                caja = [ox + x * q, oy + y * q, ox + (x + 1) * q, oy + (y + 1) * q]
                c = cubos.get((x, y, z))
                if c:
                    dt.rectangle(caja, fill=rgb(piezas[c[0]]["color"]), outline="#555555")
                    if dist.get((x, y, z)):
                        dt.rectangle([caja[0] + 2, caja[1] + 2, caja[2] - 2, caja[3] - 2], outline="#ff0000", width=2)
                    dt.text((caja[0] + q / 2, caja[1] + q / 2), c[0] + c[1], font=letra, fill="black", anchor="mm")
                else:
                    dt.rectangle(caja, outline="#dddddd")
    total.save(ruta)
    print(f"  Vista previa: {ruta}")


# ---------- pagina ----------

def pagina(planes, piezas, ruta):
    datos = {"titulo": "Arma con Cubitos", "casa": "../", "api": "/api/cubitos",
             "piezas": {k: {c: p[c] for c in ("nombre", "varios", "color", "tipo", "cambia", "como", "hay") if c in p} for k, p in piezas.items()},
             "planes": []}
    for plan, cubos, medida, dist in sorted(planes, key=lambda p: len(p[1])):  # los más chicos primero
        datos["planes"].append({
            "id": slug(plan["nombre"]), "nombre": plan["nombre"], "resumen": plan.get("resumen", ""),
            "dificultad": plan.get("dificultad", ""), "ancho": medida[0], "fondo": medida[1],
            "niveles": [{"titulo": n.get("titulo", f"Nivel {z + 1}"), "nota": n.get("nota", "")} for z, n in enumerate(plan["niveles"])],
            "cubos": [[x, y, z, c, g, dist[x, y, z]] for (x, y, z), (c, g) in sorted(cubos.items(), key=lambda t: (t[0][2], t[0][1], t[0][0]))]})
    html = (AQUI / "visor.html").read_text(encoding="utf-8").replace("__TITULO__", escape(datos["titulo"]))
    html = html.replace("__DATOS__", json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(html, encoding="utf-8")
    print(f"\nPágina: {ruta} ({len(planes)} planos)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    ap.add_argument("planes", nargs="*", help=argparse.SUPPRESS)
    ap.add_argument("--vistas", default="/tmp/cubitos", help=argparse.SUPPRESS)
    ap.add_argument("--pagina", help=argparse.SUPPRESS)
    ap.add_argument("--inventario", default=str(AQUI / "inventario.json"), help=argparse.SUPPRESS)
    ap.add_argument("--iman", type=int, choices=(0, 1, 2), help=argparse.SUPPRESS)
    op = ap.parse_args()
    piezas, iman = leer_inventario(op.inventario)
    iman = iman if op.iman is None else op.iman
    rutas = op.planes or sorted((AQUI / "planos").glob("*.json"))
    destino = op.pagina or (None if op.planes else AQUI.parent / "public" / "cubitos" / "index.html")
    vistas = Path(op.vistas)
    vistas.mkdir(parents=True, exist_ok=True)
    listos, mal, ids = [], False, set()
    for ruta in rutas:
        plan, cubos, medida, err = leer_plan(ruta, piezas)
        usa, dist, avi = Counter(), {}, []
        if not err:
            usa, dist, err, avi = revisar(plan, cubos, medida, piezas, iman)
        if slug(plan["nombre"]) in ids | {"elegir", "sobras", "jugador", "jugadores"}:
            err.append("Ese nombre ya está ocupado.")
        ids.add(slug(plan["nombre"]))
        informe(plan, cubos, medida, piezas, usa, dist, err, avi)
        if usa:
            vista(plan, cubos, medida, piezas, dist, vistas / f"{slug(plan['nombre'])}.png")
        mal = mal or bool(err)
        listos.append((plan, cubos, medida, dist))
    if mal:
        sys.exit("\nHay errores: corrígelos y vuelve a correr. No se armó la página.")
    if destino:
        pagina(listos, piezas, destino)


if __name__ == "__main__":
    main()
