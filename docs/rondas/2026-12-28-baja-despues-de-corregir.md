# 2026-12-28 · Una baja cierta que la corrección callaba

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Un revisor automático del PR 321 halló una secuencia: un aviso mal leído en naranja, después rojo de verdad, y hoy amarillo. Al corregir solo el naranja (`--decia`), «baja de rojo a amarillo» no salía. Se repitió con `boletin.build` y es cierto | `test_a_true_red_after_the_error_still_goes_down` |
| R1 | Que quien recibió el rojo lea que bajó, sin anunciar bajas desde un nivel que nunca hubo. Papeles: DOM, QRE | Las dos pruebas de abajo |
| R2 | La corrección ya decía «el aviso decía amarillo»: faltaba la línea, no el nivel | La misma |
| R3 | 1: dar por cierto todo nivel más alto que el error (seis secuencias con una baja que no hubo, medido antes). 2: solo el que regía ese día (2 fallas en 1.500 secuencias). Elegida 3: además, que alguna frase haya dicho ese nivel en ese departamento | `test_a_red_no_sentence_gave_does_not_make_the_drop_true` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | El nivel más alto que ninguna frase dijo pudo ser del mismo error: quien corrige elige entre lo que se dijo | La misma |
| R6 | 6.000 secuencias simuladas (`ENSO_SIMULA=80000:86000`): ninguna falla de las que mira esa prueba, que no mira si falta una baja cierta. Se deshizo cada parte del arreglo y cada vez falló una prueba. Un revisor comparó 3.642 secuencias con el código anterior: 254 bajas que faltaban o decían de menos quedaron bien y ninguna empeoró | `test_correcciones_simuladas.py` y `test_a_drop_corrected_by_another_warning_remembers_what_was_told` |
| R7 | T291, abajo | La misma |
| R8 | Las bajas de las ediciones anteriores no guardan `toldRanks` y se quedan como estaban | `test_a_drop_from_before_we_kept_what_was_told_stays_as_it_was` |

## Al unirla con el cambio de los pronósticos de 24 horas (#368)

Los dos cambios tocan las mismas frases. Un revisor aparte rechazó la primera unión, y se corrigió:

- Un pronóstico que terminó ya no está entre los avisos de la edición anterior. Al corregir otro aviso a la vez, una baja cierta se callaba. La baja
  guarda ahora qué daba cada pronóstico terminado (`gave`; `test_corregir_otro_aviso_no_calla_la_baja_de_un_pronostico_que_termino`).
- Si el error era del propio pronóstico, el correo repetía «baja de rojo… le daba rojo» junto a la corrección
  (`test_si_el_error_era_del_pronostico_que_termino_no_hubo_baja`). El SENAMHI publica una fila por nivel: el estado guarda la clave de la que daba
  cada departamento (`dailyKeys`; `test_la_fila_equivocada_se_reconoce_entre_varias_y_aunque_ya_no_venga`).
- «Sin avisos hoy» se decía con un aviso que nadie pudo volver a leer (`test_con_un_aviso_sin_confirmar_no_se_dice_sin_avisos_hoy`).
- Una baja ya dicha se volvía a decir desde el nivel equivocado que había quedado
  (`test_corregir_el_nivel_que_quedo_no_repite_una_baja_que_ya_se_dijo`).
- Lo que aún no empieza se dice con su fecha, en la edición y en el correo
  (`test_un_nivel_sin_empezar_se_dice_igual_al_corregir_el_aviso_que_no_se_pudo_leer`).

Gap: si se corrige un aviso mientras falta el pronóstico siguiente, sale «baja de naranja a amarillo… y el siguiente aún no había llegado». Si el
siguiente vuelve a dar naranja, se dice que sube.

En otras 3.000 secuencias (`ENSO_SIMULA=86000:89000`) hubo 4 con una falla antes de unirlos y 3 después: cerca de una de cada mil, todas con dos
correcciones o con un río que nadie pudo leer. Esa simulación no trae pronósticos de 24 horas.

## Decision red team

1. El nivel más alto se dijo y también era un error, y quien corrige nombró solo el otro. Gap: `--listar` muestra todo lo que se dijo de ese aviso,
   pero la vista previa solo enseña el nivel más alto como el de ahora, sin decir que se anunció.
2. La frase que dio el nivel sale de las ediciones guardadas y la baja cambia después. Fixed: `toldRanks` se guarda con la baja cuando sale. Si la
   frase ya salió de las 14 guardadas antes de la baja, esta no se cuenta. Gap.
3. El rojo lo dijo otro aviso y este lo tuvo después sin una frase propia, o el rojo se anunció para otro día. Gap: la baja no sale, como antes.
4. El error era el nivel más alto y el cierto uno intermedio que nadie dijo (amarillo, rojo mal leído, naranja, amarillo). Gap: «baja de naranja a
   amarillo» no sale, como antes.
5. Se corrige primero otro aviso y se pierde lo que se había dicho de este. Fixed:
   `test_a_drop_corrected_by_another_warning_remembers_what_was_told`.

En todos esos huecos la corrección sí dice el nivel que daba el aviso; lo que falta es la línea de la baja.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T291 | 2026-12-28 | Una baja cuenta como cierta solo si alguna frase guardada dijo ese nivel, por ese aviso y en ese departamento | Quedan bajas ciertas sin su línea (los puntos 2 a 4) | Contarlas todas anunció bajas desde niveles que nunca hubo, y eso confunde más que una línea que falta | Si alguien pregunta por una bajada que el correo no contó |
