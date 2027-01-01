# 2026-12-31 · Cuando una fuente nos rechaza: la causa, la ruta y quién actúa

**Pedido.** No parar ante un rechazo, como pasó con OSINERGMIN: buscar la causa, probar otras rutas antes de elegir, construir la mejor,
que falle con un mensaje claro, y buscar el mismo problema en lo demás.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | OSINERGMIN se dio por cerrada con un 403 pedido desde un solo lugar y con el nombre de fábrica de una herramienta. Lo mismo pudo pasar con otras: sus notas decían «403» sin decir desde dónde ni con qué nombre | `test_medio_diagnostico_no_cierra_una_fuente_peruana` |
| R1 | Meta: toda fuente que falla dice su causa, de una lista corta, y a quién le toca. Papeles: SEC, DOM, QRE, SRE, DSV | `test_el_aviso_dice_la_causa_a_quien_le_toca_y_que_hacer` |
| R2 | Se juntó lo que cada dirección del registro respondió fuera del Perú y en el Perú, y las que quedaron fuera del registro por un rechazo. La tabla de hoy es [`registry/RUTAS.md`](../../registry/RUTAS.md) | `test_lo_medido_manda_sobre_lo_anotado_a_mano` |
| R3 | Rutas de cada una, abajo | Las que se nombran |
| R4 | Equipo rojo, abajo | Las que se nombran |
| R5 | `causas.py`, `candidatas.py`, `rutas.py`; la sonda semanal y el recolector miden también lo que quedó fuera | `test_causas.py` |
| R6 | Simulado: rechazo en los dos lugares, comprobación con un 200, 404 de un archivo que cambia de nombre en enero, respuesta vacía, plazo vencido, y una sola medición | `test_causas.py` |
| R7 | La causa va al final del aviso `unreachable`, en el registro del Tablero y en el latido del recolector. Lo que se ve en el Tablero no cambia | `test_causas.py`, `test_relay.py` |
| R8 | `docs/operaciones.md` («Cuando una fuente no responde»), `docs/servidor-peru.md` (actualizar y volver atrás) y las filas que decían un rechazo sin su causa | Sin prueba: es documentación |

## Lo que se encontró en los cambios del 28 al 31 de diciembre

1. **IMARPE, temperatura diaria frente a la costa.** `docs/tablero/frescura.md` decía que la página no permite leerla. Respondió 200 a nuestro
   nombre el 28 de diciembre desde GitHub, n8n y el Perú. Corregido el texto; le falta un lector.
2. **ANA, puntos críticos de ríos y quebradas.** Se dejó para que una persona baje el archivo porque el servidor cortó la conexión «desde la nube».
   Nadie la pidió desde el Perú, donde otro servidor de la ANA sí responde. Ahora se mide desde los dos lugares.
3. **Datos Abiertos del Perú (SINADEF y dengue).** Tres documentos decían «página de bloqueo» o «muro antibots». El 418 es del archivo, pedido desde GitHub; el
   portal abre desde ahí, y nadie pidió el archivo en el Perú. Corregidos; se mide el portal desde los dos lugares. Hoy ninguna cifra depende de él.
4. **Perú21.** «HTTP 403 a servidores», sin fecha, lugar ni nombre. Desde GitHub mostró una comprobación el 31 de diciembre; falta medirlo en el Perú.
5. **La sonda semanal podía perder lo medido.** El trabajo tenía 25 minutos para medir y probar, y las pruebas ya pasaban de 19: el 31 de
   diciembre GitHub lo cortó y se perdieron 224 mediciones. `test_unas_pruebas_que_se_cuelgan_no_pierden_la_medicion`.
6. **Doce medios regionales que no abrían, abrieron.** Con el nombre nuevo, desde GitHub, el 31 de diciembre. Es una lectura de cada uno: no prueba que sea
   por el nombre. Ninguna de las 232 direcciones que respondía dejó de responder.
7. **Lectores que toman un rechazo por un vacío.** Se leyeron los que piden sin pasar por `enso.fetch` (camas, dengue, pronóstico, cortes, luz y
   datos sanitarios de n8n): todos fallan con el código HTTP o porque la respuesta no es del formato esperado. Ninguno publica cero.

## Decision red team

### D1 — La causa sale de comparar dos lugares con el mismo nombre

Alternativas: deducirla del código HTTP (un 403 puede ser el lugar, el nombre o un permiso), o que la escriba una persona (envejece, y es lo que falló).

1. Una falla de un día parece un rechazo. Un plazo vencido no se lee como un «no»: `test_un_servidor_de_fuera_que_calla_es_una_falla_y_uno_que_rechaza_no_se_sabe`.
   Una que ayer respondía en GitHub y hoy calla tampoco pasa a «solo responde en el Perú»: `test_una_que_ayer_respondia_en_github_y_hoy_calla_no_se_da_por_cerrada_fuera_del_peru`.
   Y si rechaza fuera y una noche se cae en el Perú, la causa es esa falla, no nuestro nombre: `test_una_mala_noche_en_el_peru_no_cierra_una_fuente_que_rechaza_a_la_nube`.
   Un rechazo de una noche en el Perú tampoco la cierra si esa semana abría: `test_un_rechazo_de_una_noche_no_borra_que_esa_semana_abria_en_el_peru`.
2. Una dirección peruana que calla fuera del Perú parece caída. Con una sola medición queda sin diagnóstico: `test_medio_diagnostico_no_cierra_una_fuente_peruana`.
   Un servidor extranjero que calla en GitHub es una falla: `test_un_servidor_extranjero_que_calla_en_github_no_es_de_los_que_solo_responden_en_el_peru`.
3. Una comprobación de robots llega con un 200. La reconoce la misma clasificación que usan n8n y el recolector.
4. El Perú se mide una vez al día y GitHub una por semana: pueden ser de días distintos. Trade-off T976.
5. Un texto «no autorizado» con un 403 se lee como rechazo del nombre. Trade-off T977.

### D2 — OSINERGMIN lo lee el flujo que ya existe, y no un segundo programa

Su página respondió 200 a GitHub con el nombre genérico el 31 de diciembre, en una sola lectura. Alternativas: leer sus archivos desde GitHub, o sumarlos al recolector del Perú. Las
dos bajan lo mismo por segunda vez.

1. La computadora que corre ese flujo se apaga. Gap: GitHub y después el recolector quedan como respaldo, sin construir. La
   tabla de rutas dice si la página sigue abierta.
2. OSINERGMIN rechaza a n8n con otro nombre. La página se mide cada noche con el nuestro desde el Perú y cada semana desde GitHub.
3. El lector de despachos ya está escrito y probado. No se conecta: su medida no pasó la prueba que se fijó antes de mirar los datos.
4. Los archivos traen nombre, RUC y dirección de cada local. Aquí solo se mide la página, nunca los archivos: `test_una_candidata_sin_su_prueba_no_entra`.
5. En enero cambia el nombre del archivo. El lector lo busca en la página y un 404 dice «su dirección ya no existe».

### D3 — Lo que quedó fuera se sigue midiendo

Alternativas: borrarlo (se vuelve a proponer sin saber qué pasó), o anotarlo en un documento (nadie lo vuelve a mirar).

1. Se le pide a quien dijo que no. A quien pide autorización, muestra una comprobación o está en manos de una persona no se le pide nada.
2. Una abre y nadie se entera. La tabla cambia con la medición; no abre un issue. Trade-off T978.
3. Se escribe a mano una causa equivocada. Las que se miden no la aceptan escrita, y las demás exigen su prueba: `test_una_candidata_sin_su_prueba_no_entra`.
4. Suma pedidos. Son siete páginas por semana desde GitHub y siete por noche desde el Perú.
5. Un recolector viejo no conoce la lista. Sigue como estaba hasta que se actualiza.

## Trade-offs

- **T976.** Las dos mediciones que se comparan pueden tener hasta una semana de diferencia. Medir GitHub cada noche daría la causa el mismo día, a cambio de unos
  200 pedidos más por noche a las fuentes. Para una duda puntual se corre la sonda a mano.
- **T977.** Un 403 no guarda el texto de la respuesta, así que «no autorizado» se distingue por el código (401 y 407) o porque una persona lo anotó con su
  prueba. Se acepta: el texto de un rechazo puede traer datos del pedido.
- **T978.** Que una fuente que rechazaba vuelva a abrir se ve en `registry/RUTAS.md`, y no manda un aviso. No es urgente, y un aviso más por cada cambio
  taparía los que sí lo son.
- **T979.** Las pruebas de la medición tienen 30 minutos, y el trabajo 80. Una prueba colgada ocupa un equipo de GitHub más tiempo que antes.

**La revisión de #550** encontró que una sola mala noche en el Perú decía «no acepta nuestro programa», y que un servidor extranjero caído pasaba por «solo
responde en el Perú». Corregido, con sus pruebas. De paso, la tabla ya no olvida el último día bueno cuando una fuente falla:
`test_una_mala_noche_no_borra_el_ultimo_dia_que_respondio`. En la tabla del 31 de diciembre cambió una fila, la de Wayback Machine.

**Lecturas de la noche del 30 de diciembre.** Desde una computadora en el Perú, a las 22:28 de Lima, una visita a cada una en un navegador Chrome con
nuestro nombre: abrieron la portada de datosabiertos.gob.pe, el feed de Perú21, el mapa público de la SUTRAN y los visores de Provías Nacional y del MTC,
que desde la nube no responden. Un navegador no pide igual que el recolector: se anotan como pista, y los dos visores entran a la lista para medirlos.

**La SUTRAN sale de la lista.** El dueño decidió el 1 de enero de 2027 que en el Tablero va solo el enlace a su página, que ya está. No queda nada pendiente
con ella, así que `registry/RUTAS.md` ya no la nombra; su respuesta sigue anotada en `docs/tablero/externo.md`, para que nadie vuelva a probar.

**Las direcciones que ya no servían.** Cinco no tenían nombre en internet, ni pedidas desde GitHub ni desde el Perú, y el SPIJ contestaba en el Perú con
una página de 172 bytes que se leía como «HTML casi vacío». Se buscó dónde está hoy cada una:

| Antes | Ahora | Con qué se sabe |
|---|---|---|
| INDECI, portal anterior | sus compendios e informes desde 2003 están en portal.indeci.gob.pe | el buscador lista esas páginas y sus PDF; ese servidor lo lee cada noche el recolector del Perú; desde GitHub no contesta en la medición de las 04:35 UTC; el recolector del Perú la pide desde que se actualice |
| BNP, catálogo | bnp.gob.pe/colecciones/catalogo | el buscador la lista; desde GitHub no contesta en la medición de las 04:35 UTC; el recolector del Perú la pide desde que se actualice |
| SPIJ | spijweb.minjus.gob.pe | el buscador la lista; desde GitHub no contesta en la medición de las 04:35 UTC; el recolector del Perú la pide desde que se actualice |
| Reconstrucción con Cambios | sus publicaciones en gob.pe; las obras pasaron a la ANIN | respondió 200 a GitHub, con 200 KB, en la medición de las 04:35 UTC. No se halló la lista de intervenciones por distrito |
| BNP, repositorio | nada | no se halló otra dirección: sale del registro |
| BVPAD | nada | gob.pe la sigue ofreciendo y su nombre no existe: se sigue midiendo por si vuelve |

### D4 — Saber a dónde se mudan antes de que apaguen la dirección vieja

Cuando un nombre desaparece ya no dice a dónde ir. Mientras contesta, casi siempre lleva a la dirección nueva, y la sonda la seguía sin anotarla
(`python/enso/mudanza.py`). Alternativas: cambiarla sola en el registro (una redirección puede ser de un día, o de un router), o buscar a mano cada vez.

1. Una página completa trae un `location=` de un menú. Solo se leen páginas de hasta 2 000 bytes: `test_una_pagina_que_solo_lleva_a_otra_parte_dice_a_donde`.
2. El Perú se mide desde una casa, y su router puede llevar a su propia página. No se publica, ni tampoco lo que va tras el «?»: `test_la_medicion_anota_a_donde_lleva_y_nunca_un_equipo_de_la_casa`.
3. Pasar a https o poner el «www.» parece una mudanza. No cuenta: `test_mudarse_es_cambiar_de_servidor`.
4. El servidor entero va a la portada de otro. La tabla lo dice y una persona decide: `test_la_tabla_dice_a_donde_se_mudo_antes_de_que_la_apaguen`.
5. Gap: se mide una vez por semana desde GitHub, y n8n no lo anota. Una mudanza se ve en días, no en horas. Trade-off T985.

- **T985.** La dirección nueva se propone en `registry/RUTAS.md` y no se cambia sola. Cuesta que alguien la lea; cambiarla sola podría dejar el registro
  pidiendo la página equivocada sin que nadie lo note.

**Queda.** Que alguien distinto de quien lo escribió lo revise (SEC, DOM, QRE, SRE, DSV).
