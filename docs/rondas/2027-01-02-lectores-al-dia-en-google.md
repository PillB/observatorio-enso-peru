# 2027-01-02 · Google corre siempre los lectores de `main`

El contenedor de las lecturas de cada 15 minutos era una foto del día en que se instaló. El punto exacto de cada vía cerrada ya estaba en `main` y no llegaba al sitio: GitHub, que sí lo tenía, no lee mientras Google está al día.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se comparó lo publicado con `main`: los tramos llegaban sin `ambito.punto` | Sin prueba: es una lectura |
| R1 | Bajar solo las carpetas que usa: 8 MB, 3 segundos y medio segundo de procesador, en una prueba desde GitHub | Sin prueba: es una medida |
| R2 | Qué ya había: el instalador deja el código dentro del contenedor, y el respaldo de GitHub no mira qué código corre Google | Sin prueba: es una lectura |
| R3 | Rutas, abajo | `test_cada_vuelta_corre_el_codigo_de_main_y_dice_cual` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `baja_codigo` y `aparte`, en `tablero_nube.py`; `git`, en el contenedor | `test_tablero_nube.py` |
| R6 | Ocho cambios hechos a propósito. Uno pasaba: esperar a GitHub más de lo dicho. Ahora la prueba mide el tiempo | `test_si_github_no_contesta_o_tarda_corre_el_de_la_instalacion` |
| R7 | El contenedor entero, con docker y las fuentes de verdad | `nube/tablero/prueba.sh`, en `tablero-nube.yml` |
| R8 | Todo cabe en los 10 minutos que espera Google, y una carpeta nueva del contenedor tiene que estar también en lo que se baja | `test_bajar_el_codigo_y_la_vuelta_caben_en_lo_que_espera_google`, `test_se_baja_todo_lo_que_copia_el_contenedor` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Volver a instalar con cada cambio | Depende de que una persona se acuerde. `main` cambia varias veces al día |
| Que GitHub lea cuando el código de Google es más viejo | Con esos cambios leería casi siempre GitHub, cada 75 a 90 minutos |
| Publicar un paquete en una versión de GitHub | Hay un momento sin paquete en cada publicación, y quien lo cambie no deja rastro en `main` |
| Que Google arme el contenedor con cada cambio (Cloud Build) | Hay que conectar la cuenta de GitHub a Google y pagar cada armado |
| **Bajar `main` con `git` en cada vuelta, solo lo que usa** | Elegida: nada que publicar, y `git` comprueba cada archivo |

1. Un cambio en `main` rompe el programa y el sitio deja de actualizarse. Fixed: si no arranca, corre el de la instalación (`test_si_el_codigo_de_main_no_sirve_corre_el_de_la_instalacion_y_dice_por_que`).
2. El código nuevo arranca y lee mal. Gap: no se repite con el otro, porque serían dos lecturas a las mismas instituciones; se comprueba el contrato antes de enviar y a los 45 minutos cubre GitHub, con el mismo código.
3. GitHub no contesta o tarda. Fixed: 20 segundos como mucho (`test_si_github_no_contesta_o_tarda_corre_el_de_la_instalacion`).
4. El código pide una biblioteca que el contenedor no tiene. Fixed: no corre ese, y dice que hay que instalar.
5. Se queda con lo viejo y nadie lo nota. Fixed: la línea sale como `WARNING`, y `--estado` la muestra (`test_el_registro_avisa_si_los_lectores_son_los_de_la_instalacion`).
6. La clave llega a `git`. Fixed: `test_git_no_recibe_la_clave_y_se_presenta_con_el_nombre_de_siempre`.
7. No cabe en lo que espera Google. Fixed: `test_bajar_el_codigo_y_la_vuelta_caben_en_lo_que_espera_google`.

## Compensaciones

- **T1088.** Quien puede cambiar `main` puede cambiar lo que corre en el proyecto de Google, con la clave que abre `externo`, `publico` y `alimentos`. Ya era así con las lecturas de GitHub.
- **T1089.** Cada vuelta suma unos 3 segundos y 8 MB de bajada, que Google no cobra: cerca del 1 % del procesador gratis del mes.
