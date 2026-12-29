# 2026-12-28 · «Indicadores»: todo lo que se lee, en una lista que se abre

Pedido del dueño: que todo lo que agregaron los dos equipos se vea en el tablero como alerta, riesgo, desempeño o métrica, y que
cada cosa abra su detalle.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Avisos de calor, incendios, oleaje, volcán y tsunami, estado de la NOAA, series del océano, señales del equipo, escenario del CENEPRED, emergencias y memoria estaban en el sitio y no en el tablero. Una alerta de tsunami no se veía en ninguna de sus pantallas | «la cabecera nombra el nivel más alto que ninguna fila dice…» |
| R1 | Meta: cada tema, bloque y lector tiene una fila con su clase, una ventana y un enlace, y un aviso oficial alto se ve en todas las pantallas | «cada tema, bloque y familia de lectores tiene su fila…», `test_una_alerta_de_tsunami_se_ve_en_las_dos_pantallas_y_en_la_sala_sin_desbordar` |
| R2 | Con los datos publicados del 28 de diciembre: 32 avisos vigentes y rojo en 20 departamentos. A 1366 × 768 en la franja no cabe un cuarto dato | La misma del tsunami |
| R3 | Subir filas a «Cómo amaneció» (está llena), una subpestaña pública (quien usa el tablero no la ve) o una pestaña con cuenta (elegida) | |
| R4 | Objeciones, abajo | Abajo |
| R5 | `indicadores.js`, `indicadores-sitio.js`, `pantalla4.js`, `oficiales.js`, `avisos-oficiales.js` y `lecturas.js` son nuevos. Los niveles y vigencias salen de `avisos-hoy.js` y `alertmap.js`, los de la portada | |
| R6 | Dieciocho mutaciones; todas hacen fallar una prueba | `tablero-indicadores.test.mjs` |
| R7 | Sin documentos, con uno viejo, con otra forma y sin datos internos: la fila dice «Sin dato» o «Atrasado» y las demás siguen | «lo que no llegó queda en su lugar…», «un documento con otra forma cuesta sus filas…» |
| R8 | Visto en Chromium a 1366 × 768, 390 × 844 y en la sala. El menú de cinco pestañas se cortaba en el teléfono | Sin prueba: es un informe |

## Decision red team

**El aviso más alto ocupa el lugar del corte en la cabecera.** Alternativas: un cuarto dato (pasa a otro renglón y «Lo que viene»
se sale de la pantalla) o una fila más en «Afuera» (no se ve en «Lo que viene»).

1. Repite lo que ya dice una fila. Fixed: solo nombra lo que ninguna fila dice con ese nivel, «la cabecera nombra el nivel más alto…».
2. Un documento viejo se lee como «no hay avisos». Fixed: dice «sin dato», «sin documento, viejo o sin fuentes…».
3. Se pierde la hora del corte. Fixed: está en «Fuentes al día», y en papel van los dos, «en pantalla el aviso ocupa el lugar del corte…». Trade-off T153.
4. Un pronóstico propio pasa por aviso. Fixed: van en «Riesgos», con «no aviso» y sin color, «las señales en borrador no llevan el color…».
5. En Piura y Lima el pronóstico del satélite se toma por el del radar. Fixed: son dos líneas, «la línea del radar no toma nunca el número del satélite».
6. Un documento del sitio con otra forma deja sin pantallas. Fixed: «un documento con otra forma cuesta sus filas, no la pestaña».

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T153 | 2026-12-28 | Con un aviso oficial naranja o rojo que ninguna fila dice, la cabecera del tablero lo nombra en lugar de «Corte de afuera» | La hora del corte queda a un toque, en «Fuentes al día», mientras dure el aviso | Los cuatro datos no caben en un renglón a 1366 × 768 y el segundo saca «Lo que viene» de la pantalla | Si alguien decide con un corte viejo por no haber visto su hora |
| T154 | 2026-12-28 | El tablero pide, con la sesión abierta, cuatro documentos públicos del sitio, aunque nadie abra «Indicadores» | Unos 800 KB sin comprimir por visita; el de avisos se vuelve a pedir cada 10 minutos | El aviso de la cabecera necesita el de avisos siempre, y tener los otros evita una pestaña que empieza vacía | Si el tablero se usa con datos móviles y alguien se queja de la demora |

## Después de la primera corrida de CI

La suite de navegador falló en 5 de 815 pruebas que aquí pasaban o no se habían corrido (`test_tablero_vivo.py`).

- **Letra más ancha:** la franja pasaba a dos renglones a 1366 px. Entre 1100 y 1439 px la cabecera usa menos espacio, y hay una prueba con DejaVu Sans. Mutación: con la hoja de estilo anterior, esa prueba falla.
- **El `feed.json` construido:** las pruebas leían el del sitio, que cambia en cada captura. Ahora `abre` da uno sin avisos, y la prueba de «no se leyeron» responde 404.
- **El corte viejo desaparecía:** «Avisos oficiales sin dato» le quitaba el lugar aunque nada de afuera estuviera al día. Con un corte de más de 3 horas, se queda el corte; un aviso de verdad lo reemplaza igual.

## Con el panel «Afuera» y las páginas públicas por tema (#293, #337)

Se miró con el corte real del 28-12 a las 12:51, a 1366 × 768, 1366 × 625, 1920 × 1080 y 390 × 844, y en la sala: todo entra. Dos cosas se corrigieron.

- **Un hecho hacía de título.** «Cortes imprevistos» salía en «Métricas» como «Tipo: imprevista. Servicio: agua potable…», el texto de uno solo. Ahora la fila lleva el nombre del conjunto, cuántos siguen vigentes y dónde fue el último. Prueba: «una lista de hechos lleva el nombre del conjunto…».
- **Las páginas nuevas no se alcanzaban desde aquí.** Agua, Transporte, Combustible, Medicinas, Alimentos y Problemas sociales enlazan su página de «Datos públicos». Tocar la fila sigue abriendo la ventana de detalle. Prueba: «un tema con página en «Datos públicos» lleva a ella…», contra la lista de `temas.js`.

Con las capturas que mandó el dueño a las 17:58 se corrigieron dos más:

- **El mismo peligro salía dos veces en «Alertas».** «Lluvias» y «Lluvia», «Ríos e inundaciones» y «Ríos y embalses», «Huaicos» y «Quebradas»: el aviso del mapa y la fila de «Cómo amaneció». Ahora es una fila. Manda el nivel más alto, con la hora de quien lo dice, nombra los avisos oficiales y la ventana trae las dos lecturas. Con datos de ejemplo no se juntan. Prueba: «un peligro con avisos oficiales y tema propio es una sola fila…». «Alertas» queda además en orden de nivel.
- **Un hueco al lado de «Desempeño».** «Riesgos» ocupa ahora toda su columna. Prueba: `test_en_indicadores_desempeno_va_pegado_a_alertas`.
- **Al unir con la limpieza de rótulos de main**, estas filas siguen su regla: ninguna repite «Fila de «Cómo amaneció»» ni «no aviso»; lo dice el título del panel.
- **Un aviso oficial sin nivel legible salía «Sin aviso»** al unirse con un tema sin dato (lo halló la revisión automática del PR 397). Ahora la fila dice «Sin nivel». Prueba: «un aviso oficial sin nivel no se vuelve «Sin aviso»…», que falla con el código anterior.
