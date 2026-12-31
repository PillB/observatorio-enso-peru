# 2026-12-30 · Equipo rojo a la página de umbrales de los expertos

**Pedido.** Tratar de romper la página, corregir lo que falle, simular fuentes que cambian y dejar pruebas que lo noten.

**Lo que se halló.** (1) Con la página abierta en dos pestañas, guardar un corte en una borraba lo guardado en la otra. (2) La cifra grande no coincidía con el reporte
enlazado y nada lo explicaba: papa a S/ 2,54 (promedio desde noviembre) y S/ 4,33 en el PDF del día. (3) Un periodo terminaba el 2 de enero, una fecha que no había llegado.
(4) Un archivo nuevo de la página puede abrir sin lo guardado en el anterior. (5) Nadie se enteraría si un reporte enlazado cambia por dentro. (6) Las capturas de evidencia faltaron
en una versión publicada y nada lo avisó. (7) Un lector de pantalla oía «Sustento del nivel» donde se ve «1».

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Causa común: se revisaba cada ficha en una pestaña recién abierta, y lo guardado se copiaba a mano en la prueba. Eso tapó (1) y (4) | `prueba-pagina.mjs` con la página publicada (`a94cc9839`): tres fallas |
| R1 | Meta: no se pierde un corte, cada cifra distinta a su reporte lo explica, y una fuente que cambia se nota en una semana | las tres pruebas de abajo |
| R2 | Fuentes: MDN (en `file:` el guardado del navegador no está definido), Klein y otros 2014 (enlaces que dejan de mostrar lo citado), WCAG 2.5.3, OSR del Reino Unido (decir los límites de un tablero) | Sin prueba: es lectura |
| R3 | Rutas de cada decisión, abajo | las mismas |
| R4 | Abajo, «Decision red team» | las mismas |
| R5 | `memoria.js`, `arreglos.mjs`, `que-dice.json`, `tools/umbrales_enlaces.py` y su paso semanal | `tablero-umbrales.test.mjs` (13) y `test_umbrales_enlaces.py` |
| R6 | 11 mutaciones, cada una hace fallar una prueba. La del orden de las claves pasó la primera vez: se reforzó la prueba. La página entera, en 134 fichas: una sola cifra cambia, la fecha de (3) | `prueba-pagina.mjs` con la página nueva: sin fallas |
| R7 | Deriva simulada: PDF reemplazado, cortado, borrado, página de aviso en su lugar, Excel reordenado, rechazo a la red, caída. Hoy, de 166 enlaces: 134 bien y 32 que no se dejan abrir desde aquí | `test_cada_forma_de_cambiar_de_una_fuente_se_nota` |
| R8 | Este registro. Sin revisar por DOM, QRE ni UXA | Sin prueba: es documentación |

## Decision red team

**Guardar sin pisar a otra pestaña.** Rutas: una clave por ficha (hay que mudar lo que los expertos ya guardaron), Web Locks (una página abierta como archivo no siempre lo tiene) o una unión de
tres vías por ficha. Se eligió la unión.

1. Otra pestaña borra lo que se está escribiendo. Fixed: pasó en la primera versión; `un borrador que se está escribiendo no lo cambia ni lo quita otra pestaña`.
2. Dos personas guardan el mismo corte. Fixed: queda el último y la página avisa.
3. Las pestañas se contestan sin fin. Fixed: escriben lo mismo, letra por letra; `unir dos veces lo mismo no cambia nada`.
4. Las dos escriben en el mismo instante. Trade-off T784: puede perderse una de las dos.
5. El navegador no deja guardar. Does not apply: la página ya dice que no se pudo guardar.

**Notar que un reporte cambió.** Rutas: huella del archivo (avisa por cualquier cambio de forma), copia en un archivo externo (el COEN y el MIDAGRI no siempre se dejan copiar) o buscar en el
reporte la cifra que la página cita. Se eligió buscar la cifra.

1. Una página de aviso que nombra la cifra. Fixed: se mira que un `.pdf` sea un PDF.
2. Un rechazo a nuestra red cuenta como enlace roto. Fixed: el portal de datos del Estado responde 418; `test_un_rechazo_a_esta_red_no_cuenta_como_enlace_roto`. Lo mismo hacía `check_links`.
3. El aviso semanal se cierra sin haberlo comprobado. Fixed: `test_el_aviso_semanal_junta_los_dos_reportes_y_no_se_cierra_con_uno_sin_comprobar`.
4. Los reportes que no abren desde fuera del Perú. Trade-off T785.
5. La mayoría de enlaces solo se comprueba que abran. Trade-off T786.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T784 | 2026-12-30 | Dos pestañas que guardan en el mismo milisegundo pueden perder uno de los cortes | Un corte que hay que volver a escribir | Evitarlo pide un candado que no todos los navegadores dan a un archivo descargado | Si la página pasa a tener dirección propia |
| T785 | 2026-12-30 | 30 PDF del INDECI, el aviso de 24 horas del SENAMHI y el portal de datos del Estado quedan «sin comprobar» | Si cambian, no nos enteramos | No responden fuera del Perú, y no se evade un bloqueo | Cuando el colector del Perú corra esta revisión |
| T786 | 2026-12-30 | La cifra se busca solo en los reportes de texto; en visores y mapas se mira que abran | Un visor que cambia de contenido pasa como bueno | Un visor muestra el dato de hoy: no tiene una cifra fija que buscar | Si un visor da un archivo con fecha |
| T787 | 2026-12-30 | La página pide sus letras a Google Fonts | Google ve la dirección de quien la abre; sin red se ve con otra letra | Es de la versión de origen y no lleva datos | Si la página se publica en el sitio |

**Queda.** Gap: `docs/tablero/mapa/fuente/mapa.js` guarda igual, todo de una vez: dos pestañas del mapa de diseño se pisan (se buscó el patrón en todo el repositorio; es el único otro sitio).
Gap: los botones que amplían una captura con texto se oyen distinto de como se ven. Gap: 2 de los 17 lugares con ayuda alimentaria no tienen su nota enlazada; la ficha lo dice.

**Después, el 31 de diciembre.** La revisión de la PR hizo notar que ninguna prueba leía la página publicada. La versión exacta (`cceac414a` de `claude/project-thread-jo4znn`) entra en esta PR, y
`la página de verdad tiene todos los arreglos, una fuente por ficha y sus capturas adentro` la lee en cada CI; `prueba-pagina.mjs` se corre a mano, porque abre un navegador un minuto.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T788 | 2026-12-31 | La página (8,9 MB) está en dos ramas | Si se publica otra versión allá, hay que traerla aquí | Sin ella el CI solo prueba piezas | Cuando la página tenga un solo lugar |
