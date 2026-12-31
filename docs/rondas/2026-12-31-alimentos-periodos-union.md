# Alimentos por periodo — integración y texto ampliado

R0/R1: el PR #531 falló en Chromium a 1366 px y tamaño de texto de 200 % (1399 px de scroll de documento; run 52871127654). Se integró con main e308bf48, manteniendo los roles y el reinicio de selecciones del otro equipo. La opción de ocultar el excedente con overflow:hidden en el documento pierde contenido; se eligió permitir el salto de renglón y el encogimiento de controles, solo en Alimentos. [WCAG 1.4.4](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html). Costo: más alto de encabezado a tamaños grandes. La causa concreta dentro del layout aún es una hipótesis hasta repetir Chromium; no se afirma que el fallo se haya cerrado.

R2/R3: se conserva la comprobación de ancho real a 320 px y 1366 px con letra doble; se agrega diagnóstico geométrico y visibilidad de dos controles. Se prueban por separado los cálculos, fechas, opciones, el contrato del documento y el reinicio de selección (regresión de navegación). Cinco riesgos: pérdida de botones, recorte de texto, interferencia con otras vistas, cifras sin historia, conflictos con la personalización. Se limita el CSS a Alimentos, no se oculta el documento, se conserva la lógica de periodos y se mantienen las pruebas originales. Las pruebas de Chromium y de estilos/impresión de la rama siguen siendo un requisito, no se sustituyen con comprobaciones estáticas.

R4: el fallo futuro de anchura incluye los elementos fuera del viewport. Se conserva la captura del mapa de main al resolver el conflicto: el HTML estático pasa el generador pero no es una captura del diseño nuevo. Regenerarla en un entorno que disponga de Chromium y comprobarla antes de fusionar; no modificar a mano la imagen. Los datos no se actualizan automáticamente al cambiar de mes; no se presenta la foto firmada como un dato diario vivo ni se inventan nuevas lecturas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El #531 se salía a 1366 px con el texto al 200 % (1399 px). Ocultar el excedente con overflow:hidden pierde contenido | `test_en_un_telefono_angosto_y_con_la_letra_al_doble_nada_se_sale` |
| R1 | Hecho: permitir el salto de renglón y encoger controles, solo en Alimentos. [WCAG 1.4.4](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html) | `test_en_un_telefono_angosto_y_con_la_letra_al_doble_nada_se_sale` |
| R2 | La otra ruta, esconder el documento, recorta lo que la persona pidió ver | `test_en_un_telefono_angosto_y_con_la_letra_al_doble_nada_se_sale` |
| R3 | El ancho se mide en píxeles, a 320 y a 1366 con la letra al doble, y los dos controles siguen visibles | `test_en_un_telefono_angosto_y_con_la_letra_al_doble_nada_se_sale` |
| R4 | Cinco riesgos: botones perdidos, texto recortado, otras vistas, cifras sin historia, la personalización. El CSS queda en Alimentos | `tablero-alimentos-periodos.test.mjs` |
| R5 | La cuenta de los periodos no se tocó al acomodar el texto | `test_lo_publicado_es_lo_que_da_este_calculo` |
| R6 | Chromium de esa corrida no se repitió aquí: la prueba de ancho es de navegador y no corre en esta máquina | Sin prueba: no hay Playwright en este entorno; la de ancho ya está en el repositorio |
| R7 | Un mes nuevo no reescribe la foto solo. No se inventan lecturas | `test_un_dato_general_vencido_dice_atrasado` |
| R8 | Falta la corrida de Chromium de la publicación. El alto extra del encabezado con letra grande queda | Sin prueba: se ve en el navegador de la publicación, no en una cifra |
