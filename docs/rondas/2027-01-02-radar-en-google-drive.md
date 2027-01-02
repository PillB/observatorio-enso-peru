# 2027-01-02 · Lo que la Mac junta de radar pasa a Google Drive, y de la Mac se borra recién con la huella de Google

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló aquí y vuelve a tocar: una copia tomada por buena sin mirarla donde iba a quedar, una memoria que vivía en un solo lugar, un `\| tee` que escondía la falla en GitHub, y una etiqueta puesta a mano. El programa de radar borraba lo más viejo al llegar a 5 GB, aunque no hubiera otra copia | `test_con_drive_parado_el_tope_no_borra_nada_y_se_avisa`, `test_el_flujo_trae_los_mismos_dias_que_examina_y_si_no_los_trae_falla` |
| R1 | El propietario pidió revisar todo lo que la Mac baja, que no llene su disco, pasarlo por Google Drive con sus carpetas y de ahí a GitHub, Cloudflare o donde haga falta. Papeles: SEC, ADV, PRL, QRE. Queda hecho si nada se borra antes de que Google confirme la huella, si cada falla dice qué hacer y si no hay que volver a iniciar sesión | `test_lo_de_aqui_se_borra_recien_cuando_otra_vuelta_le_pregunta_a_drive` |
| R2 | Leído en las páginas de Google, con sus enlaces en `docs/drive.md`: el permiso de una aplicación de prueba vence a los 7 días, publicarla pide un dominio verificado, una cuenta de servicio no tiene espacio, Gmail usa el mismo espacio, Apps Script corta a los 6 minutos y a los 50 MB. El inventario de lo que baja la Mac está en la misma guía: solo el radar se junta | `test_deja_lugar_para_gmail` |
| R3 | Un mes simulado por tres caminos, con las mismas fallas: la carpeta de Drive en la Mac perdió 156 de 360 paquetes; iniciar sesión desde el programa no perdió ninguno y necesitó tres veces a la persona; la puerta, ninguno y ninguna. La tabla y los descartados, en `docs/drive.md` | `test_una_carpeta_de_la_nube_no_sirve_como_disco_ni_la_que_ya_estaba_elegida` |
| R4 | Las objeciones, abajo | Las pruebas que se nombran |
| R5 | El programa que corre en Google es el mismo que corre en las pruebas: node ejecuta `drive_puerta.js` entero contra un Drive de mentira con papelera, búsquedas atrasadas, páginas y cuenta llena. El disco externo y Drive comparten el mismo camino en `radar_archivo.py` | `test_otra_computadora_trae_unos_dias_solo_con_la_clave_que_lee` |
| R6 | Las pruebas encontraron una falla antes de subirlo: con la carpeta del mes en la papelera, la puerta seguía usando la que recordaba. Se cura sola a los 10 minutos. Después se rompió el programa de 22 maneras: dos pasaron sin que nadie las notara (pisar un archivo distinto si otro entró justo antes, y la espera que no volvía a 5 minutos). Ahora se notan las 22 | `test_la_puerta_no_pone_otro_archivo_distinto_con_el_mismo_nombre`, `test_si_algo_alcanzo_a_pasar_la_espera_vuelve_a_cinco_minutos` |
| R7 | Se simuló que Google cambia o falla: deja de dar la huella, contesta una página en vez de la puerta, desvía a otro servidor, pierde la respuesta, tarda en mostrar lo recién creado, cierra la cuenta. En todos, los paquetes siguen en la Mac y el mensaje dice qué hacer | `test_cada_falla_se_dice_con_lo_que_hay_que_hacer_no_pierde_nada_y_despues_sigue`, `test_si_un_dia_drive_deja_de_dar_la_huella_se_baja_y_se_compara` |
| R8 | No se probó contra el Google de verdad: desde donde se escribió no se llega a script.google.com. Por eso `--drive` no se prende hasta que una prueba completa sale bien en esa computadora. Volver atrás: `--drive no`; lo que esté en Drive se sigue leyendo | `test_si_la_prueba_no_sale_bien_no_se_prende` |

## Lo que puede fallar

| Qué puede fallar | Qué pasa | Prueba |
|---|---|---|
| Sin internet, o Google con un error suyo | Nada se borra. Prueba a los 5 minutos, 10, 20… hasta cada 6 horas | `test_la_espera_crece_hasta_seis_horas_y_no_vale_la_de_un_reloj_adelantado` |
| La respuesta se pierde y el archivo sí entró | Lo encuentra y no lo repite | `test_si_la_respuesta_se_pierde_no_queda_repetido` |
| Llega distinto, o alguien lo cambia, lo borra o lo manda a la papelera antes de confirmarse | Se sube otra vez desde la Mac y queda dicho | `test_lo_de_aqui_se_borra_recien_cuando_otra_vuelta_le_pregunta_a_drive` |
| Una búsqueda de Drive da una primera página vacía | Sigue hasta la última. Encontrado al releer el programa antes de subirlo | `test_una_primera_pagina_vacia_no_quiere_decir_que_no_haya_nada` |
| La copia que usa el pronóstico de radar no lleva el programa de Drive | No arrancaría al instalarla otra vez. Lo encontró GitHub: la prueba que lo mira necesita OpenCV y donde se escribió esto se saltaba. Ahora hay otra que no lo necesita | `test_la_copia_de_las_tormentas_lleva_tambien_lo_de_drive` |
| La cuenta se llena | Para con 2 GB libres: Gmail sigue recibiendo | `test_deja_lugar_para_gmail` |
| La carpeta va a la papelera | Se para y lo dice; al restaurarla, sigue. Moverla o renombrarla no molesta | `test_con_la_carpeta_en_la_papelera_se_para_y_al_restaurarla_sigue`, `test_la_persona_puede_mover_y_renombrar_la_carpeta` |
| La puerta se borra, pierde el permiso, pide cuenta o es de otra versión | Avisa en la primera vuelta, con el paso que lo arregla | `test_cada_falla_se_dice_con_lo_que_hay_que_hacer_no_pierde_nada_y_despues_sigue` |
| Un paquete de más de 35 MB | Queda en la Mac; los demás siguen | `test_un_paquete_demasiado_grande_no_deja_esperando_a_los_demas` |
| Años después falta un paquete que ya se había borrado de la Mac | `--estado` y `--sacar` lo dicen | `test_si_falta_uno_en_drive_el_estado_y_sacar_lo_dicen` |
| Dos vueltas a la vez, o una que no alcanza a terminar | La puerta atiende de a una; lo que falta sigue en la otra vuelta | `test_dos_a_la_vez_esperan_y_la_cuenta_llena_se_dice`, `test_lo_que_no_entra_en_una_vuelta_sigue_en_la_otra` |
| El reloj de la Mac estaba adelantado | Una espera anotada en el futuro no vale | `test_la_espera_crece_hasta_seis_horas_y_no_vale_la_de_un_reloj_adelantado` |
| Alguien da con la dirección de la puerta | Sin la clave no hace nada. Con la que solo lee, no puede subir | `test_que_puede_hacer_cada_clave`, `test_la_puerta_no_acepta_cualquier_cosa` |

## Decision red team

La decisión: una puerta de Apps Script en la cuenta de la persona. Las alternativas: iniciar sesión en Google desde el programa, o la carpeta de Drive para computadoras.

1. Cualquiera en internet puede llamar a la puerta. Fixed: cada pedido lleva una clave de 256 bits, la puerta guarda solo la huella y el permiso de Google no alcanza a otros archivos (`test_que_puede_hacer_cada_clave`, `test_la_puerta_solo_pide_permiso_para_lo_que_ella_crea`).
2. «Subió bien» lo dice el mismo programa que subió. Fixed: se borra solo en otra vuelta y con la huella que calculó Google (`test_lo_de_aqui_se_borra_recien_cuando_otra_vuelta_le_pregunta_a_drive`).
3. La clave aparece en una pantalla, en un registro o en la lista de programas que corren. Fixed: va por la entrada de `security`, y en lo que se pega y se muestra no está (`test_la_clave_no_va_como_argumento_y_un_llavero_cerrado_se_dice`, `test_el_paso_a_paso_copia_la_puerta_con_las_huellas_y_sin_las_claves`).
4. El programa manda la clave a quien la puerta lo desvíe. Fixed: solo sigue a los dos servidores de Apps Script, y el desvío no lleva la clave (`test_solo_sigue_desvios_a_google_y_no_vuelve_a_mandar_la_clave`).
5. Las imágenes del SENAMHI se publican sin querer al pasar por GitHub. Fixed: el flujo no guarda artefactos ni ramas y solo imprime cuentas (`test_el_flujo_no_guarda_ni_publica_las_imagenes`).
6. Google de verdad se porta distinto que el de mentira. Gap: no se probó desde aquí. `--drive` hace la prueba completa antes de prenderse, y si después cambia, nada se borra.
7. Pasa a ser la única copia. Trade-off T2034.

La otra decisión: qué más pasa a Drive. Las alternativas: todo lo que baja la Mac, o nada.

1. El recolector también baja mucho. Does not apply: trabaja en una carpeta de paso y no deja nada; ya va directo a GitHub (`docs/drive.md`, la última tabla).
2. Una copia en Drive sería un respaldo de las defunciones y los precios. Does not apply: traen datos de personas y RUC; otra copia es otro lugar que cuidar.
3. Las tormentas también se juntan. Trade-off T2036.
4. Con 6 GB como mucho, mover cosas casi no libera espacio. Fixed: la guía lo dice así; lo que se gana es no perder lo viejo.
5. El disco igual se puede llenar si Drive se para. Fixed: con menos de 15 GB libres no se baja más, y se avisa (`test_con_drive_parado_el_tope_no_borra_nada_y_se_avisa`).

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T2030 | 2027-01-02 | Una puerta de Apps Script y no el inicio de sesión de Google | Hay que pegar un texto una vez y otra si cambia la versión. Cada byte viaja como 1,33 | El permiso de una aplicación sin publicar vence a los 7 días | Si Google deja publicar sin dominio propio |
| T2031 | 2027-01-02 | La dirección de la puerta está abierta a internet, con clave | Quien tenga la dirección y la clave puede escribir en esa carpeta, no en el resto | Apps Script no ofrece otra entrada a un programa sin iniciar sesión | Si aparece un uso ajeno en la carpeta |
| T2032 | 2027-01-02 | Si Drive se para, no se borra nada en la Mac | El archivo puede pasar de 5 GB, hasta que queden 15 GB libres y no se baje más | Perder lo viejo es peor que dejar de juntar | Si ocurre |
| T2033 | 2027-01-02 | Se deja de subir con menos de 2 GB libres en la cuenta | Ese espacio no se usa | Con la cuenta llena, Gmail no recibe correos | No se revisa |
| T2034 | 2027-01-02 | En Drive queda una sola copia | Si la cuenta se pierde, se pierden las imágenes viejas | Hoy no hay ninguna: se borraban. Dos copias pedirían otra cuenta | Al decidir qué hacer con el archivo cuando acabe la temporada |
| T2035 | 2027-01-02 | Un paquete de más de 35 MB queda en la Mac | Ese paquete sigue en el disco y cuenta para el tope | El límite de Google es 50 MB en texto, y el más grande que se espera pesa unos 10 (estimado) | Si aparece uno |
| T2036 | 2027-01-02 | Las tormentas no pasan a Drive | Hasta 500 MB siguen en la Mac | La copia principal está en Google Cloud, y la Mac es su respaldo | Si la Mac vuelve a ser la principal |
| T2037 | 2027-01-02 | Una carpeta de iCloud, Google Drive, OneDrive o Dropbox ya no sirve para `--disco` | Quien la usaba así tiene que elegir otra cosa | La comprobación leía la copia de la misma Mac. No reconoce la carpeta Documentos sincronizada con iCloud | Si macOS permite preguntar si un archivo ya subió |
| T2038 | 2027-01-02 | GitHub lee de Drive solo a pedido, y a Cloudflare no va nada | El examen del radar no corre solo | Las imágenes no se publican y ninguna pantalla las usa | Si una pantalla las necesita |

Not reviewed by ADV, PRL, QRE, SEC.
