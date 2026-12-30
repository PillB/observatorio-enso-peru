# 2026-12-30 · Reportar problemas desde la pantalla: la ventana (etapa 2 de 4)

El diseño y cómo se usa están en [docs/qa-reportes.md](../qa-reportes.md). No hay servidor: nada se envía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | En PyArcana, la ventana hacía bajar 6,1 MB en cada página y recargar perdía el borrador | `test_una_visita_normal_no_baja_nada_de_esto`, `test_recargar_no_pierde_lo_escrito_ni_la_pantalla_de_ese_momento` |
| R1 | Ventana, contexto, señalar, captura, exportar e importar. pillb1 pidió usar los colores y piezas que hay, ningún botón en el Tablero, letra grande y alto contraste. Papeles: UXA, PRL, SEC, ADV, QRE | `test_se_ve_entera_y_cumple_wcag` |
| R2 | Las fuentes de la etapa 1 | Sin prueba: es lectura |
| R3 | Dos decisiones con dos alternativas cada una; abajo | `test_el_archivo_lleva_lo_mostrado_y_nada_mas` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `public/assets/js/reportar/`, `lib/pruebas.js` y `reportar.css` | `reportar.test.mjs` |
| R6 | Las pruebas hallaron cuatro fallas, ya corregidas: cancelar rápido una captura quitaba la ventana; con letra al doble en un teléfono de 320 px se salía el encabezado; una palabra larga se partía sin guion. Señalar un ícono daba el dibujo y no su botón. Ocho cambios a mano en el código, y cada uno hace fallar su prueba | `test_una_captura_no_sale_con_la_ventana_encima_y_cancelar_no_pierde_nada` |
| R7 | Una publicación vieja sin `gitSha`, un almacén bloqueado o lleno, un navegador sin captura: la ventana lo dice y sigue | `test_si_el_navegador_no_guarda_lo_avisa_antes_y_deja_exportar`, `test_si_no_se_pudo_guardar_lo_escrito_sigue` |
| R8 | pillb1 leyó `a0036e82` y halló cuatro fallas, corregidas: un doble clic guardaba dos veces; la versión del código iba en el archivo sin mostrarse; ⌘ + ⌥ + Q cierra el navegador en Mac; y se podía exportar un archivo que después no entraba. La revisión automática halló dos más, también corregidas: recargar con `?pruebas=1` devolvía el botón ya quitado, y lo escrito mientras se guardaba volvía como borrador. Falta probarla con lector de pantalla y en teléfonos de verdad | `test_un_doble_clic_guarda_un_solo_reporte`, `test_todo_lo_que_se_guarda_se_muestra`, `test_quitar_el_boton_vale_aunque_la_direccion_lo_encendiera`, `test_lo_que_se_escribe_mientras_guarda_no_vuelve_como_borrador`; lo que falta lo hace una persona |

## Decision red team

### D1 — El modo de pruebas se enciende con un enlace

Alternativas: el botón para todos, descartada porque hoy el reporte no le llega a nadie y parecería que sí; pedir cuenta, descartada
porque sin servidor no hay con qué comprobarla.

1. Quien visita baja código que no usa. Fixed: `test_una_visita_normal_no_baja_nada_de_esto`; solo baja `lib/pruebas.js`, de 1 KB.
2. El enlace se difunde y alguien cree que avisó. Trade-off T640.
3. Las visitas de prueba ensucian la medición de uso. Fixed: no se cuentan (`test_en_modo_de_pruebas_la_visita_no_se_cuenta`).
4. No se sabe cómo quitarlo. Fixed: botón en la ventana (`test_el_boton_se_recuerda_y_se_quita_y_la_ventana_se_baja_al_abrirla`).
5. El botón tapa el final de la página en un teléfono. Fixed: la página deja ese espacio abajo.

### D2 — Los reportes viven en IndexedDB y salen en un archivo

Alternativas: `localStorage`, descartada porque dos imágenes de 300 KB por reporte pasan los 5 MB en ocho reportes; abrir un correo
con el texto, descartada porque no lleva la imagen y muestra la dirección de quien reporta.

1. El archivo trae código. Fixed: entra como texto (`test_importar_en_otro_navegador_no_ejecuta_ni_pisa`).
2. Importar pisa un reporte propio. Fixed: la misma prueba.
3. El navegador borra lo guardado. Trade-off T641.
4. El archivo lleva algo que no se vio. Fixed: `test_el_archivo_lleva_lo_mostrado_y_nada_mas`.
5. Dos pestañas escriben a la vez. Trade-off T642.

## Compensaciones

- **T640.** Con el enlace, cualquiera puede escribir un reporte que nadie recibe. La ventana lo dice al guardar y en «Mis reportes».
- **T641.** El navegador puede borrar los reportes si le falta espacio o si se borran los datos del sitio. Se exportan para conservarlos.
- **T642.** Hay un solo borrador por navegador: con la ventana abierta en dos pestañas, queda lo último que se escribió. Los
  reportes ya guardados no se pisan.
- **T643.** Lo que se elige en la página sin cambiar la dirección (un punto de un gráfico, un mes) no entra solo en el contexto.
- **T644.** Cada visita baja 1 KB más para saber si está en modo de pruebas.
