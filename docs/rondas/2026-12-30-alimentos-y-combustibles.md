# Alimentos y combustibles, entre «Cómo amaneció» y «Lo que viene»

Propuesta en borrador. Reglas y fuentes: `docs/tablero/alimentos.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se pidió una página de alimentos y combustibles en ese lugar del menú, con los estilos del Tablero | `test_sale_entre_las_dos_pantallas_y_se_va_y_se_vuelve_por_el_mismo_menu` |
| R1 | Quien coordina la emergencia decide a qué departamento mandar primero y por qué vía. Papeles: UXA, dominio y datos | `test_un_tema_cambia_el_mapa_un_departamento_su_detalle_y_la_direccion_guarda_los_dos` |
| R2 | Los datos por departamento existen en cinco instituciones. Se dejó fuera lo que no es público o fue leído a mano | `test_la_foto_no_lleva_lo_que_no_es_publico` |
| R3 | 1: una fila más en «Cómo amaneció» (no cabe a 1366 × 768). 2: una pantalla con cuenta (esconde datos públicos). 3: solo en «Datos públicos» (no es el lugar pedido). Elegida 4: subpestaña pública con lugar en el menú | `test_sin_cuenta_se_ofrecen_las_dos_vecinas` |
| R4 | Qué podía fallar: abajo | `con las vías atrasadas el tema se ve…`, en `tablero-alimentos.test.mjs` |
| R5 | Modelo, dibujo y módulo en archivos separados; `menu.js` para las dos cabeceras | `en el menú va entre…`, en `tablero-alimentos.test.mjs` |
| R6 | La revisión halló que un tema sin dato sumaba 0, que la escala llegaba a 15 sin que nada pudiera pasar de 11, y que combustible salía en verde con la emergencia nacional vigente. Las pruebas hallaron un naranja con 2,8 a 1 en la fila elegida | `un tema sin dato no vale cero…`, `el peor caso posible llega al tono más oscuro…` y `con la emergencia nacional…`, en `tablero-alimentos.test.mjs`; `test_se_lee_en_cada_estilo` |
| R7 | T720 a T724 | Las de arriba |
| R8 | Faltan un lector que la renueve, «Personalizar» en esta página y que los expertos revisen los umbrales | Sin prueba: es trabajo siguiente |

## Qué puede fallar

1. La foto se vuelve vieja y alguien la toma por el estado de hoy. El titular dice la fecha, el tema sale de la suma y la página lo revisa cada hora.
2. Un lugar sin dato parece estar bien. Se mide sobre lo que se sabe y lleva asterisco.
3. El nivel se toma por un aviso oficial. Va en contorno, con otras palabras, y la página lo dice.
4. Una entrada figura abierta y no lo está: el MTC publica con retraso, y solo se miran rutas nacionales.
5. La canasta se toma por un precio observado. Dice «Estimación».
6. Quien no tiene cuenta toca «Cómo amaneció» y encuentra el ingreso.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T720 | El orden y el tono usan la parte alcanzada de lo que se sabe | La suma a secas | Hay que explicar el asterisco; un lugar con pocos datos y uno alto sube |
| T721 | Combustible vale 1 en todo el país mientras rija la emergencia nacional | Dejarlo en 0 con una nota | Suma lo mismo a todos y no ayuda a distinguirlos |
| T722 | Lo aislado va primero aunque otro sume más | Solo la suma | Tumbes puede ir antes que un lugar con más temas en alerta |
| T723 | Sin sesión, el menú ofrece las dos pantallas vecinas | Esconderlas | Llevan al ingreso |
| T724 | Entra como borrador con una foto | Esperar al lector | No se fusiona en ese lugar hasta que el lector exista |
