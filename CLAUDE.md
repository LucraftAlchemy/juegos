# Juegos de Lucas — juegos.lucraft.com.mx

Sitio estático de juegos de ocio para Lucas (7 años). Cloudflare Pages publica la carpeta `public/` automáticamente después de cada `git push` a `main` (1 o 2 minutos), junto con las funciones de `functions/` (hoy solo una: el avance de los cubitos).

## Estructura

- `public/index.html` — portada con una tarjeta por juego (la más nueva primero).
- `public/<juego>/index.html` — cada juego en su carpeta (minúsculas, sin acentos, con guiones), con una casita `href="../"` para regresar a la portada.
- `public/pokedex/` — Pokédex con 3 modos: 📖 Pokédex (favoritos, evoluciones, debilidades), ❓ ¿Quién es ese Pokémon? (por silueta o por sonido) y 🎵 Música (canción con los cries + batería Básica/Rock/Fiesta e instrumentos de fondo sintetizados: bajo, guitarra, piano, campanitas; volumen). Búsqueda por voz 🎤 (Web Speech API, es-MX o en-US) en los tres modos. Selector de idioma Español / English en el encabezado (ES por defecto; se guarda en `localStorage["dexLang"]`): todos los textos, la voz, el micrófono y los nombres de tipos, estadísticas y formas están en el diccionario `I18N` del script; al agregar texto nuevo hay que ponerlo en los dos idiomas. Usa PokeAPI y sprites/cries de GitHub (necesita internet).
- `public/bloques/` — Aventura de Bloques: decenas (rojo), centenas (amarillo) y unidades (azul) con un compañero Pokémon que habla.
- `public/comun/` — `juegos.js` y `juegos.css` compartidos por memorama y laberinto: los 15 Pokémon favoritos, sonido (cries, voz es-MX, efectos), progreso, récords, ventanas, medallas y confeti. Guarda en `localStorage["lucraft.juegos"]`.
  - Progreso: Pokémon liberados en el laberinto (en el orden `ORDEN`, Pikachu desde el inicio) y la mejor medalla por nivel (15 del laberinto, 3 del memorama).
  - Código de guardado de 10 caracteres (`XXXXX-XXXXX`, sin I/L/O/U, con verificación): lleva liberados y medallas a otro dispositivo; al cargarlo se combina con lo que ya hay. Los récords (top 10 con nombre) se quedan en cada dispositivo.
- `public/memorama/` — Memorama de 3, 6 o 12 pares con los Pokémon que Lucas elige. Cartas holográficas (capas arcoíris, brillitos y reflejo que siguen al dedo/mouse, o a la inclinación del iPad con «📱 Mover cartas»). Cry al voltear, combos, medalla por intentos y récords.
- `public/laberinto/` — Laberinto aleatorio en canvas: 15 niveles de aventura y juego libre (Chico, Mediano, Grande, Gigante, Sorpresa). Pokémon corriendo con sprites animados de PMD Sprite Collab (CC BY-NC 4.0, se cargan desde GitHub; tamaños de cuadro en `SPR`). Se controla deslizando el dedo, tocando o con flechas/WASD. Poké Balls por el camino, llave 🔑 opcional que abre una zona de piedra: adentro se libera el siguiente Pokémon (si ya están todos, Master Ball). Si el laberinto no cabe, la cámara sigue al Pokémon y 🗺️ muestra todo.
- `public/cubitos/` — Arma con Cubitos: planos paso a paso para armar con sus cubitos magnéticos de verdad (298 piezas). **La página se genera, no se edita a mano.** Todo lo suyo vive en `cubitos/` (fuera de `public/`):
  - `cubitos/inventario.json` — las piezas que hay. `iman` es cuántos cubitos seguidos aguantan colgando de lado; con 1 ya se armó la cabaña completa. `cambia` es con qué se puede suplir cada pieza en «con lo que sobra», de la mejor a la peor opción.
  - `cubitos/planos/NN-nombre.json` — un archivo por construcción. En la página salen de menor a mayor número de cubitos, y los ya terminados llevan ⭐. Cada nivel es un mapa visto desde arriba (primera fila = atrás, última = frente) con fichas como `Pa`, `Tr-` o `Puv`.
  - `cubitos/visor.html` — la plantilla: estilo, texturas y código de la página.
  - `cubitos/planos.py` — `python3 cubitos/planos.py` revisa todos los planos (piezas que alcanzan, cubitos que flotan o cuelgan de más, caras tapadas), dibuja vistas previas en `/tmp/cubitos` y arma `public/cubitos/index.html`. Con un archivo, revisa solo ese.
  - `cubitos/prueba.py` — recorre la página en tablet, computadora y celular. Córrelo antes de cada push que toque los cubitos.
  - **Lo que prefieren:** planos chicos y fáciles, de 25 a 70 cubitos; pocos grandes. Trucos que gustan: un tronco acostado hace de ojo, llanta o nariz (se ven los anillos), y las piezas con cara sirven de cabeza o de faros.
  - Pantallas: `#elegir` (la lista), `#<plano>`, `#sobras` y `#jugador`; esos nombres no pueden ser de un plano. No cambies el `nombre` de un plano publicado: de ahí sale su liga y lo guardado.
  - **Con lo que sobra** (`#sobras`): se marca lo que ya está armado en la mesa y salen los planos que alcanzan con el resto, tercias que caben juntas y los que alcanzan cambiando piezas (mismo dibujo, otro material por nivel, máximo tres clases de cambio). Por eso los títulos y notas no deben depender del material si se puede evitar.
  - **¿Quién juega?** (`#jugador`): con un nombre o apodo, lo armado sale en cualquier aparato; sin nombre se queda en ese aparato. `functions/api/cubitos.js` lo guarda en la base D1 `juegos-db`, enlazada como `JUEGOS_DB` en el proyecto `juegos` de Cloudflare Pages (solo en producción); https://juegos.lucraft.com.mx/api/cubitos dice `funciona: true` si está bien. De cada plano gana lo más reciente y lo terminado no se borra. No hay contraseñas, así que ahí no va nada más que el nombre corto y lo armado; los nombres nunca van en el repositorio.
  - En el aparato: `localStorage["lucraft.cubitos.<plano>"]` sin nombre, y `lucraft.cubitos.jugador`, `.jugadores` y `.de.<jugador>` con nombre. Sin internet guarda ahí y lo sube después.
  - Si cambias la función, pruébala con `npx wrangler pages dev public --d1 JUEGOS_DB=juegos-db` (usa una base local vacía); `cubitos/prueba.py` solo la imita.

## Estilo

- Portada: fondo `#F4F0FF`, tarjetas blancas con borde lila `#B79CF0`, fuente Mali, primera letra del título en rojo `#E1262D`.
- Botones grandes y textos cortos: lo usa un niño de 7 años, sobre todo en iPad.
- Todo en español de México (la Pokédex además tiene versión en inglés con el selector de idioma). Nada de datos personales, fotos ni nombres completos.

## Antes de hacer push

1. Probar con Playwright a 1280×720 y 390×844 sirviendo `public/` como raíz: sin errores de consola propios, sin desplazamiento horizontal, enlaces correctos.
2. Commit en `main` con mensaje en español (`Agrega …` / `Mejora …`) y `git push`.
3. Esperar 1–2 minutos y abrir https://juegos.lucraft.com.mx/<juego>/ para confirmar.

No tocar los repositorios `lucraft`, `preescolar` ni `little-bloom-minds` desde aquí.
