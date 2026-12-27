# Preferencias de «Cómo amaneció»

Pedido del propietario del 26 de diciembre de 2026, en una pantalla existente. Alcance: paneles **Afuera** y **No cuadra**;
no cambia la clasificación institucional, la fuente, el cálculo de contraste, el contrato de datos, el acceso ni el
contenido de «Adentro», «Lo que viene», «Detalle» o el papel. No hay solicitud nueva a la red, ni escrituras a D1.

## Ruta de uso y estados

1. Al ingresar, «No cuadra» se ve completo y «Afuera» presenta todos los temas.
2. «Plegar» comprime horizontalmente la columna central en escritorio y muestra los conteos fiables (no cuadran, sin
   dato, cuadran), o indica que no hay datos internos. Afuera ocupa el ancho liberado; en teléfono, el panel plegado
   sigue arriba, en una sola sección. «Desplegar» devuelve las evidencias y sus enlaces.
3. «Personalizar temas» abre un diálogo con casillas, «Aplicar temas», «Restablecer temas» y «Cerrar». Cerrar o Escape
   descarta una selección todavía no aplicada; aplicar guarda y cierra. Lo no elegido desaparece de la lista visual,
   no del modelo: el número de temas ocultos se indica. El teclado tiene foco recuperable incluso tras el refresco.
4. No se ocultan temas de alerta naranja/roja (también la última conocida), crisis activa, grupos de crisis futuros no
   reconocidos, peligros físicos sin dato ni temas que tuvieron prioridad desde el ingreso. Esta memoria dura la visita,
   no se guarda en el navegador ni cambia el valor actual. Si una fuente vuelve con prioridad, su tema reaparece.
5. El titular y las comparaciones leen siempre todas las filas. La impresión vuelve a la vista completa y los detalles
   de todos los temas siguen disponibles en la pestaña Detalle.

```mermaid
flowchart LR
  D[Documentos externos e internos] --> M[Modelo completo y contraste]
  M --> T[Titular y detalles]
  M --> P[Impresión completa]
  M --> V[Vista Afuera y No cuadra]
  S[Preferencias locales v1] --> V
  M --> G[Prioridades de la visita]
  G --> V
  S -->|Versión inválida o acceso bloqueado| F[Vista completa y diagnóstico]
  F --> V
```

Se guarda únicamente `{v:1, plegado: boolean, ocultos: string[]}` en la clave
`enso-tablero-preferencias-v1`. Se almacenan exclusiones (identificadores), no una lista de permitidos: una dimensión
que se incorpora en una versión nueva se muestra de entrada. No se guardan alertas, contenidos, cuenta, token o datos
internos. JSON inválido o versión desconocida restablece la vista y avisa; si no se puede escribir, el cambio sirve
durante la visita y el aviso lo explica. No se sincroniza entre dispositivos o pestañas abiertas.

## Evidencia y alternativas

- [W3C APG: Disclosure](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/): botón nativo, estado expandido y
  relación con el contenido; Enter/Espacio. [WCAG 2.2, reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow):
  a 320 CSS px no debe perderse la función ni desplazarse en dos ejes. [W3C técnica C32](https://www.w3.org/WAI/WCAG21/Techniques/css/C32):
  rejilla adaptable. [APG Dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): recuperar el foco al cerrar.
  [MDN localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): puede fallar por política
  del navegador y persiste por origen.
- Alternativas para centro: mantener las tres columnas iguales (no gana ancho), un cajón superpuesto (oculta parte
  de otra columna y no gana ancho), o rejilla con columna estrecha que preserva el resumen. La última es reversible.
  La mutación que devuelve la proporción original reprodujo la falta de ancho medible.
- Alternativas para temas: lista de inclusión (oculta por accidente los temas futuros), borrar filas del modelo
  (cambia el diagnóstico), o exclusiones visuales, con excepciones de seguridad y papel completo. Se elige la tercera.
- Alternativas de persistencia: guardar en cuenta (requiere contrato y permisos de servidor; no pedido), sesión
  solamente (no recuerda al recargar), o almacenamiento por navegador, con fallback visible.
- Se leyó la rama `claude/crisis-riesgo` de [#293](https://github.com/PillB/observatorio-enso-peru/pull/293):
  `modelo1.js` añade `grupoDe` con `crisis/riesgo/calma`; se protege crisis incluso si su chip es un conteo.
  #292 y #293 cambian el mismo panel y el modelo: **reintegrar de forma explícita esta preferencia con la agrupación y
  la cinta de alertas antes de fusionar**. No se propone fusionar, publicar o modificar esas ramas aquí.

## Decision red team

| Decisión y modo de falla | Resolución / evidencia |
|---|---|
| Rejilla: el centro plegado sigue ocupando el mismo ancho | Prueba Playwright mide el ancho real antes y después, mejora >100 px a 1366 y 1920; mutación devuelve ancho anterior |
| Se pierden las comparaciones en el resumen | Prueba espera 1 no cuadra, 2 sin dato y 3 cuadran del ejemplo del contrato |
| Pantalla estrecha desborda o se pierde la función | Prueba a 320 px y axe en claro/oscuro |
| No se puede reabrir con teclado | Prueba Enter/Espacio, aria-expanded, foco y recarga |
| Papel sale parcial por CSS | Prueba de visibilidad de tema y evidencias con modo impresión; mutación elimina la restauración |
| Exclusiones: alerta roja/naranja pasa inadvertida | Unitario con r2/r3, nivel anterior, crisis y grupo futuro; Playwright excluye una fila roja sin que desaparezca |
| La fuente elimina el tema en un documento del mismo esquema | Prueba Playwright: se omiten lluvia y alimentos después de alerta; sigue a la vista «Sin dato». La protección de peligro físico funciona aun si no hay memoria de la visita |
| Un tema nuevo queda fuera por una preferencia anterior | Unitario añade medicinas a una configuración guardada que no la conoce |
| El titular o el detalle usa la lista filtrada | Prueba de titular idéntico y papel completo tras excluir; `vista.filas` no se modifica |
| Preferencia con JSON roto o versión 2 impide iniciar | Unitario de variantes inválidas y prueba de navegador de v2: diagnóstico y vista completa |
| Almacenamiento bloqueado promete guardar | Unitario fuerza excepción de lectura y de escritura; se devuelve aviso, sin datos sensibles |
| Refresco reemplaza al elemento que abrió el diálogo | Reproducción independiente y prueba con 61 s, Escape y Cerrar; se recupera el nuevo botón por selector estable |
| Se cambia manualmente el estado en otra pestaña | T121: no se sincronizan cambios simultáneos; recargar relee la preferencia |
| Historial de prioridad no sobrevive a recarga | T122: peligro físico sin dato sigue visible, otros temas sin dato podrían quedar ocultos si se recarga tras una omisión o baja; no se persisten datos de prioridad ni se confunde con actual |
| Se confunde una preferencia con una alerta | Etiqueta «Prioridad» no usa un nivel de color; las filas conservan su dato y su hora; no se recalcula severidad |

## Límites de la entrega

El alcance de las preferencias es «Afuera» en la vista principal, no temas internos, prospectiva ni el selector de
colores del sitio. Datos sintéticos del contrato: no se requiere acceso a información interna real. La rama se basa
en main después de #303. La comprobación local de arquitectura pasó tras materializar los archivos que necesitaba. Debe continuar a CI completa, Firefox, WebKit, revisión de integración #292/#293 y publicación
solo tras los gates habituales. No se ha acordado una ubicación nueva con otro equipo: es el mismo panel pedido
explícitamente por el propietario; el mapa conserva las marcas existentes y se regeneró sin inventar una marca ni
atribuir un acuerdo al colaborador.


## Integración con la cadena anterior

La rama de integración combina los grupos crisis/riesgo/Además, los antecedentes y la cinta roja con las
preferencias. Tanto filas completas como compactas adquieren una marca visual (solo en pantalla); ninguna fila
se quita del DOM ni del modelo. Los grupos futuros quedan en «Además» y se protegen de la exclusión.
Se mantienen las nueve plazas originales (T124); no se promocionan filas al ocultar otra. La cinta, el titular,
las comparaciones y los antecedentes se calculan sin preferencias. El catálogo ya corregido por #303 conserva sus
blobs exactos. La combinación final exige su propio CI, no suma aprobaciones de las ramas separadas.

## Actualización de integración: estado del grupo y deriva de transporte

El nuevo lector distingue vías cerradas de restringidas (límite conocido o no). Las prioridades naranja y roja
siguen imponiéndose a la exclusión del navegador. La secuencia sintética amarillo → naranja → rojo → omisión
no evalúa el acierto meteorológico, sino la conservación de la información crítica ante actualizaciones.
Un grupo sin filas completas visibles no equivale a un grupo sin eventos: explica las exclusiones, el desborde
a «Además» o ambos, sin eliminar filas del papel. El botón que recupera el foco después del diálogo referencia
el recuento de exclusiones mediante `aria-describedby` (W3C: mensajes de estado). No se anuncia un nivel nuevo
por ocultar una fila. Se verifican por separado las filas compactas y los grupos futuros.

**Puertas pendientes:** CI del nuevo SHA, nueva captura del mapa (`tools.tablero_mapa --capturas`, en entorno con
navegador), revisión formal independiente y prueba humana con al menos cinco participantes por ronda de UX,
incluyendo teclado, tecnología de asistencia y teléfono real. Tareas: plegar, recuperar discrepancia, ocultar
tema, descubrir por qué una prioridad sigue visible, encontrar tema desplazado y restablecer. Registrar tiempo,
errores, comprensión, dispositivo y observaciones, sin afirmar que ocurrió hasta obtener registros reales.
Para el semáforo y los pronósticos de la cadena, mantener evaluación independiente por eventos y ventanas
temporales sin fuga, incertidumbre y desgloses por región y nivel; contrastar contra referencia predefinida y
casos reales disjuntos. El especialista debe juzgar la evidencia de dominio, no la sustituye CI ni una IA.
