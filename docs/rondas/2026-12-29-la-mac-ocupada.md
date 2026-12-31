# 2026-12-29 · Con la Mac ocupada, las vueltas no terminaban

Al ir a actualizar los programas de tormentas y de radar en la Mac del propietario, el instalador esperó 10 minutos a la vuelta en marcha y se
rindió. Había un video convirtiéndose, y dos vueltas que usan unos segundos de procesador llevaban 49 minutos.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las tareas se presentaban a macOS como «Background» y con el disco en baja prioridad, a propósito y con una prueba que lo exigía. Nadie había medido qué pasa con la máquina llena. Afecta a las tres: tormentas, guardar imágenes de radar y pronóstico de radar | `test_corre_con_la_prioridad_mas_baja_para_no_quitarle_la_computadora_a_nadie`, que se reemplaza |
| R1 | Medido en esa Mac, sin tocar nada: las vueltas tenían prioridad 4 y el video de 31 a 47. Listas para correr en las tres muestras, avanzaban 0,1 segundos por minuto. Un segundo de trabajo tardó 3,9 con prioridad común y no había terminado a los 100 con la de «Background». El procesador estaba al 98 % y el disco no era el problema | Sin prueba: medición |
| R2 | [El manual de launchd](https://keith.github.io/xcode-man-pages/launchd.plist.5.html): «Background» limita para no molestar a la persona; sin nada, o «Standard», los límites son leves; «Interactive», ninguno, y es para lo que alguien está esperando | Sin prueba: lectura |
| R3 | Abajo | Abajo |
| R4 | Le quita procesador a quien usa la Mac: T431. Que una vuelta trabada siga sin dejar pasar a otra, y que una que no avanza no deje instalar el arreglo: corregidas las dos | `test_las_del_radar_tambien_se_matan_solas`, `test_instalar_corta_la_vuelta_que_no_termina_y_cambiar_una_opcion_no` |
| R5 y R6 | `equipo.PRIORIDAD`, `con_limite` y `sin_vueltas(…, etiqueta)`. Las tres tareas salen de la misma función | `test_no_se_presenta_como_algo_que_puede_esperar` |
| R7 | En una Mac de GitHub, con 20 procesos por procesador y launchd de verdad, se compara la tarea como queda ahora con la de antes. Si la de antes no se atrasa, la prueba falla: quiere decir que la máquina no estaba llena. Con 277 procesos listos para 4 procesadores, un segundo de trabajo tardó 41 segundos con «Standard» y 9 con «Interactive»; con «Background» no había terminado a los 150 | `launchd_ocupada.py`, en `tablero-tormentas.yml` |
| R8 | Instalada en la Mac del propietario con el mismo video en marcha y de 107 a 150 procesos listos. El instalador cortó la vuelta que no terminaba, como tenía que hacer. Tormentas da su vuelta en 66 segundos, la que guarda imágenes en 72 y 29, y el pronóstico de radar en 16 y 10. Prioridad 20; antes, 4. Falta ver cómo va varios días | Sin prueba: medición |

## Rutas (R3)

1. **Pedirle a la persona que no use la Mac para otra cosa.** No es una solución: el aviso tiene que salir justo cuando nadie está pendiente.
2. **«Interactive».** Sin ningún límite, y la más rápida. El manual la reserva para lo que alguien está esperando; con «Standard» alcanza, y le quita menos a la persona.
3. **«Standard», sin bajar la prioridad del disco.** Elegida. Es lo que tiene un programa cualquiera.
4. **Dejar en «Background» solo lo pesado, que es comprimir las imágenes.** Pide otra tarea y otro turno. Comprimir ya se corta a los 200 segundos de la vuelta: queda para cuando se vea que molesta.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T431 | 2026-12-29 | Las tareas de tormentas y de radar en la Mac compiten por el procesador como un programa cualquiera | Lo que la persona esté haciendo va algo más lento: una vuelta usa unos segundos de un procesador (en Google, unos 10), y comprimir imágenes de lluvia puede ocupar uno hasta 200 segundos de cada 300 mientras haya | Una vuelta atrasada 50 minutos no avisa de nada, y el pronóstico de radar vale 2 horas | Si la persona nota la Mac lenta |
