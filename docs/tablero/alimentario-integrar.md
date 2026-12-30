# «Alimentario»: subpestaña del Tablero y tema para los expertos

Para @Mirloct, de **pillb1**. Pedido de la persona a cargo, 30 de diciembre de 2026. Son dos entregas separadas:

- **A. Las fichas de sus indicadores**, para que los expertos revisen los umbrales en un tema nuevo, `alimentario`.
- **B. La subpestaña «Alimentario»**, que se use igual que «Cómo amaneció»: tres secciones verticales, bordes que se arrastran y «Personalizar».

Parte de su borrador, [#496](https://github.com/PillB/observatorio-enso-peru/pull/496), en `03da760a`. Los demás enlaces apuntan a `main` en `6ce26e34`: si avanzó, busquen por el nombre de la función, no por la línea.

**Lo que ya comprobamos.** Sobre su commit montamos una pantalla con tres secciones de texto, sin sus datos todavía. Con un día de datos de prueba, a 1366 × 768 y también con la letra ancha: abre en `#/alimentario`, sale en el menú entre «Cómo amaneció» y «Lo que viene», entra sin desplazar la página, abre su propia ventana de «Personalizar», y una sección plegada sigue plegada al recargar sin mover nada en «Cómo amaneció». Pasaron 189 pruebas de JavaScript de acceso, vista personal, anchos y pantallas. El código está en [`alimentario-esqueleto.patch`](alimentario-esqueleto.patch).

**No probamos** su contenido dentro de esas secciones, ni los bordes que se arrastran, que hoy no sirven para otra pantalla (ver «Lo que hacemos nosotros»).

## A. Las fichas para los expertos

**Dónde está la página:** [`umbrales-del-semaforo.html`](https://github.com/PillB/observatorio-enso-peru/blob/119daade727c3543fa52d836e8264e19b518ab2c/docs/tablero/auditoria/umbrales-del-semaforo.html). Se baja con [este enlace](https://raw.githubusercontent.com/PillB/observatorio-enso-peru/119daade727c3543fa52d836e8264e19b518ab2c/docs/tablero/auditoria/umbrales-del-semaforo.html) y se abre sin conexión. Es una copia del 29 de diciembre: la que usan los expertos es posterior, y nosotros la mantenemos.

**No editen ese HTML.** La página solo dibuja un archivo de datos. Entreguen los datos y nosotros agregamos el tema: así no se pierde ninguna decisión que ya guarden los expertos.

**Qué entregar**, en un PR propio, sin tocar el Tablero:

1. `docs/tablero/umbrales/alimentario.json`, con una ficha por indicador, en el [formato de las fichas](formato-ficha-umbrales.md).
2. El código que arma cada serie desde su fuente, para poder repetirla.
3. Una captura de cada fuente, con su dirección y la hora de lectura.

**Qué indicadores:**

- **Los cinco temas de #496:** entradas cerradas, canasta, emergencias de combustible, caídas de producción y cultivos en riesgo; tema `alimentario`. Sus reglas de nivel (por ejemplo, 2 y 4 puntos sobre el alza del país) van en `corte` y en `porque`: es lo que los expertos tienen que discutir. Si de un indicador hay una sola fecha, pongan ese único punto y díganlo en `nota`.
- **Los de su otro trabajo nuevo** que tengan una cifra que pueda empeorar, por ejemplo los precios de combustible: también una ficha, con el tema donde se ven en el Tablero (`servicios`, `enfermedades`, `huaicos`…). Si dudan del tema, díganlo en el PR.
- **No repitan los 11 que ya existen**; la lista está al final del formato. `precio-alimentos-anual` ya es el alza de precios: si la canasta sale de ahí, díganlo. Los mostraremos también en `alimentario`, con su mismo `id`.

**Reglas:** todo corte entra como `propuesta`, y deciden los expertos. Un hueco es `null`, nunca 0. El `id` no cambia después de unirse. Revisaremos cada cifra contra su fuente antes de mostrarla.

## B. La subpestaña

### Qué cambia respecto de #496

Hoy es una página pública (`#/publico/alimentos`). Esas páginas no tienen «Personalizar» ni secciones que se pliegan: eso existe solo en las pantallas con cuenta. Por eso proponemos **una pantalla, `#/alimentario`, y dejar la página pública con las mismas piezas**, como ya hacen Agua y Vías. Así nadie pierde lo que hoy proponen.

Su trabajo ya tiene casi la forma que hace falta, porque separa el cálculo del dibujo:

| Lo suyo en #496 | Dónde va en la pantalla |
|---|---|
| [`panorama()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-modelo.js#L80) y las reglas de [`TEMAS`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-modelo.js#L55) | Igual, sin copiar: las dos páginas leen de ahí |
| [`temas()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L30) | Sección izquierda, `comida-temas` |
| [`mapa()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L42) | Sección del medio, `mapa-comida` |
| [`ranking()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L56) | Sección derecha, `comida-donde`. La tabla se corre dentro de su sección |
| [`departamento()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L94) | La ventana de detalle, con `abre()` de `app.js`: debajo de las secciones la pantalla ya no entraría sin desplazarse |
| [`metodo()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L102) | La misma ventana de detalle, desde un botón |
| `antesDe` en `subpestanas.js` | Sobra: el lugar lo da `orden: 1.5` en `PANTALLAS`, y su `menu.js` lo respeta |

Tres ajustes al traerlas:

- **El título.** `temas()`, `mapa()` y `ranking()` escriben su propio `<header>`, y `paneles()` también. Separen el cuerpo del título para no tener dos.
- **Los toques.** `escucha()` vive en la caja pública. En la pantalla, los botones van en `ACCIONES` de `app.js`, con nombres propios: `data-tema` y `data-depto` ya se usan en «Cómo amaneció».
- **Las clases `.ali-…`.** Su hoja solo vale dentro de `[data-subpestana=alimentos]`. La pantalla necesita las suyas bajo `.tb-p5`.

### Respuestas a sus cuatro preguntas

1. **¿En el menú principal siendo una foto?** No todavía. Mientras no haya un lector que la renueve, que quede en «Datos públicos». Entra al menú principal cuando se actualice sola.
2. **¿Quién escribe el lector?** Ustedes, que conocen cómo se armó `panorama.json`; nosotros lo revisamos. Vías, combustible y precios ya tienen lector aquí: partan de esos y agreguen solo lo que falta.
3. **¿Los umbrales y que los cinco temas pesen igual?** Lo deciden los expertos, con las fichas de la parte A. Hasta entonces van como propuesta.
4. **¿Ocultar y ordenar los temas?** Sí. Es un paso aparte de plegar secciones: lleva una lista propia en `CON_ORDEN`, `SE_OCULTAN` y `DE_CADA`. Un tema en su nivel más alto o sin dato no se debe poder esconder.

**Antes de enseñarla a otros**, corrijan los tres errores que ustedes mismos encontraron: un tema sin dato no suma 0, sino que la suma dice «incompleta»; la escala llega al máximo posible, 11 y no 15; y combustible no sale en verde donde rige la emergencia nacional.

### Lo que hacemos nosotros

Los bordes que se arrastran hoy solo sirven en «Cómo amaneció»: [`NORMAL`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/anchos.js#L6) y [`MINIMO`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/anchos.js#L7) tienen tres secciones fijas, y [`paneles()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/paneles.js#L27) solo pone bordes en `amanecio`. **pillb1 prepara un PR previo** para que cada pantalla tenga sus anchos, guardados aparte, sin cambiar nada visible. Les avisamos en el PR 234 cuando entre. **No copien `anchos.js` ni lo cambien.** Mientras tanto pueden avanzar con el lector y las secciones, que ya se pliegan y se ordenan.

### Instrucción para su agente

Se puede pegar entera.

```text
<objetivo>
Convierte la página de alimentos y combustibles del PR 496 en la subpestaña «Alimentario» del Tablero, en #/alimentario, y conserva la página pública con las mismas piezas. Quien ya usa «Cómo amaneció» tiene que poder usarla sin aprender nada nuevo: tres secciones verticales, bordes que se arrastran entre ellas, secciones que se pliegan y se ordenan, y todo ajustable en «Personalizar». Responde la pregunta de tu PR: ¿a qué departamento mandar primero alimentos o combustible, y por qué vía?
</objetivo>

<lee_antes>
1. AGENT.md
2. docs/tablero/subpestanas.md (las siete preguntas)
3. docs/tablero/personalizar-integrar.md, «Una pantalla nueva»
4. docs/tablero/preferencias.md
5. La guía alimentario-integrar.md completa: tabla de piezas, pasos, trampas y pruebas
6. pantalla1.js y pantalla2.js: tu pantalla se arma igual que ellas
</lee_antes>

<reglas>
- Reutiliza las piezas que existen. Si una no alcanza, dilo antes de escribir otra parecida.
- Cada cifra lleva fuente, fecha y a qué lugar corresponde. Un dato que falta dice «sin dato»: nunca es cero ni verde.
- Un color sale solo de un corte escrito en cortes-gravedad.js o de un aviso oficial. Sin corte, el número va sin color.
- Una misma cifra dice lo mismo aquí y en «Servicios esenciales»: léela de la misma función, no la calcules otra vez.
- Colores por variable CSS, tamaños en rem, letra solo de --font, --tb-titulo y --tb-cifra. Nada de style="": la página lo prohíbe.
- No cambies anchos.js, los permisos del servidor ni lo que se ve en «Cómo amaneció».
- Si una fuente rechaza la lectura (403), detente y dilo. No la rodees.
- No desactives ni aflojes una prueba para que pase.
- El repositorio es público: ningún nombre de persona, dato interno ni clave.
</reglas>

<pasos>
Trabaja en orden. No pases al siguiente si el control del anterior falla.
1. PLAN. Las siete preguntas ya están en el PR 496. Actualiza la 2 y el dibujo con las tres secciones y el detalle en ventana. Control: tu persona a cargo lo aprobó. No programes antes.
2. DATOS. Corrige primero los tres errores conocidos (sin dato que suma 0, escala de 15, combustible en verde), cada uno con su prueba. Después, un lector ext_*.py por fuente nueva, dentro del contrato. Control: sus pruebas pasan, también con la fuente caída, vacía y atrasada.
3. PANTALLA. Aplica alimentario-esqueleto.patch sobre 03da760a y pon en las tres secciones el cuerpo de temas(), mapa() y ranking(). Control: abre, se pliega, se ordena y queda igual al recargar.
4. PERIODO Y «PERSONALIZAR». Agrega ocultar y ordenar los cinco temas. Control: cada opción de la lista «Cómo sabemos que está lista» funciona en esta pantalla y no mueve nada en «Cómo amaneció».
5. BORDES. Cuando pillb1 avise que entró su PR, declara los anchos de tus tres secciones. Control: arrastrar, flechas, Escape, Enter y doble clic hacen lo mismo que en «Cómo amaneció».
6. PRUEBAS. Agrega la ruta a las listas de la guía y escribe los casos propios. Control: todo pasa también con la letra ancha.
</pasos>

<si_dudas>
Pregunta en el PR 234 y sigue con lo que no dependa de la respuesta. No inventes un dato, un corte ni una decisión.
</si_dudas>

<entrega>
El mismo PR 496, en borrador y al día con main, con: capturas a 1366 × 768, 1366 × 600, teléfono y modo sala, en «Panel de control» y «Prensa»; una captura con un dato que falta; las pruebas que corriste con su resultado; lo que no probaste; y el commit final.
</entrega>
```

### Las piezas que ya existen

| Para | Usen | Qué hace |
|---|---|---|
| Las tres secciones | [`paneles(son, disposicion, cual)`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/paneles.js#L27) | `son` es `{id: {junto, demo, cuerpo, resumen, peor}}`. `resumen()` y `peor` son lo que se lee con la sección plegada |
| Un ejemplo completo | [`pantalla1()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/pantalla1.js#L99), [`pantalla2()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/pantalla2.js#L74) | «Lo que viene» es el más parecido: secciones propias y sin diseños |
| La tarjeta de un tema | [`tarjeta()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/temas-vista.js#L236) | Números grandes, renglones, color y «i» |
| Las cifras de alimentos de hoy | [`enAlimentos()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/temas.js#L275), [`enPapa()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/temas.js#L283) | Llegada al mercado mayorista y papa. Expórtenlas si las necesitan; no las copien |
| Definir una medida | [`MEDIDAS`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/medidas.js#L114) | Ya están el mercado, seis precios, la ayuda en alimentos y el alza anual. Una medida aquí se puede elegir en «Personalizar» |
| El color y su razón | [`cortes-gravedad.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/cortes-gravedad.js#L20), [`cortes-periodo.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/cortes-periodo.js#L94) | El corte de hoy y el de cada periodo |
| «Hoy», semana, mes y desde el 1 de noviembre | [`periodo.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/periodo.js), [`periodo-temas.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/periodo-temas.js) | El total y su cambio en cantidad y en %. Un precio no se suma: se promedia |
| El mapa | [`mapa.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/mapa.js), [`capas.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/capas.js) | Su `mapa()` ya usa `mapaPais`: sigan así, y vean la trampa del mapa |
| Los lectores | [`ext_midagri.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_midagri.py), [`ext_precios.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_precios.py), [`ext_alimentos.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_alimentos.py), [`ext_inei.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_inei.py) | El molde para una fuente nueva |
| El contrato | [`externo.schema.json`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/docs/tablero/contrato/externo.schema.json) | La `dimension` ya existe: `alimentos` |

### Dónde se conecta la pantalla

El parche ya hace todo esto. La tabla explica cada cambio.

| Archivo | Cambio |
|---|---|
| [`acceso.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/acceso.js#L4) | Pantalla 5, con `orden: 1.5` y `permiso: 'amanecio'`: la ve quien ya ve «Cómo amaneció», y no se toca el servidor. También en `TODO`, `incluye`, `ENLACE` y `NUMERO` |
| [`app.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/app.js#L64) | `RUTAS`, [`FRASE`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/app.js#L183), el selector de periodo en [`cabecera()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/app.js#L203) y su hoja en [`dibuja()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/app.js#L269), que se arma solo si se mira |
| [`preferencias.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/preferencias.js#L22) | `SECCIONES`, `SECCION` (el nombre), `SE_PLIEGAN` y `CON_ORDEN` |
| [`paneles.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/paneles.js#L11) y [`disposicion.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/disposicion.js#L88) | El orden de siempre y el de la persona |
| [`personalizar.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/personalizar.js#L23) | `PANTALLA`, `NOMBRE` y `DE_CADA`: la ventana se titula «Personalizar «Alimentario»» |

Los ids del parche, `comida-temas`, `mapa-comida` y `comida-donde`, son propios a propósito. Con los de «Cómo amaneció», plegar una sección aquí la plegaría también allá. Los nombres que se leen en pantalla los deciden ustedes.

### Trampas que ya nos costaron tiempo

1. **El mapa.** `mapaVivo` dibuja en el primer `[data-aparte="mapa"]` de la página, y «Cómo amaneció» sigue en la página aunque no se vea, para poder imprimirla. Un segundo mapa con esa marca queda vacío. El suyo no la usa: no se la pongan.
2. **La letra de GitHub es más ancha.** Lo que entra en su equipo puede no entrar allá. Prueben con `browser_letras_anchas`.
3. **El alto.** A 1366 × 768 y a 1366 × 600 la página no se desplaza. Si algo no cabe, se corre dentro de su sección, y se avisa que hay más.
4. **La cabecera.** Con «Alimentario» el menú entró a 1366 px, también con la letra ancha. «Alimentos y combustibles» es bastante más largo: si lo prefieren, mídanlo, también con «Lectura» agrandada.
5. **`wait_for_function` no funciona** en estas pruebas, por la política de seguridad de la página.
6. **`docs/tablero/mapa/mapa-tablero.html` se genera.** Si choca al unir, tomen cualquiera y corran `python -m tools.tablero_mapa --capturas`.
7. **Una vista guardada antes** no trae su pantalla. Tiene que abrir igual, sin aviso de error.
8. **Archivos que estamos cambiando:** `serie.js`, `periodo.js`, `periodo-temas.js`, `gravedad.js` y, por el PR previo, `anchos.js`, `paneles.js`, `preferencias.js` y `personalizar.js`. Avisen en el PR 234 antes de tocarlos.

### Pruebas

**Agreguen `#/alimentario` a estas listas.** Cada una mide la pantalla nueva sin escribir más código:

| Lista | Qué mide |
|---|---|
| [`VISTAS`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_estilos.py#L53) | Que se lea en los seis estilos, en claro y oscuro |
| [`PANTALLAS`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_lectura.py#L24) | Letra grande y contraste de 7 a 1 |
| [`test_tablero_legible.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_legible.py#L89) | Contraste, cursor, teléfono, y al doble de tamaño |
| [`test_tablero_maqueta.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_maqueta.py#L73) | Que entre en cada tamaño de pantalla |
| [`test_tablero_marcas.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_marcas.py#L51) | Las marcas de color |
| [`test_tablero_pantallas.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_pantallas.py#L1139) | Accesibilidad, teclado y datos que faltan |

Si una de esas pruebas supone algo que su pantalla no tiene, escriban un caso propio en vez de aflojarla.

**Casos propios**, en `test_tablero_alimentario.py`. Tomen como modelo [`test_tablero_anchos.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_anchos.py#L43) y [`test_tablero_acceso.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_acceso.py#L77):

- Plegar, ordenar y mover un borde aquí no cambia «Cómo amaneció», y al revés.
- Quien no tiene «Cómo amaneció» no ve la pestaña, y escribir la dirección lo lleva a otra pantalla y le dice por qué.
- Fuente caída, atrasada y vacía: cada una se dice distinto, y ninguna sale como cero ni en verde.
- La cifra del mercado y la de la papa son iguales aquí y en «Servicios esenciales», en los cuatro periodos.
- Modo sala e impresión: decidan qué pasa y escríbanlo. Hoy la sala alterna solo «Cómo amaneció» y «Lo que viene», y así se queda.

**Qué correr**, desde `python/`:

```bash
node --test tests/js/tablero*.test.mjs
python -m pytest -q -n 4 -m browser tests/test_tablero_alimentario.py tests/test_tablero_anchos.py tests/test_tablero_personal.py tests/test_tablero_acceso.py
python -m pytest -q -n 4 -m browser tests/test_tablero_estilos.py tests/test_tablero_lectura.py tests/test_tablero_legible.py tests/test_tablero_maqueta.py tests/test_tablero_marcas.py tests/test_tablero_pantallas.py
python -m pytest -q tests/test_ci_gate.py tests/test_rondas_registradas.py tests/test_review_roles.py
python -m tools.complexity --report 10
python -m tools.architecture --check
```

### Cómo sabemos que está lista

- [ ] Tres secciones lado a lado desde 1100 px de ancho; una debajo de otra en el teléfono.
- [ ] Los bordes se arrastran, y también se mueven con flechas; Escape deshace, Enter pliega y doble clic vuelve al ancho normal.
- [ ] Desde «Personalizar»: ancho, orden y plegado de las secciones, estilo, claro u oscuro, tamaño de letra, contraste, letra para dislexia, sin movimiento y marcas de color.
- [ ] «Deshacer estos cambios» y «Volver a la vista original» funcionan, y todo queda al recargar.
- [ ] «Hoy», última semana, último mes y desde el 1 de noviembre, con el cambio en cantidad y en %. Donde no haya datos desde noviembre, dice desde cuándo hay.
- [ ] Cada número abre su explicación, con fuente y fecha.
- [ ] «Cómo amaneció» se ve igual que antes.
- [ ] Las pruebas de arriba pasan, también en GitHub.

Los estilos siguen en prueba hasta la próxima semana: por eso los colores y la letra no pueden ir fijos.
