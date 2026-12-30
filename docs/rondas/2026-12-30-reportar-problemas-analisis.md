# 2026-12-30 · Reportar problemas desde la pantalla: análisis (etapa 1 de 4)

El análisis está en [docs/qa-reportes.md](../qa-reportes.md). Esta etapa trae solo documentos.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que tocan: un despliegue anterior abierto con la misma base; una cuenta que conserva lo que ya no puede ver; lo escrito que se pierde al recargar. En PyArcana, la ventana hacía bajar 6,1 MB en cada página | `tablero_cuentas.test.mjs`, `geo_console.test.mjs`: las reglas que se reutilizan ya están probadas ahí |
| R1 | El propietario pidió el análisis de cada función, estados y permisos, riesgos y diseño, en cuatro etapas. Papeles para las siguientes: SEC, PRL, ADV, UXA, QRE | `test_every_trade_off_cited_is_in_the_ledger_once` |
| R2 | Código de PyArcana en `b2e518ff`; Cloudflare (D1, Workers), OWASP (archivos, CSV), WebKit y caniuse; los enlaces están en el análisis | Sin prueba: es lectura |
| R3 | Cinco decisiones con dos alternativas cada una; abajo | Sin prueba: no hay código. Cada «Fixed» nombra la prueba que debe traer su etapa |
| R4 | Las reglas de PyArcana se comprobaron corriendo su servidor: 42 pruebas suyas en verde y seis nuestras que confirman lo que no traemos | Sin prueba en este repositorio: el código es de otro proyecto |
| R5 | Dos documentos y una línea en el README | `test_rondas_registradas` |
| R6 | En Chromium, con la política de las consolas y nuestra `Permissions-Policy`: capturar, redibujar y mostrar con `data:` funciona; `blob:` en una imagen, no. Nueve capturas del sitio: 86 a 156 KB | Sin prueba automática: fue una medición. La etapa 2 trae la prueba de navegador |
| R7 | T610 a T618 | Abajo |
| R8 | pillb1 revisó `79e33fb8` y pidió cinco cambios: `admin` no ve lo interno por ser `admin`; la misma regla en descargas, conteos, búsquedas y duplicados; comparar horas y no códigos; cómo se cierra un arreglo del dato; y el aviso de lo que puede hacer daño, resuelto en la etapa 3. Están hechos | Sin prueba: son reglas de diseño; la tabla de etapas dice qué prueba las cubre |

## Decision red team

«Fixed» quiere decir que el diseño ya lo resuelve, y qué prueba lo tiene que mostrar al construirlo.

### D1 — Base de datos propia

Alternativas: `GEO_DB`, descartada porque la comparten tres servicios con otras cuentas; `TABLERO_DB`, descartada porque está
calculada en 356 de 500 MB y, si se llena, se detiene el Tablero.

1. Muchas capturas la llenan. Fixed: tope de 200 MB; después se guarda solo el texto (etapa 3).
2. Gasta el cupo diario de escrituras de todos. Fixed: con topes por cuenta, unas 10 filas por reporte (etapa 3).
3. El cambio y el registro de accesos quedan en bases distintas y uno falla. Trade-off T610.
4. El vínculo falta al publicar. Fixed: `/api/qa/*` responde que no está disponible y el sitio sigue igual (etapa 3).
5. Un despliegue anterior escribe en ella. Fixed: misma regla que el Tablero, sin sesión en la dirección de un despliegue (etapa 3).

### D2 — Reportan solo cuentas

Alternativas: abierto a cualquiera, descartado por el abuso y los datos de desconocidos; enlace a GitHub, descartado porque pide
cuenta allá y todo queda público.

1. El público encuentra un error y no tiene dónde decirlo. Trade-off T611.
2. Una cuenta tomada inunda. Fixed: topes por cuenta y suspensión desde «Cuentas» (etapa 3).
3. El enlace de pruebas se difunde. Fixed: solo muestra la ventana; el servidor pide cuenta (etapa 3).
4. La cuenta de quien prueba abre el Tablero sin querer. Fixed: el papel no da pantallas (etapa 3).
5. La sesión vence a mitad de un reporte. Fixed: queda guardado y se reintenta (etapas 2 y 3).

### D3 — La captura se redibuja en el navegador y viaja aparte, en crudo

Alternativas: base64 dentro del reporte, como PyArcana, descartada porque 1 MB pasa los 10 ms de procesador; un almacén de
archivos (R2), descartado porque agrega otro servicio y otro permiso para unas 680 imágenes.

1. La imagen muestra algo interno. Trade-off T612.
2. Un archivo que no es imagen. Fixed: se miran los primeros bytes y se sirve sin poder ejecutarse (etapa 3).
3. Llega el texto y no la imagen. Fixed: el reporte dice que falta y se puede reintentar (etapa 3).
4. Un teléfono no puede capturar. Fixed: se adjunta una imagen (etapa 2).
5. Alguien que no usa nuestra ventana manda una imagen sin redibujar. Trade-off T613.

### D4 — Cerrar como arreglado pide una prueba posterior

Alternativas: que cierre solo el supervisor, como PyArcana, descartada porque cierra sin que nadie pruebe; que cierre quien
reportó, descartada porque quien no responde deja todo abierto.

1. No hay una segunda persona. Trade-off T614.
2. Una prueba vieja vale para un arreglo nuevo. Fixed: cuenta desde el último `por_probar` (etapa 4).
3. Se prueba antes de que el arreglo esté publicado. Fixed: se comparan la hora de la publicación o la del dato, no el código (etapa 4).
4. Dos personas cambian lo mismo. Fixed: revisión esperada (etapa 3).
5. Se cierra un duplicado que apunta a otro duplicado. Fixed: se rechaza, también en la otra dirección (etapa 3).

### D5 — El contexto sale de una lista cerrada

Alternativas: la dirección completa, descartada porque puede llevar el código de baja de un correo o el distrito; preguntar todo,
descartada porque quien prueba no lo sabe o no lo escribe.

1. Un parámetro nuevo no se registra. Trade-off T617.
2. El distrito revela dónde vive la persona. Fixed: apagado de entrada y a la vista (etapa 2).
3. El selector copia texto interno. Fixed: nunca lleva texto de la pantalla (etapa 2).
4. Sin alias, se adivina quién reportó. Trade-off T615.
5. Un reporte grave espera sin que nadie lo vea. Fixed: correo a quienes administran, con reintentos; sin eso la etapa 3 no se publica (etapa 3).

### D6 — El público reporta solo con texto, y nadie más lo ve hasta que se acepta

Responde a la decisión del propietario de abrir los reportes. Alternativas: aceptar también sus capturas, descartada porque alguien
tendría que mirar imágenes de desconocidos; confirmar un correo antes de recibir, descartada porque obliga a guardar datos personales y
quita a la mayoría.

1. Un error de dibujo no se entiende sin imagen. Trade-off T645.
2. Nadie puede preguntarle más a quien reportó. Trade-off T646.
3. Una avalancha gasta el tope del público. Trade-off T647.
4. Alguien usa esto para pedir auxilio, o abusa de «puede hacer daño». Trade-off T648.
5. Nadie revisa y el público cree que avisó. Fixed: correo a las 24 horas; sin alguien que revise cada día no se publica (etapa 3).

## Compensaciones

- **T610.** Las cuentas viven en `TABLERO_DB` y los reportes en `QA_DB`. La historia de cada reporte se escribe junto con su cambio;
  un acceso rechazado se anota en la otra base y puede faltar si esa falla.
- **T611.** Ya no vale: el propietario decidió que el público también reporte. Ver D6.
- **T612.** Quien adjunta una imagen puede mostrar algo que no debía. Lo limitan la vista previa, el borrado inmediato y el plazo, no una revisión previa.
- **T613.** El servidor no redibuja las imágenes. Quien envíe por fuera de la ventana, con una cuenta, puede dejar datos ocultos en la foto; no se ejecutan.
- **T614.** Si hay una sola persona, quien administra puede cerrar sin segunda prueba, con el motivo escrito y a la vista.
- **T615.** Quien prueba no ve de quién es un reporte, pero en un equipo chico lo puede adivinar por lo que dice.
- **T616.** Lo borrado se puede recuperar en Cloudflare durante 7 días. No se puede apagar.
- **T617.** Un parámetro nuevo de una dirección no llega al reporte hasta que alguien lo agrega a la lista.
- **T618.** Sin medir el tiempo de prueba, no se sabe qué partes del sitio nadie probó.
- **T619.** Quien vuelve a probar no ve la captura de otra persona: trabaja con el texto y el elemento señalado. Si no alcanza, pregunta a un supervisor.
- **T645.** El público no manda capturas. Lo que se ve mal se cuenta con palabras; el contexto dice la pestaña, el equipo y el tamaño de la ventana.
- **T646.** Sin correo no se le puede responder a quien reportó desde fuera, ni avisarle que ya se arregló.
- **T647.** Alguien con muchas conexiones puede llenar los 150 reportes de un día. Ese día otros no pueden avisar; quienes tienen cuenta, sí.
- **T648.** El correo de «puede hacer daño» del público puede tardar hasta una hora y se detiene al sexto del día. En la consola se ven todos.
- **T649.** El texto se borra a los 90 días del cierre. Un problema de temporada que vuelve al año siguiente no encuentra su reporte anterior.
