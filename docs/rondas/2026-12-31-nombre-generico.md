# 2026-12-31 · Un solo nombre genérico en los pedidos a las fuentes

**Pedido.** Dar un nombre genérico en los pedidos y no compartir datos personales. Probar que ningún programa pida sin nombre y guardar
la regla en `AGENT.md`.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Lo que pasó: OSINERGMIN dio 403 a un comando con el nombre de fábrica de su herramienta, y se escribió que rechazaba a la nube. Con un nombre que dice qué es, la nube recibe 200 | Fila del 30 de diciembre en la sección 6 de `AGENT.md` |
| R1 | Meta: todo pedido a una fuente lleva `proyecto-datos-abiertos/1.0 (programa automatico)`, escrito en un solo lugar. Papeles: SEC, DOM, QRE, PRL | `test_el_nombre_se_escribe_en_un_solo_lugar` |
| R2 | Se leyó cada pedido del repositorio. Doce lugares escribían su propio nombre, casi todos con la dirección del repositorio. Seis herramientas y ocho pasos de n8n pedían con el nombre de fábrica | `test_ningun_programa_pide_a_una_fuente_sin_decir_su_nombre`, `test_los_flujos_de_n8n_piden_con_el_mismo_nombre` |
| R3 | Otras rutas: cambiar cada texto donde está (el siguiente programa volvería a escribir el suyo), o comprobarlo en cada pedido al correr (solo ve lo que se usa ese día). Se eligió una constante y una prueba que lee todo el código | `test_la_revision_reconoce_un_pedido_sin_nombre` |
| R4 | Equipo rojo, abajo | Las pruebas que se nombran |
| R5 | `python/enso/nombre.py`, `n8n/nombre.mjs` y sus usos. `robots.txt` cumple las reglas escritas para el nombre nuevo y para el anterior | `test_si_un_sitio_escribio_para_los_dos_nombres_se_cumplen_las_dos_reglas` |
| R6 | Las fuentes del registro, pedidas desde GitHub con el nombre nuevo y comparadas con la medición anterior. El resultado está en el pull request | Sin prueba: es una medición de la red de ese día |
| R7 | Lo que hacía falta decir: el mensaje de la prueba nombra el archivo y la línea, y dice qué escribir | `test_ningun_programa_pide_a_una_fuente_sin_decir_su_nombre` |
| R8 | `AGENT.md` («When a source refuses us»), `docs/servidor-peru.md`, `docs/n8n.md` y `docs/despliegue-cloudflare.md` | Sin prueba: es documentación |

## Decision red team

### D1 — Un nombre que no lleva ningún contacto

Alternativas: el sitio publicado como contacto, descartada porque lleva al proyecto y a quien lo hace; un correo nuevo solo para esto,
descartada porque abrir una cuenta es decisión de quien es dueño del proyecto.

1. Una fuente deja de responder con el nombre nuevo. Se midió antes de unir; si pasa después, la vigilancia de fuentes ya avisa.
2. Una fuente exige un contacto en sus reglas. Se revisaron las que publican reglas: ninguna de las que se piden hoy lo exige.
3. Quien administra una fuente no sabe a quién escribir. Trade-off T971.
4. Un sitio escribió en su `robots.txt` una regla para el nombre anterior. Se cumple igual: `test_una_regla_de_robots_para_el_nombre_de_hoy_o_el_anterior_se_cumple`.
5. Una instalación vieja manda la dirección del sitio que trae guardada. Al actualizarse deja de hacerlo: `test_el_pipeline_sale_con_ese_nombre_aunque_haya_otro_en_el_ambiente`. Antes, Trade-off T972.

### D2 — La prueba lee el código y conoce las excepciones por archivo

Alternativas: buscar el texto «User-Agent», descartada porque el problema es justo cuando no está; una lista de lo que sí va a fuentes,
descartada porque el programa nuevo no estaría en ella.

1. Un pedido por una biblioteca que la prueba no conoce. Trade-off T973.
2. Una excepción que ya no hace falta tapa un pedido nuevo del mismo archivo. La prueba falla si sobra un archivo en la lista; dentro de uno de la
   lista no mira. Trade-off T975.
3. Python y JavaScript se separan: `test_javascript_repite_el_nombre_de_python`.
4. Alguien copia el nombre de un navegador para pasar un rechazo: `test_el_nombre_dice_que_es_y_no_de_quien`.
5. Un paso de n8n toma el nombre de «Configuración» y ahí dice otro: se compara lo que ese nodo dice.

## Trade-offs

- **T971.** El nombre no dice a quién escribir. Una fuente a la que molestemos solo puede bloquearnos, y no avisarnos. Se acepta porque se pidió no
  dar datos de nadie; se compensa pidiendo despacio y parando ante un rechazo.
- **T972.** El recolector instalado en una computadora sigue mandando el nombre anterior hasta que se actualiza con «ACTUALIZAR», y los flujos de
  n8n, hasta que se vuelven a importar.
- **T973.** La prueba reconoce httpx, urllib, requests, `http.client` y el navegador automático. Un pedido con otra biblioteca o desde un
  comando de consola no lo ve.
- **T974.** `ENSO_CONTACT_URL` y `contact_url` siguen en el kit y en los flujos, sin efecto. Quitarlos toca los instaladores: va aparte.
- **T975.** Doce archivos quedan fuera de la prueba enteros, porque hoy solo piden a nuestro sitio, a GitHub o a Cloudflare. Un pedido nuevo a
  una fuente dentro de uno de ellos pasaría sin que la prueba lo vea. Se acepta: anotar cada llamada obligaría a tocar la lista en cada cambio.

## Después de la primera aprobación (31 de diciembre)

- **Dos nombres, dos políticas.** #564 encontró tres casos en que el `Allow` escrito para un nombre anulaba el `Disallow` del otro, porque se
  juntaban las reglas de los dos en una sola lista. Se trajo su corrección tal cual, con sus pruebas y su ronda
  (`2026-12-31-robots-politicas-codex.md`): el nombre que se manda usa su grupo o `*`, el anterior suma solo el suyo, y los dos deben permitir.
  Aquí se anotó además en `test_robots_gobierno.py` la función nueva que lee robots.txt, que era lo que dejaba esa rama en rojo.
- **Dos programas nuevos sin nombre.** Al unir con `main`, la prueba D2 encontró que `tools/alimentos_generales.py` (SENAMHI) y
  `tools/alimentos_periodos.py` (SIEA) pedían con el nombre de la biblioteca, el mismo descuido que hizo rechazar OSINERGMIN. Ya mandan el del proyecto.

**Queda.** Que alguien distinto de quien lo escribió lo revise (SEC, DOM, QRE, PRL).
