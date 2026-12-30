# Reportar problemas desde la pantalla: análisis del módulo de QA de PyArcana y diseño para el Observatorio

Quien prueba el Observatorio debería poder reportar un problema donde lo ve; el reporte llega a un panel, otra persona
vuelve a probarlo y alguien lo cierra. PyArcana ya lo hace. **Etapa 1**: este análisis. **Etapa 2**: la ventana en el navegador,
en uso con el enlace de pruebas. **Etapa 3**: el servidor y la consola, construidos y apagados; ver [Cómo se usa](#cómo-se-usa) y
[Encenderlo](#encenderlo). **Etapa 4**: volver a probar y cerrar como arreglado, en la misma consola.

Se leyó PyArcana en [`b2e518ff`](https://github.com/PillB/pyarcana/tree/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad). También se corrieron sus pruebas de reportes (42, todas en verde) y seis
pruebas nuestras contra su servidor. No se entró a pyarcana.dev con una cuenta.

## En corto

- **No se copia ningún archivo.** Allá es React y un Worker propio; acá, JavaScript sin compilación y Pages Functions.
  Se traen las reglas y los límites, y se escribe de nuevo.
- **Se apoya en las cuentas del Tablero** (#458): dos papeles nuevos, `probador` y `supervisor`, cerrados hasta que
  alguien los dé. Sin ingreso con Google ni pagos.
- **Base propia, `QA_DB`.** Un exceso de reportes o de capturas no debe dejar sin espacio al Tablero.
- **Se corrigen seis cosas de PyArcana**, la principal: allá se puede cerrar un reporte sin que nadie lo haya vuelto a probar.
- **El propietario tomó cuatro decisiones**, abajo. Encender el servidor necesita además su permiso.

## Qué hay en PyArcana y qué hacemos

**Copiar** es traer la regla igual, escrita de nuevo. **Adaptar** es traerla con cambios. **Dejar** es no traerla.

### En el navegador

| Función | Archivo | Qué hacemos | Por qué |
|---|---|---|---|
| Ventana con tres pestañas: reportar, sesión, revisar | [QAHarness.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHarness.tsx) | Adaptar | Acá, dos: «Reportar» y «Mis reportes». Revisar va en la consola, que ya tiene sesión |
| Botón en todas las páginas y Ctrl/⌘ + Alt + Q | [QAHarness.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHarness.tsx), [hotkeys.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/hotkeys.ts) | Adaptar | El botón y el atajo existen solo en el navegador que activó las pruebas. La regla del teclado se copia, porque distingue AltGr y la tecla Option, pero sin ⌘: en Mac, ⌘ + ⌥ + Q [cierra el navegador](https://support.apple.com/en-au/guide/mac-help/quit-apps-mchl834d18c2/mac) |
| Formulario: categoría, causa, gravedad, título, descripción, esperado, obtenido, pasos, mejora | [qa-session.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/qa-session.ts) | Adaptar | Categorías nuestras. La causa se deja: quien prueba no la puede saber. Obligatorio: título y qué pasó |
| Foto del contexto al abrir | [QAHarness.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHarness.tsx) | Adaptar | Se congela al abrir, como allá. Lista cerrada de campos; ver «Contexto» |
| Lectura de la sección desde la página | [QAFooterBridge.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAFooterBridge.tsx) | Adaptar | Se copia la lección de su [#72](https://github.com/PillB/pyarcana/pull/72): la ventana hacía bajar 6,1 MB en cada página. Acá se lee la ruta al abrir, sin un observador permanente |
| Señalar un elemento | [ElementPicker.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/ElementPicker.tsx) | Adaptar | Solo funciona con el puntero. Falta la ruta con teclado: Tab para moverse, Enter para elegir, Escape para salir |
| Selector del elemento | [element-selector.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/element-selector.ts) | Adaptar | Se copia comprobar que apunta a uno solo, con el id o la ruta. Se dejan el `aria-label` (puede nombrar un distrito), los id con cifras y copiar hasta 90 caracteres del texto de la pantalla: en el Tablero puede ser interno |
| Capturar la pantalla | [QAHarness.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHarness.tsx) | Adaptar | Funciona con nuestras reglas de seguridad. En la mayoría de los teléfonos no existe: ahí se adjunta una imagen |
| Recomprimir la imagen | [qa-report.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/cloud/qa-report.ts) | Adaptar | Se copia volver a dibujarla, que quita el lugar y los datos de la foto. Tope de 300 KB en vez de 1 MB |
| Guardar antes de enviar | [qa-session.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/qa-session.ts) | Copiar | Guarda en IndexedDB, con respaldo, y aparta lo dañado sin perder lo demás |
| Borrador | [QAHarness.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHarness.tsx) | Adaptar | Allá vive solo en memoria: recargar lo pierde. Acá se guarda mientras se escribe |
| Exportar, importar, compartir, correo | [qa-session.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/qa-session.ts), [QAHarness.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHarness.tsx) | Adaptar | Exportar e importar, sí. Importar no debe pisar un reporte con el mismo número, como hace allá. Compartir y correo se dejan |
| Enviar uno o todos, sin duplicar | [qa-report.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/cloud/qa-report.ts), [QaCloud.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/QaCloud.tsx) | Copiar | El número lo pone el navegador y el servidor reconoce el reenvío. La consola del Tablero ya reconoce un reenvío así (`tablero-envio.js`) |
| Correo de contacto para quien no tiene cuenta | [QaCloud.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/QaCloud.tsx) | Dejar | Es un dato personal que no hace falta: quien reporta tiene cuenta |
| Tiempo y secciones probadas | [qa-session-stats.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/qa-session-stats.ts), [useQaSessionStats.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/useQaSessionStats.ts), [qa-sessions.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/cloud/qa-sessions.ts) | Dejar | Se envía solo cada cinco minutos y mide a la persona. El sitio promete no identificar a nadie ([analítica](analitica-uso.md)) |
| Modo de prueba y anuncios | [qa-mode.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/cloud/qa-mode.ts), [QaCloudSlots.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/QaCloudSlots.tsx) | Dejar | No hay anuncios. Se trae una sola idea: la visita de quien prueba no se cuenta en la analítica |
| Tutorial con ejercicios | [QATour.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QATour.tsx), [qa-tour-content.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/qa-tour-content.ts), [qa-tour-layout.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/qa-tour-layout.ts) | Dejar | Enseña a separar 9 categorías, 8 causas y 4 gravedades. Con menos opciones y una frase de ayuda en cada una no hace falta |
| Ayuda en cada control | [QAHint.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/course/QAHint.tsx) | Adaptar | Texto siempre a la vista, no un globo: igual en teléfono, teclado y lector de pantalla |
| Página `/qa` | [QaSitePage.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/QaSitePage.tsx), [qa-links.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/cloud/qa-links.ts) | Adaptar | Pasa a ser la vista de `probador` dentro de la consola. No hay página pública de reportes |

### En los paneles

| Función | Archivo | Qué hacemos | Por qué |
|---|---|---|---|
| Lista con filtros y detalle | [ReportBrowser.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/ReportBrowser.tsx), [ReportDetail.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/ReportDetail.tsx), [AdminReports.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/admin/AdminReports.tsx) | Adaptar | Con las piezas de `public/admin/`. El texto entra siempre como texto, nunca como HTML |
| Anotar «me pasa», «no me pasa», «ya está arreglado» | [ReportChecks.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/ReportChecks.tsx), [qa-review.ts](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/lib/cloud/qa-review.ts) | Adaptar | Se copian las tres respuestas. Cada una lleva la publicación que se probó |
| Cola del supervisor, equipo y míos | [QaWorkspace.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/admin/QaWorkspace.tsx) | Adaptar | La cola cuenta solo las pruebas hechas después del último arreglo |
| Conteos y descargas | [AdminQa.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/admin/AdminQa.tsx) | Adaptar | Por estado, gravedad, pestaña y publicación. Sin conteos por persona |
| Dar y quitar papeles | [AdminTesters.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/admin/AdminTesters.tsx) | Dejar | Ya lo hace «Cuentas» en la consola del Tablero |
| Panel general | [AdminPage.tsx](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/src/components/account/admin/AdminPage.tsx) | Dejar | Se agrega «Reportes» a la consola que existe |

### En el servidor

| Función | Archivo | Qué hacemos | Por qué |
|---|---|---|---|
| Recibir reportes, con topes | [reports.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/reports.mjs) | Adaptar | Se copia la idea: topes por cuenta, por día y en total, y guardar el texto aunque la imagen no entre. También sus topes por red, porque se reporta sin cuenta; se hacen como en el boletín |
| Validar lo recibido | [report-input.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/report-input.mjs) | Adaptar | Se copian las listas cerradas y mirar los primeros bytes de la imagen. La imagen va aparte y sin base64; ver «Capturas» |
| Clasificar, nota, duplicados | [report-triage.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/report-triage.mjs) | Adaptar | Faltan una tabla de pasos permitidos y evitar que dos personas se pisen |
| Volver a probar | [report-verify.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/report-verify.mjs) | Adaptar | Se copia: una prueba por cuenta y no cambia el estado. Acá, además, es obligatoria para cerrar |
| Conteos y descargas CSV y JSON | [qa-admin.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/qa-admin.mjs) | Adaptar | Se copia desarmar fórmulas, que `tablero-registros.js` ya hace. Sin imágenes en la descarga |
| Tiempo de prueba | [qa-sessions.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/qa-sessions.mjs) | Dejar | Igual que en el navegador |
| Permisos y papeles | [gate.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/gate.mjs), [roles.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/roles.mjs) | Dejar | Se usan `tablero-permisos.js` y `tablero-cuentas.js`. Se copia que un papel pueda vencer, que ya existe |
| Registro de cambios | [audit.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/audit.mjs) | Adaptar | Una tabla de hechos que solo crece, escrita junto con el cambio |
| Borrado por antigüedad | [retention.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/retention.mjs) | Adaptar | Plazos más cortos: desde el cierre y, si nadie lo cierra, desde que llegó. Nunca desde el último cambio |
| Rutas y tablas | [router.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/router.mjs), [schema.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/src/schema.mjs) | Adaptar | Rutas `/api/qa/*` y tres tablas en `QA_DB` |
| Pruebas | [reports.test.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/tests/reports.test.mjs), [report-verify.test.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/tests/report-verify.test.mjs), [qa.test.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/tests/qa.test.mjs), [qa.e2e.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/e2e/qa.e2e.mjs), [team.e2e.mjs](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/e2e/team.e2e.mjs) | Adaptar | Sirven como lista de casos; se escriben de nuevo con nuestras herramientas |
| Guía de rutas y límites | [README.md](https://github.com/PillB/pyarcana/blob/b2e518ff86ffb2aabe5e85c9b2486d5ff57796ad/workers/billing/README.md) | Adaptar | Una guía propia en la etapa 3. La de allá dice en una parte que los reportes nunca se borran, y el código sí los borra |

`src/app/api/feedback` y `AdminFeedbackPanel.tsx` son otro camino de PyArcana y no entran aquí.

## Qué no traemos como está

Lo comprobamos corriendo su servidor en `b2e518ff`. No son accesos indebidos: son reglas que a nosotros no nos sirven.

| Allá | Acá |
|---|---|
| Un supervisor puede cerrar un reporte propio sin que nadie lo haya probado | Cerrar como arreglado pide una prueba posterior al arreglo, y no cierra quien reportó |
| Un reporte cerrado y vuelto a abrir regresa a la cola por una prueba vieja | Solo valen las pruebas hechas después del último arreglo |
| Si dos supervisores guardan a la vez, el segundo pisa al primero sin aviso | El segundo recibe un aviso y ve el cambio del primero (como en la consola de lugares) |
| Quien prueba ve el alias de quien reportó | Ve «yo» u «otra persona», también en la respuesta del servidor |
| Volver a guardar el mismo estado reinicia el plazo de borrado | El plazo sale de la fecha de cierre, que no se mueve |
| Se guarda la dirección completa de la página | Solo la pestaña y parámetros de una lista: nuestras direcciones pueden llevar el código para confirmar o dar de baja un correo, o un distrito |

## Estados

| Estado | Qué significa |
|---|---|
| `nuevo` | Llegó y nadie lo ha mirado |
| `aceptado` | Es un problema y hay que arreglarlo |
| `en_curso` | Alguien lo está arreglando |
| `por_probar` | El arreglo **ya se ve en el sitio** y falta volver a probar. Unir un cambio no basta: el sitio se publica después |
| `cerrado` | Con un motivo: `arreglado`, `duplicado`, `no_se_hara` o `no_pasa` |

| De | A | Condición |
|---|---|---|
| `nuevo` | `aceptado` | |
| `aceptado` | `en_curso` | |
| `aceptado`, `en_curso` | `por_probar` | Se anota desde cuándo se ve el arreglo; ver abajo |
| `por_probar` | `cerrado` (`arreglado`) | Al menos una prueba «ya está arreglado» hecha con esa hora o una posterior, y ninguna «me pasa» más reciente |
| `por_probar` | `en_curso` | Todavía pasa |
| `nuevo`, `aceptado`, `en_curso`, `por_probar` | `cerrado` (otro motivo) | Motivo escrito. Un duplicado apunta a un reporte que no es duplicado |
| `cerrado` | `aceptado` | Se reabre con motivo; borra la fecha de cierre y ya no valen las pruebas anteriores |

Cualquier otro paso se rechaza. Todo cambio lleva la revisión que la persona estaba viendo: si ya cambió, no se guarda.

**Desde cuándo se ve el arreglo.** Se comparan horas, nunca códigos: `gitSha` no dice cuál va primero, y el sitio se vuelve a
publicar con el mismo código y datos nuevos. Se guarda como referencia. Al pasar a `por_probar` se elige una de dos:

| Tipo de arreglo | Qué se anota | Qué prueba vale |
|---|---|---|
| Del sitio (código o texto) | `generatedAt` de la primera publicación que lo trae | La hecha viendo esa publicación o una con hora posterior |
| Del dato (fuente caída, dato viejo o equivocado) | La fuente o el indicador, y la hora del dato que ya está bien. No pide código nuevo | La hecha viendo ese dato con esa hora o una posterior |

Cada prueba guarda las horas que la persona tenía en pantalla. La de la publicación la toma la consola al tocar «Abrir la pantalla del
reporte»; la del dato la escribe quien prueba, porque cada dato dice su hora en otro lugar. Si es anterior al arreglo, se guarda, no
cuenta para cerrar y la página pide recargar. Cada paso a `por_probar` es una vuelta nueva: las pruebas de otra vuelta no valen.

**Quién cierra.** Como arreglado, no puede cerrarlo quien reportó ni quien hizo la única prueba. Quien reportó sí puede
ser quien vuelve a probar, y es lo mejor: vio el problema. [WebKit](https://webkit.org/bug-life-cycle) lo hace así. Con dos personas alcanza: una reporta y
prueba, la otra arregla y cierra. Si no hay nadie más, quien administra puede cerrar escribiendo por qué, y queda anotado. Aun así hace falta una prueba que valga, aunque sea suya.

## Permisos

| Acción | Sin cuenta | `probador` | `supervisor` | `admin` |
|---|---|---|---|---|
| Escribir un reporte y exportarlo (etapa 2) | Sí, con el enlace de pruebas | Sí | Sí | Sí |
| Enviarlo | Sí, solo texto | Sí, con capturas | Sí | Sí |
| Ver los reportes del sitio público | No | Sí, sin saber de quién. Los del público, desde que alguien los acepta | Sí | Sí |
| Ver los reportes del Tablero interno | No | Solo si su cuenta ve esa pantalla y lo interno | Igual | Igual: ser `admin` no basta |
| Ver capturas | No | Las suyas | Sí | Sí |
| Borrar el texto y las capturas | No | No; lo pide | Sí | Sí |
| Anotar una prueba | No | Sí | Sí | Sí |
| Cambiar el estado, cerrar, nota interna | No | No | Sí | Sí |
| Ver el usuario de quien reportó | No | No | Sí | Sí |
| Descargar CSV o JSON | No | No | Sí | Sí |
| Dar los papeles | No | No | No | Sí, en «Cuentas» |

- Los papeles son entradas nuevas en `ROLES` y `PERMISOS`. Una cuenta con `probador` y ninguna pantalla no ve el Tablero.
- Los permisos se leen en cada solicitud: quitar un papel vale enseguida.
- **Un reporte que la cuenta no puede ver no existe para ella.** La misma regla, en una sola función del servidor, rige la lista, el
  detalle, la búsqueda, los conteos, las capturas y las descargas. Pedirlo por su número responde como si no existiera.
- Si un duplicado apunta a un reporte que la cuenta no puede ver, dice solo «Duplicado de un reporte que su cuenta no puede ver»,
  sin número, título ni texto. Tampoco se puede marcar un duplicado de algo que no se ve.
- Cada reporte guarda dónde nació (sitio público o pantalla del Tablero). Lo pone el servidor según la ruta de envío y no se
  cambia después: así un texto interno no pasa a la lista pública.
- Rigen las reglas de la consola: mismo origen, sesión de 12 horas, `X-Tablero-Usuario`, Access si está puesto, y nada de sesión en
  la dirección de un despliegue.

### Cuando cambia la cuenta

En un equipo compartido, o con otra pestaña abierta, la cuenta puede cambiar mientras algo va y viene.

- **Un reporte sale a nombre de una cuenta solo si la ventana lo decía.** La página manda qué cuenta mostraba (`X-Tablero-Usuario`). Sin ese dato
  se recibe como del público, con sus topes, aunque haya una sesión abierta. Si la cuenta ya no es esa o la sesión venció, se rechaza y se dice.
- **Se guarda o se envía según lo que decía el botón al tocarlo.** «Guardar el reporte» no lo envía, aunque el servidor conteste en ese momento.
- **En la consola, una respuesta que llega después de salir se descarta**: ni la ficha, ni los números, ni la descarga, ni un error. Al salir se borra también lo que se buscó.

## Reportes del público

El propietario decidió que **cualquiera que visita el sitio puede reportar**, sin cuenta. Los papeles siguen para lo demás: volver a
probar, clasificar y cerrar.

| Regla | Por qué |
|---|---|
| Solo texto y contexto. Las capturas, solo con cuenta | Una imagen de un desconocido puede traer datos de otra persona o algo ilegal, y alguien tendría que verla. T645 |
| No se pide nombre, correo ni teléfono, y la ventana dice que no los escriban | Lo que no se recibe no se cuida. Por eso tampoco se puede responder: T646 |
| Llega como `nuevo` y solo lo ven `supervisor` y `admin` hasta que alguien lo acepta | Nada escrito por un desconocido sale antes de que una persona lo lea. Nunca se publica en el sitio |
| Topes por conexión: 5 al día. Por red: 30 al día | Como en el boletín: un hash con sal del día, que se borra al día siguiente. No se guarda la IP |
| Tope del público: 150 al día. Las cuentas tienen el suyo aparte | Una avalancha del público no deja sin sitio a quien prueba. T647 |
| Con dos enlaces o más, o repetido, va al final de la lista con una marca | No se rechaza solo: puede ser verdad |
| Sin prueba de «no soy un robot» de otra empresa | Pediría abrir las reglas de seguridad del sitio a su código |
| Un campo que una persona no ve; si llega lleno, no se guarda | Frena a los robots simples, sin molestar a nadie |

**La revisión diaria.** La consola muestra cuántos esperan y desde cuándo. Si uno del público pasa 24 horas en `nuevo`, sale un correo al día,
uno solo, con la cantidad y el enlace. Sin alguien que los lea cada día, esto no se publica.

**«Puede hacer daño», del público.** También pide correo, pero juntos: uno por hora y seis al día como máximo, aparte de los de las cuentas.
Así un bromista no llena el correo ni tapa el aviso de quien prueba. T648.

**Dónde va.** Cuando el servidor funcione, un enlace al pie de cada página, bajo «¿Vio un error?». El botón flotante sigue solo con
`?pruebas=1`. Con el enlace también se ve el aviso de que esto no es para emergencias. Mientras no haya servidor, el público no ve nada.

**Datos personales.** Alguien puede escribir los suyos aunque se le pida que no. Quien clasifica puede borrar el texto en el momento, y
el pie de la ventana dice qué se guarda, para qué y cuánto tiempo. Ese texto lo tiene que ver un abogado, como el del boletín.

## Diseño

### Activar las pruebas

Un enlace con `?pruebas=1` muestra el botón «Reportar un problema» en ese navegador, y la ventana trae cómo apagarlo. La
ventana se descarga recién al abrirla: quien visita el sitio no baja nada más. Usa los colores y piezas que ya hay. En el Tablero no se
agrega ningún botón hasta que se decida su lugar. Activarla no da ningún permiso; el
servidor decide al enviar. Sus partes llevan el prefijo `rep-`: `qa-` ya es del Asistente (`ruta.js`). La ventana dice arriba: «Esto no es para emergencias. Bomberos 116, Defensa Civil 115».

### Contexto

Se muestra completo antes de enviar, y cada dato opcional se puede quitar.

| Dato | Cómo |
|---|---|
| Pestaña, vista, periodo e indicador | De una lista cerrada; un parámetro que no está en ella no se guarda |
| Región o distrito elegido | **Apagado de entrada.** Se agrega si el problema es de ese lugar |
| Versión A o B del sitio y del mapa | La que se ve |
| Publicación y hora del dato | `gitSha` y `generatedAt` |
| Equipo | «Chrome en Windows» y el tamaño de la ventana, no la identificación completa del navegador |
| Elemento señalado | Selector comprobado; nunca el texto de la pantalla |

**Categorías:** dato equivocado, dato viejo, fuente caída, mapa, texto, diseño, accesibilidad, no funciona, otro.
**Gravedad:** puede hacer daño (por ejemplo, un aviso oficial con otro nivel), no se puede usar, molesta, detalle.

### Capturas

- **Reglas del sitio: no cambian.** Con la política actual, `blob:` está bloqueado en imágenes y sigue así. En Chromium, con
  la política estricta de las consolas, sí se pudo capturar la pestaña, dibujarla, recomprimirla y mostrarla con `data:`.
- **Tamaño.** Nueve pantallas del sitio, en 1366 × 768, 1920 × 1080 y teléfono: de 86 a 156 KB en JPEG, con el lado mayor en
  1600 px. Con un tope de **300 KB** hay margen. Hasta dos por reporte.
- **Van aparte del texto y en crudo.** Convertir base64 de 1 MB tomó 12 ms de procesador en nuestro equipo, y el plan
  gratuito de Workers da [10 ms por solicitud](https://developers.cloudflare.com/workers/platform/limits/). Si la imagen falla, el texto ya llegó.
- **El servidor** acepta solo JPEG y WebP, mira los primeros bytes y no confía en el tipo declarado. Al mostrarla, prohíbe
  adivinar el tipo y ejecutar nada ([OWASP](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)).
- **Antes de enviar** se ve la imagen y se puede quitar. En las pantallas internas del Tablero no hay captura.
- **Teléfonos:** Chrome y Firefox en Android no ofrecen capturar, y Safari en iPhone recién desde la 27
  ([caniuse](https://caniuse.com/mdn-api_mediadevices_getdisplaymedia)). Se adjunta una imagen, con el mismo tratamiento.

- **Después de «Borrar lo que escribió»** ese reporte no recibe más capturas, tampoco una que ya venía en camino. A quien la envía se le dice,
  y no se le ofrece reintentar.

### Aviso de lo que puede hacer daño

Un aviso oficial con otro nivel no puede esperar a que alguien abra la consola. Es parte de la etapa 3, y sin esto no se publica.

1. Al recibir un reporte con esa gravedad, el servidor pide un correo a quienes administran. Usa el camino que ya manda los correos
   del boletín (`BOLETIN_MAIL_WEBHOOK`, con n8n y Gmail).
2. El correo dice que hay un reporte así y trae el enlace a la consola. Nada más: ni el texto, ni la captura, ni quién reportó. Las frases están
   fijas en el flujo de n8n, y así nadie puede hacer que el Observatorio mande un correo con palabras suyas.
3. Del público, si el correo de esa hora ya salió por otro reporte, la ventana lo dice: el que avisa del suyo sale en una hora, o mañana.
4. El pedido se anota junto con el reporte. Si el correo falla, queda pendiente y lo reintenta el robot de cada hora. Quien reportó
   ve si el aviso salió o si debe avisar por otra vía.
5. Si en 4 horas nadie lo mueve de `nuevo`, sale otra vez, y así hasta tres veces. Un tope por día evita que una cuenta llene el correo.
6. La consola lo muestra primero, arriba de todo.

A quién se envía y activar el envío necesitan el permiso del propietario. Las direcciones van en la configuración, nunca en el repositorio.

### Base de datos

| Opción | A favor | En contra |
|---|---|---|
| `GEO_DB` | Ya existe | La comparten lugares, analítica y boletín, y sus cuentas son otras |
| `TABLERO_DB` | Tiene las cuentas | Se calculan [356 MB de 500 a los 180 días](tablero/interno.md); las capturas no caben, y si se llena se detiene el Tablero |
| **`QA_DB`, nueva** | Un exceso se queda ahí. Se puede borrar entera | Un vínculo más. El cupo de escrituras se sigue contando como uno por cuenta de Cloudflare |

El plan gratuito da [10 bases, 500 MB cada una](https://developers.cloudflare.com/d1/platform/limits/) y [100 000 filas escritas al día](https://developers.cloudflare.com/d1/platform/pricing/). Un reporte con su historia escribe unas 10
filas contando índices: 60 al día serían 600, menos del 1 % del cupo.

Tres tablas para los reportes: `reportes`, `reporte_imagenes` y `reporte_hechos` (cada cambio, nota y borrado). Un hecho no se puede cambiar, y se
borra solo junto con su reporte al vencer el plazo. El cambio y su hecho se escriben juntos o no se escriben. Dos más, de servicio: `avisos` (los
correos pedidos) y `topes` (los códigos del día). Las cuentas se leen de `TABLERO_DB` en cada solicitud.

**Topes de una cuenta:** 20 reportes por hora y 60 por día por cuenta; 200 MB de imágenes y 50 MB de texto en total. Al llegar al tope de
imágenes se guarda el texto y se dice. Con 300 KB por captura caben unas 680.

**Reenviar no duplica:** el par cuenta y número de reporte es único. Lo mismo otra vez recibe la misma respuesta; el mismo número
con otro contenido se rechaza y no pisa nada.

**Borrado:** lo mueve el robot que ya escribe cada hora en el Tablero, porque Pages no tiene reloj, y también cada envío.

### Si algo falla

| Falla | Qué pasa |
|---|---|
| Sin red o servidor caído | El reporte queda en el navegador como «sin enviar», con «Reintentar» y «Exportar» |
| Sesión vencida | Igual; se ingresa en otra pestaña y se reintenta |
| `QA_DB` caída o llena | Lo dice. El sitio y el Tablero no se enteran |
| El navegador no deja guardar | Se avisa **antes** de escribir y se ofrece exportar |
| Alguien cierra un reporte mientras otra persona lo prueba | La prueba se guarda y aparece en el reporte cerrado. Si dice «todavía pasa» y llega antes, no se cierra como arreglado |

## Riesgos

| Riesgo | Qué lo contiene | Queda |
|---|---|---|
| Una captura muestra datos internos o personales | Sin captura en el Tablero interno, vista previa, borrado inmediato, plazo corto | Quien adjunta una foto puede mostrar cualquier cosa. T612 |
| Texto con código o fórmulas | Entra como texto; el CSV desarma fórmulas ([OWASP](https://community.owasp.org/attacks/CSV_Injection)) | Probar con los dos |
| Un archivo disfrazado de imagen | Se redibuja, se miran los bytes y se sirve sin poder ejecutarse | |
| Alguien inunda de reportes | Topes por conexión, por red y para todo el público, aparte de los de las cuentas, en base aparte | Quien cambie de red puede gastar el tope del público de ese día. T647 |
| Un reporte falso hace cambiar un aviso | Un reporte nunca cambia un dato. Quien arregla va a la fuente oficial | |
| Alguien cree que reportar es pedir ayuda | El texto con los teléfonos, arriba y otra vez al enviar | Pesa más ahora que reporta el público: alguien puede escribir una emergencia igual. T648 |
| Un desconocido escribe insultos o datos de otra persona | Nadie más lo ve hasta que se acepta; se puede borrar al leerlo | Quien clasifica sí lo lee |
| Un problema que puede hacer daño espera días | Correo inmediato a quienes administran, con reintentos, y primero en la consola | Si n8n está caído, sale con hasta una hora de atraso. Alguien tiene que leer el correo |
| Se identifica a quien prueba | Sin alias, sin correo y sin tiempo de prueba | En un equipo de dos o tres se adivina. T615 |
| Copias después de borrar | D1 permite volver atrás [7 días](https://developers.cloudflare.com/d1/reference/time-travel/) en el plan gratuito | El borrado es definitivo a los 7 días. T616 |
| La ventana rompe el sitio | Se descarga aparte y solo al abrirla | Una prueba compara lo que baja una visita normal |

## Las cuatro decisiones

Las tomó el propietario el 30 de diciembre de 2026.

| Pregunta | Decisión | Lo que recomendábamos |
|---|---|---|
| Quién puede reportar | Cualquiera que visita el sitio. Ver «Reportes del público» | Solo cuentas con `probador` |
| Si va en el Tablero interno | Sí, después del sitio público, solo texto. Antes se pregunta en el PR 234 dónde va el botón | Lo mismo |
| Quién es supervisor | Quienes administran, más una persona que no sea quien arregla. Su nombre no se escribe en el repositorio | Lo mismo |
| Cuánto se guarda | Desde el cierre: capturas 7 días, texto 90 días | 30 días y un año |

**Si nadie lo cierra** también hay un final, porque un reporte abierto no puede guardar datos para siempre: la captura se borra a los
30 días de llegar y el texto a los 180. Es una propuesta nuestra; la decisión solo cuenta desde el cierre. A los 150 días la consola avisa cuántos se van a borrar.
Con 90 días de texto se pierde la historia de un problema que vuelve más tarde: T649.

## Cómo se usa

1. Quien prueba abre el sitio con `?pruebas=1`. Aparece el botón «Reportar un problema», también con Ctrl + Alt + Q (en Mac, Ctrl + ⌥ + Q). Se recuerda
   en ese navegador; se quita desde la ventana o con `?pruebas=0`. Mientras está, esas visitas no se cuentan en la medición de uso.
2. Se escribe el reporte. Abajo se ve todo lo que va con él, y se puede desmarcar. El periodo y el indicador entran si están en la
   dirección (por ejemplo `serie`, `desde`, `hasta`); lo que se elige en la página y no cambia la dirección hay que contarlo.
3. Primero se guarda en ese navegador. **Con el servidor apagado, que es como está hoy, ahí termina:** en «Mis reportes» se exporta un archivo y la
   persona lo manda. Si pasan de 200 reportes o de 30 MB, sale en partes. Otra persona lo importa; lo repetido no entra dos veces.
4. **Con el servidor encendido,** el botón dice «Enviar el reporte». Con una cuenta van también las imágenes; sin ella, solo el texto. La
   ventana dice el número que le tocó y, si puede hacer daño, si el correo de alerta salió. Si el envío falla, el reporte
   queda como «Sin enviar» y se reintenta con un botón: no hay reintento solo.
5. Quien supervisa entra a `/admin/reportes.html`. Ve cuántos del público esperan y desde cuándo, busca, abre, cambia el estado, anota, borra
   el texto y descarga. Quien prueba entra a la misma página y ve los suyos y los aceptados, sin botones para cambiarlos.
6. **Volver a probar.** Cuando quien supervisa pasa un reporte a «Por probar», aparece en «Me toca probar» de cada cuenta que prueba. Se abre la
   pantalla desde ahí, se mira y se dice: ya está arreglado, todavía pasa o no pude probarlo. Con una prueba que valga, otra persona lo cierra.
7. El público llega por el enlace del pie, «Avísenos de un error en esta página». Solo se ve si el servidor dice que recibe sin cuenta, y eso se
   pregunta cuando la persona llega al pie, no en cada visita.

| Parte | Archivo |
|---|---|
| El modo de pruebas | `public/assets/js/lib/pruebas.js` |
| Botón, atajo y enlace del pie | `public/assets/js/reportar/boton.js` |
| Ventana | `public/assets/js/reportar/ventana.js` |
| Enviar, y qué se le dice a la persona | `public/assets/js/reportar/envio.js` |
| Qué puede llevar un reporte, y el archivo | `public/assets/js/reportar/reporte.js` |
| Guardar en el navegador | `public/assets/js/reportar/guarda.js` |
| Señalar; capturar y achicar | `public/assets/js/reportar/senalar.js`, `captura.js` |
| Rutas del servidor | `functions/_lib/qa.js` |
| Tablas, quién ve qué, topes y borrado | `functions/_lib/qa-base.js` |
| Recibir; listar y descargar; cambiar | `functions/_lib/qa-recibe.js`, `qa-lista.js`, `qa-cambios.js` |
| Correos | `functions/_lib/qa-avisos.js` |
| Volver a probar, y las reglas para cerrar como arreglado | `functions/_lib/qa-pruebas.js` |
| Consola | `public/admin/reportes.html`, `reportes.js`, `reportes-ficha.js`, `reportes-prueba.js` |
| Estados y motivos, los mismos en el servidor y la consola | `public/admin/reportes-estados.js` |

## Encenderlo

Nada de esto se hace sin el permiso del propietario. Mientras falte el paso 1 o el 2, el servidor responde que está apagado y el sitio no cambia.

1. Crear una base D1 nueva y ponerla en el proyecto con el vínculo `QA_DB`. Las tablas se crean solas la primera vez.
2. Poner el secreto `QA_SECRETO`: 32 caracteres o más, al azar. Con él se calcula el código diario que cuenta los reportes por conexión.
3. En «Cuentas» del Tablero, dar `probador` a quienes prueban y `supervisor` a la persona elegida. Quienes administran ya pueden.
4. Para los correos: poner `QA_AVISOS` (secreto, direcciones separadas por comas) e importar otra vez en n8n
   `n8n/dist/enso-n8n-boletin-confirmar.json`. El flujo anterior no conoce estos dos correos. Probar con un reporte que «puede hacer daño».
5. Volver a publicar el sitio: Cloudflare toma los vínculos nuevos al publicar.
6. **Aparte y al final, el público:** `QA_PUBLICO` = `si`. Antes, alguien tiene que comprometerse a leerlos cada día y un abogado tiene que
   ver el texto de privacidad de la ventana (`privacidad` en `envio.js`).

**Para apagarlo:** quitar `QA_PUBLICO` cierra al público y esconde el enlace. Quitar `QA_DB` apaga todo; los reportes quedan en la base.

## Etapas

| Etapa | Qué trae | Qué la prueba | Qué espera |
|---|---|---|---|
| 1. Análisis | Este documento | Pruebas de documentos | La revisión de pillb1 |
| 2. En el navegador | Ventana, contexto, señalar, captura, borrador, exportar e importar | Recargar no pierde lo escrito. Importar no pisa. Un parámetro fuera de la lista no aparece en el archivo exportado. Recorrido con teclado y en teléfono, con letra grande y alto contraste, y `axe`. Una visita normal no descarga la ventana | Puede avanzar en borrador |
| 3. Servidor y panel | `QA_DB`, envío, topes, lista, estados, notas, conteos, descargas, aviso por correo | Un `admin` sin lo interno no recibe un reporte interno en la lista, el detalle, la búsqueda, los conteos, el CSV, el JSON ni un duplicado. Un reporte grave pide el correo una sola vez y, si falla, se reintenta. Reenviar no duplica. Un reporte del público no llega a `probador` antes de aceptarse, no admite imagen y no gasta el tope de las cuentas. No queda ninguna IP en la base. Un archivo que no es imagen se rechaza. Quien prueba no recibe identidades en la respuesta. El texto no se ejecuta ni en el panel ni en el CSV. Dos personas a la vez no se pisan (`qa_api.test.mjs`, `test_reportes_consola.py`) | Para encenderla, el permiso del propietario: la base, los papeles y el correo |
| 4. Panel de QA | Volver a probar, cola, cierre, historia, borrado | `probador` no puede cerrar. Una prueba vieja no permite cerrar. Dos publicaciones con el mismo código se ordenan por hora. Un arreglo del dato se cierra sin código nuevo. Volver a guardar no alarga el plazo. Recorrido completo, de reportar a cerrar, con dos cuentas (`qa_api.test.mjs`, `test_reportes_consola.py`) | La etapa 3 encendida |

## Qué no se comprobó

- La captura se probó en Chromium. Falta en Safari, Firefox y teléfonos reales.
- Los 12 ms se midieron en Node, no en Workers.
- El servidor se probó con una base de mentira (SQLite) y las Functions reales. Falta en Cloudflare, con su D1 y su plan gratuito.
- El correo se probó hasta el pedido a n8n. Falta que salga uno de verdad.
- Los cambios de cuenta a mitad de un pedido se probaron con las páginas reales en un navegador de mentira (`reportes_recorridos.test.mjs`).
- Las dos páginas de límites de D1 no dicen si el cupo de escrituras es por cuenta o por base. Seguimos contándolo por cuenta, como el resto del repositorio.
- Los plazos de borrado son una propuesta; ningún abogado los revisó.
