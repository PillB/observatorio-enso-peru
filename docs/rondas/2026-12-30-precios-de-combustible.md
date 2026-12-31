# 2026-12-30 · Precios de combustible por provincia

El lugar se propuso con dos imágenes y lo aceptaron los dos equipos en el canal ([pillb2](https://github.com/PillB/observatorio-enso-peru/pull/234#issuecomment-8222483403),
[pillb1](https://github.com/PillB/observatorio-enso-peru/pull/234#issuecomment-8223871202)). Cómo funciona: [combustibles.md](../tablero/combustibles.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas anteriores que tocan: un hueco leído como cero, una copia vieja que pasa por lectura de hoy y cifras que se sabían restando | `tablero-combustibles.test.mjs` |
| R1 | Meta: comparar el precio de una provincia con el del país sin que parezca una alerta ni un dato de existencias. Roles: DOM, QRE, UX y privacidad | `test_se_elige_con_el_teclado_y_el_foco_no_se_pierde` |
| R2 | El Excel de OSINERGMIN del 29 de diciembre: 21 123 registros, 25 departamentos y 187 provincias. El ejemplo del contrato es esa lectura | `test_lo_que_cumple_llega_igual` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `combustibles.js`, el contrato, un paso en `observatory.yml` y su fila en «Indicadores» | `test_lo_que_no_cumple_su_contrato_no_se_publica_y_queda_dicho` |
| R6 | 11 errores puestos a mano en la pantalla, con la copia intacta en verde primero. Tres no se vieron: uno sobraba y se quitó del código, y dos llevan ahora su prueba. Otros 10 daños en el documento, cada uno por su regla | `tablero-combustibles.test.mjs` |
| R7 | Sin rama, archivo cortado, un campo de más, otra unidad, media lista, sin MINEM y la fuente que deja de cambiar | `test_lo_que_no_cumple_su_contrato_no_se_publica_y_queda_dicho`, `test_si_no_llega_el_archivo_las_emergencias_siguen_y_el_cuadro_dice_sin_dato` |
| R8 | La prueba de teclado halló una falla antes de publicar: al dibujar otra vez las listas, escribir «Tumbes» dejaba a la persona en Tacna. `test_cada_subpestana_registrada_cumple_la_vara` halló otra: sin la lectura del MINEM, el título del cuadro saltaba un nivel; ahora «Sin dato» es el titular. Falta ver la primera lectura real, porque la rama todavía no existe | Sin prueba: es un informe |

## Decision red team

### Por dónde llega el dato

| Ruta | Por qué se descarta o se elige |
|---|---|
| Cada precio, un indicador del documento externo | Más de 600 indicadores que no son alertas llenarían «Indicadores» y la tabla del tema, y acercarían el documento a su tope |
| Que GitHub lea a OSINERGMIN | Desde servidores en la nube respondió 403, y un rechazo no se rodea |
| **Un documento aparte, copiado al publicar** | Elegida: es la ruta de dengue y de estaciones. Sale tarde si el sitio no se publica, y las dos fechas lo muestran |

1. Un precio alto se leería como alerta. Fixed: ningún color de nivel (`tablero-combustibles.test.mjs`).
2. Con un solo grifo, la mediana es su precio. Fixed: el esquema rechaza ese precio, la pantalla tampoco lo mostraría y su lugar en la lista es alfabético.
3. Con pocos grifos, los percentiles son el precio del más barato o del más caro. El mínimo era 5; pillb1 pidió 10 y, con la fórmula del flujo, tiene que ser 11. Fixed: con 10 o menos no se publican, y el contrato rechaza uno con 10. La mediana de 3 sigue siendo el precio de uno, sin decir de cuál. Trade-off T750.
4. El archivo podría llegar cortado y mostrar menos provincias. Fixed: los grifos del país tienen que ser la suma de sus provincias, y hacen falta 150 con diésel (regla C6).
5. El flujo corre, pero OSINERGMIN no actualiza. Fixed: el atraso cuenta desde la más vieja de las dos fechas.
6. El contrato rechaza cada lectura y nadie se entera, porque la publicación sale en verde (lo halló la revisión automática). Fixed: una incidencia a las 30 horas (`combustibles-vigila.test.mjs`).
7. El flujo se presentaba con «Mozilla/5.0» y no nombraba el proyecto. Fixed: usa el `User-Agent` de `fetch.py`, acordado con pillb1. La primera lectura así, el 30 de diciembre a las 12:22, respondió 200. Desde la noche de ese día el nombre acordado es `proyecto-datos-abiertos/1.0 (programa automatico)`, sin cuenta ni contacto; el flujo se cambia antes de encender el envío.

### Medidas

1. El promedio es más conocido que la mediana. Does not apply: un precio mal digitado lo mueve, y en el Excel los hay.
2. «La mayoría cobra» no es la mitad más uno. Does not apply: son ocho de cada diez, y la nota lo explica.
3. Ordenar por precio invita a leer un puesto. Trade-off T751.
4. La mediana del país pesa más a Lima. Does not apply: cuenta grifos, no provincias, y la frase dice en cuántos.
5. Un grifo sin registro en 30 días no aparece. Fixed: donde no hay ninguno dice que no quiere decir que no haya combustible.

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T750 | 2026-12-30 | Con 2 a 4 grifos se publica la mediana, aparte y con su cuenta | En una provincia de 3, es el precio exacto de uno de ellos | No se dice de cuál, y ocultar 24 provincias quitaría las más aisladas | Si un equipo pide un mínimo mayor |
| T751 | 2026-12-30 | A la vista van las 8 provincias más caras | Las más baratas quedan plegadas | El cuadro sirve para priorizar apoyo donde cuesta más; al elegir un departamento salen todas | Si alguien busca las más baratas |
| T752 | 2026-12-30 | La lectura depende de la computadora de un colega | Apagada, los precios envejecen | El cuadro lo dice a las 48 horas; no es un dato que avise de un peligro | Si OSINERGMIN responde desde un servidor |

Not reviewed by DOM, QRE, UX or privacy: los revisa quien aprueba el PR.
