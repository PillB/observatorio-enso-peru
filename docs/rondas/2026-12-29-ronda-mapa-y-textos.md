# 2026-12-29 · La costa del Perú en el mapa se lee, y dos fallas más de la ronda de las 13:19

Ronda con datos publicados el 29 de diciembre (copia local): 66 caminatas, 1650 pasos, semilla 291319, y la lectura de cinco
pestañas como la haría un periodista que comprueba una cifra. Las cifras de Resumen, El Niño Costero y Boletín coinciden entre sí.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Costa del Perú» en el Mapa mostraba letras unas cinco veces más grandes, cortadas, en teléfono y computadora. Un título de focos de calor decía «y 1 departamentos más». Sin `dashboard.json`, tocar dos veces una pestaña daba un error | `test_ronda_1319.py` |
| R1 | Meta: rótulos legibles y dentro del mapa, frases bien concordadas, ningún error al tocar. Roles: UXA y QRE | Las de abajo |
| R2 | El alto de cada rótulo (entre 8 y 36 píxeles) y que quepa en el dibujo, en 390 y 1280 de ancho | `test_la_costa_del_peru_se_lee_sin_letras_gigantes_ni_cortadas` |
| R3 | Rutas: agrandar el encuadre (la costa se vería chica); rótulos en HTML sobre el dibujo (más código); letra en unidades del dibujo para ese encuadre. La tercera | La misma |
| R4 | Abajo | Abajo |
| R5 | `map.js`, `app.css`, `hazardparse.py`, `app.js` | Las tres |
| R6 | Sin los cambios, las tres pruebas fallan | Las mismas |
| R7 | Uno y varios departamentos sin nombrar; sin la publicación | `test_los_departamentos_que_no_se_nombran_se_cuentan_bien`, `test_sin_la_publicacion_tocar_dos_veces_una_pestana_no_rompe` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Decision red team

1. La letra chica en unidades del dibujo queda ilegible en un ancho intermedio. Fixed: un tamaño para pantalla angosta y otro para ancha, medidos en los dos.
2. El rótulo de Niño 3 se corre y deja de señalar su caja. Fixed: queda encima de la caja, dentro del encuadre.
3. El encuadre del Pacífico cambia sin querer. Fixed: las reglas nuevas solo tocan `map-peru`.
4. La frase «departamento más» cambia en otro lugar que la comparaba. Fixed: solo la usa el título de los focos.
5. Ignorar el toque sin publicación deja a la persona sin respuesta. Fixed: la pestaña se marca y el aviso de datos que no llegaron sigue arriba.
