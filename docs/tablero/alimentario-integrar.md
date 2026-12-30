# «Alimentario»: subpestaña del Tablero y tema para los expertos

Para @Mirloct, de **pillb1**. Pedido de la persona a cargo, 30 de diciembre de 2026. Son dos entregas separadas:

- **A. Las fichas de sus indicadores**, para que los expertos revisen los umbrales en un tema nuevo, `alimentario`.
- **B. La subpestaña «Alimentario»**, que se use igual que «Cómo amaneció»: tres secciones verticales, bordes que se arrastran y «Personalizar».

Parte de su borrador, [#496](https://github.com/PillB/observatorio-enso-peru/pull/496), en `03da760a`. Los demás enlaces apuntan a `main` en `6ce26e34`: si avanzó, busquen por el nombre de la función, no por la línea.

> **Corregido el 30 de diciembre, 10:00 de Lima.** La primera versión proponía mudar la página a una pantalla con cuenta, `#/alimentario`, y traía un parche. **No lo apliquen:** guardaba el orden de sus secciones junto al de «Cómo amaneció», y una pestaña abierta con el código anterior habría borrado la vista guardada de la persona. Ahora la página se queda donde está, en `#/publico/alimentos`, y nosotros llevamos «Personalizar» hasta ahí.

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

### Quién hace qué

La página sigue en `#/publico/alimentos`, pública. El lugar que proponen en el menú está bien, cuando tenga un lector. Lo que falta es que se pueda ajustar como «Cómo amaneció».

| Quién | Qué |
|---|---|
| **pillb1**, en un PR aparte | Que «Personalizar» se abra también en una página pública, y que cada pantalla guarde lo suyo: anchos, orden, secciones plegadas y temas escondidos, sin mezclarse. Lo empezamos hoy; todavía no existe |
| **Ustedes**, en #496 | Las tres secciones con sus marcas, los datos, los niveles y las pruebas |

**Archivos que tomamos nosotros:** `anchos.js`, `preferencias.js`, `deshacer.js`, `paneles.js`, `personalizar.js` y `publico.js`. Ustedes ya cambian `publico.js` en #496: dejen ese cambio lo más chico posible. **No escriban bordes propios ni guarden nada en el navegador.** Les avisamos en el PR 234 cuando entre el nuestro, con lo que tienen que declarar.

### Lo que pueden hacer ya

Su trabajo tiene casi la forma que hace falta, porque separa el cálculo ([`panorama()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-modelo.js#L80)) del dibujo:

| Hoy en #496 | Cámbienlo a |
|---|---|
| `<div class="ali-arriba">` con tres `<section>` | `<div class="tb-cols">` con tres `.tb-panel`, cada uno con un `data-seccion` que ya no cambie |
| [`temas()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L30) | `data-seccion="ali-temas"` |
| [`mapa()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L42) | `data-seccion="ali-mapa"` |
| [`ranking()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L56) | `data-seccion="ali-ranking"`. La tabla se corre dentro de su sección, como ya hace |
| Los cinco ids de [`TEMAS`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-modelo.js#L55) | Los mismos, para siempre: con ellos se guardará el orden y qué se escondió |
| [`departamento()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L94) y [`metodo()`](https://github.com/PillB/observatorio-enso-peru/blob/03da760a7188b30ea9013945455718eea7319ec3/public/assets/js/tablero/publico/alimentos-vistas.js#L102) | Siguen debajo. Las tres secciones tienen que entrar enteras en la primera vista |

### Respuestas a sus cuatro preguntas

1. **¿En el menú principal siendo una foto?** No todavía. Mientras no haya un lector que la renueve, quítenle `antesDe` y que quede en «Datos públicos». Entra al menú principal cuando se actualice sola.
2. **¿Quién escribe el lector?** Ustedes, que conocen cómo se armó `panorama.json`; nosotros lo revisamos. Vías, combustible y precios ya tienen lector aquí: partan de esos y agreguen solo lo que falta.
3. **¿Los umbrales y que los cinco temas pesen igual?** Lo deciden los expertos, con las fichas de la parte A. Hasta entonces van como propuesta.
4. **¿Ocultar y ordenar los temas?** Sí, va en nuestro PR. Un tema en rojo o sin dato no se podrá esconder.

### Qué corregir antes de enseñarla

Sale de la [revisión en #496](https://github.com/PillB/observatorio-enso-peru/pull/496#issuecomment-8225138998), donde está el detalle de cada punto:

1. **Una fuente vencida no quita a nadie de la lista.** Hoy, el 1 de enero, Tumbes pasaría del puesto 1 al 14 sin que su vía se haya abierto.
2. **Las vías salen del lector del Tablero**, no de una foto: el reporte del 30 ya cambió dos de los cortes.
3. **Dos columnas en vez de una suma:** «Qué pasa hoy» (vías, combustible) ordena; «Qué tan frágil ya era» (precio, inseguridad, cosecha, cultivos) desempata.
4. **Sin dato no es cero**, y combustible no sale en verde donde rige la emergencia nacional.
5. **Loreto, Piura y Puno:** qué parte de Loreto tiene carretera, qué provincias de Piura quedaron cortadas por dentro, y la explicación de Puno con el cultivo que da el nivel.
6. **Cada corte cita el reporte que lo dice**, y cada vía se cuenta una sola vez.

### Instrucción para su agente

Se puede pegar entera.

```text
<objetivo>
Prepara la página de alimentos y combustibles del PR 496 (#/publico/alimentos) para que se use igual que «Cómo amaneció». Quien ya usa «Cómo amaneció» tiene que poder usarla sin aprender nada nuevo: tres secciones verticales, bordes que se arrastran entre ellas, secciones que se pliegan y se ordenan, y todo ajustable en «Personalizar». Responde la pregunta de tu PR: ¿a qué departamento mandar primero alimentos o combustible, y por qué vía?
</objetivo>

<lee_antes>
1. AGENT.md
2. docs/tablero/subpestanas.md (las siete preguntas)
3. docs/tablero/personalizar-integrar.md, «Una pantalla nueva»
4. docs/tablero/preferencias.md
5. La guía alimentario-integrar.md completa: tabla de piezas, pasos, trampas y pruebas
6. paneles.js, pantalla1.js y pantalla2.js: así se arman las secciones que vas a imitar
</lee_antes>

<reglas>
- Reutiliza las piezas que existen. Si una no alcanza, dilo antes de escribir otra parecida.
- Cada cifra lleva fuente, fecha y a qué lugar corresponde. Un dato que falta dice «sin dato»: nunca es cero ni verde.
- Un color sale solo de un aviso oficial o de un corte escrito con su razón. Los cortes de esta página son una propuesta hasta que los expertos decidan, y la página lo dice.
- Una misma cifra dice lo mismo aquí y en «Servicios esenciales»: léela de la misma función, no la calcules otra vez.
- Colores por variable CSS, tamaños en rem, letra solo de --font, --tb-titulo y --tb-cifra. Nada de style="": la página lo prohíbe.
- No cambies anchos.js, preferencias.js, deshacer.js, paneles.js, personalizar.js, los permisos del servidor ni lo que se ve en «Cómo amaneció». En publico.js, solo lo que ya cambiaste.
- No escribas bordes propios ni guardes nada en el navegador: eso lo trae el PR de pillb1.
- Si una fuente rechaza la lectura (403), detente y dilo. No la rodees.
- No desactives ni aflojes una prueba para que pase.
- El repositorio es público: ningún nombre de persona, dato interno ni clave.
</reglas>

<pasos>
Trabaja en orden. No pases al siguiente si el control del anterior falla.
1. PLAN. Las siete preguntas ya están en el PR 496. Agrega qué indicadores mandarás a los expertos. Control: tu persona a cargo lo aprobó. No programes antes.
2. DATOS. Corrige primero los seis puntos de «Qué corregir antes de enseñarla», cada uno con una prueba que falle antes del arreglo. Incluye una con la fecha del 1 de enero de 2027 y otra con el reporte del MTC del 30 de diciembre. Después, un lector ext_*.py por fuente nueva, dentro del contrato. Control: sus pruebas pasan, también con la fuente caída, vacía y atrasada.
3. SECCIONES. Pasa las tres a .tb-cols y .tb-panel, con data-seccion ali-temas, ali-mapa y ali-ranking. Control: entran enteras a 1366 × 768 y 1366 × 600, y se ven bien en los seis estilos.
4. ESTILOS Y LECTURA. Ya llegan a las páginas públicas. Control: letra grande, más contraste, letra ancha y sin movimiento funcionan sin cortar nada.
5. «PERSONALIZAR». Espera el aviso de pillb1 y declara lo que pida su PR: id, nombre y anchos de cada sección, y la lista de temas. Control: arrastrar, flechas, Escape, Enter, doble clic, plegar, ordenar y esconder hacen lo mismo que en «Cómo amaneció», y no mueven nada allá.
6. PRUEBAS. Agrega la ruta a las listas de la guía y escribe los casos propios. Control: todo pasa también con la letra ancha.
</pasos>

<si_dudas>
Pregunta en el PR 234 y sigue con lo que no dependa de la respuesta. No inventes un dato, un corte ni una decisión.
</si_dudas>

<entrega>
El mismo PR 496, en borrador y al día con main, con: capturas a 1366 × 768, 1366 × 600 y teléfono, en «Panel de control» y «Prensa»; una captura con un dato que falta; las pruebas que corriste con su resultado; lo que no probaste; y el commit final.
</entrega>
```

### Las piezas que ya existen

| Para | Usen | Qué hace |
|---|---|---|
| Las tres secciones, como referencia | [`paneles(son, disposicion, cual)`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/paneles.js#L27) | `son` es `{id: {junto, demo, cuerpo, resumen, peor}}`. `resumen()` y `peor` son lo que se lee con la sección plegada |
| Un ejemplo completo | [`pantalla1()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/pantalla1.js#L99), [`pantalla2()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/pantalla2.js#L74) | «Lo que viene» es el más parecido: secciones propias y sin diseños |
| La tarjeta de un tema | [`tarjeta()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/temas-vista.js#L236) | Números grandes, renglones, color y «i» |
| Las cifras de alimentos de hoy | [`enAlimentos()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/temas.js#L275), [`enPapa()`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/temas.js#L283) | Llegada al mercado mayorista y papa. Expórtenlas si las necesitan; no las copien |
| Definir una medida | [`MEDIDAS`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/medidas.js#L114) | Ya están el mercado, seis precios, la ayuda en alimentos y el alza anual. Una medida aquí se puede elegir en «Personalizar» |
| El color y su razón | [`cortes-gravedad.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/cortes-gravedad.js#L20), [`cortes-periodo.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/cortes-periodo.js#L94) | El corte de hoy y el de cada periodo |
| «Hoy», semana, mes y desde el 1 de noviembre | [`periodo.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/periodo.js), [`periodo-temas.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/periodo-temas.js) | El total y su cambio en cantidad y en %. Un precio no se suma: se promedia |
| El mapa | [`mapa.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/mapa.js), [`capas.js`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/public/assets/js/tablero/capas.js) | Su `mapa()` ya usa `mapaPais`: sigan así, y vean la trampa del mapa |
| Los lectores | [`ext_mtc.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_mtc.py) (vías), [`ext_minem.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_minem.py) (emergencias), [`ext_midagri.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_midagri.py), [`ext_precios.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_precios.py), [`ext_alimentos.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_alimentos.py), [`ext_inei.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/enso/tablero/ext_inei.py) | El molde para una fuente nueva |
| El contrato | [`externo.schema.json`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/docs/tablero/contrato/externo.schema.json) | La `dimension` ya existe: `alimentos` |

### Trampas que ya nos costaron tiempo

1. **El mapa.** `mapaVivo` dibuja en el primer `[data-aparte="mapa"]` de la página. El suyo no usa esa marca: no se la pongan.
2. **La letra de GitHub es más ancha.** Lo que entra en su equipo puede no entrar allá. Prueben con `browser_letras_anchas`.
3. **El alto.** A 1366 × 768 y a 1366 × 600 la página no se desplaza. Si algo no cabe, se corre dentro de su sección, y se avisa que hay más.
4. **La cabecera.** Con «Alimentario» el menú entra a 1366 px, también con la letra ancha: lo medimos. «Alimentos y combustibles» es bastante más largo; si lo prefieren, mídanlo, también con «Lectura» agrandada.
5. **`wait_for_function` no funciona** en estas pruebas, por la política de seguridad de la página.
6. **`docs/tablero/mapa/mapa-tablero.html` se genera.** Si choca al unir, tomen cualquiera y corran `python -m tools.tablero_mapa --capturas`.
7. **Otros archivos que estamos cambiando:** `serie.js`, `periodo.js`, `periodo-temas.js` y `gravedad.js`. Avisen en el PR 234 antes de tocarlos.

### Pruebas

**Amplíen estas**, con `#/publico/alimentos`:

| Archivo | Qué mide |
|---|---|
| [`test_tablero_estilos.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_estilos.py#L53) (`VISTAS`) | Que se lea en los seis estilos, en claro y oscuro |
| [`test_tablero_lectura.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_lectura.py#L230) | Las páginas públicas con letra grande |
| [`test_tablero_publico.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_publico.py) | Cómo se abre y se cierra una página pública, y sus fallas |
| [`test_tablero_anchos.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_anchos.py#L43) y [`test_tablero_personal.py`](https://github.com/PillB/observatorio-enso-peru/blob/6ce26e346c1bc118c01b00303c33012ae485e55d/python/tests/test_tablero_personal.py) | Bordes y «Personalizar». Después de nuestro PR |

Si una de esas pruebas supone algo que su página no tiene, escriban un caso propio en vez de aflojarla.

**Casos propios**, en `test_tablero_alimentario.py`, y las cuentas del modelo en `tests/js/tablero-alimentos.test.mjs`:

- Un tema sin dato no mejora el puesto: sale como incompleto.
- Con la fuente de vías vencida, un departamento aislado sigue primero, con la fecha de lo último que se supo.
- Después de nuestro PR: plegar, ordenar y mover un borde aquí no cambia «Cómo amaneció», y al revés.
- Fuente caída, atrasada y vacía: cada una se dice distinto, y ninguna sale como cero ni en verde.
- Una cifra que también está en el Tablero, como las vías cerradas o el alza de precios, no se contradice con la de allá.
- Impresión: sale completa, con sus fechas.

**Qué correr**, desde `python/`:

```bash
node --test tests/js/tablero*.test.mjs
python -m pytest -q -n 4 -m browser tests/test_tablero_alimentario.py tests/test_tablero_anchos.py tests/test_tablero_personal.py tests/test_tablero_publico.py tests/test_tablero_acceso.py
python -m pytest -q -n 4 -m browser tests/test_tablero_estilos.py tests/test_tablero_lectura.py
python -m pytest -q tests/test_ci_gate.py tests/test_rondas_registradas.py tests/test_review_roles.py
python -m tools.complexity --report 10
python -m tools.architecture --check
```

### Cómo sabemos que está lista

- [ ] Tres secciones lado a lado desde 1100 px de ancho; una debajo de otra en el teléfono.
- [ ] Los bordes se arrastran, y también se mueven con flechas; Escape deshace, Enter pliega y doble clic vuelve al ancho normal.
- [ ] Desde «Personalizar»: ancho, orden y plegado de las secciones, orden de los temas y cuáles se esconden, estilo, claro u oscuro, tamaño de letra, contraste, letra para dislexia, sin movimiento y marcas de color.
- [ ] «Deshacer estos cambios» y «Volver a la vista original» funcionan, y todo queda al recargar.
- [ ] Donde haya serie: «Hoy», última semana, último mes y desde el 1 de noviembre, con el cambio en cantidad y en %. Donde no, dice desde cuándo hay datos.
- [ ] Cada número abre su explicación, con fuente y fecha.
- [ ] La lista dice a quién primero, por qué y por dónde se llega; que un dato venza no quita una alerta sin resolver.
- [ ] «Cómo amaneció» se ve igual que antes.
- [ ] Las pruebas de arriba pasan, también en GitHub.

Los estilos siguen en prueba hasta la próxima semana: por eso los colores y la letra no pueden ir fijos.
