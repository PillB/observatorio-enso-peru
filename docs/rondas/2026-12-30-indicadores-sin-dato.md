# 2026-12-30 · Por qué tantos indicadores salen «s/d» y cómo vuelven

El dueño mandó una captura del Tablero con cinco números grandes en «s/d» y preguntó por qué. Pidió dejar los rótulos de color como están y mirar solo
los indicadores sin dato o con problemas.

## Causas, con su medida

| Causa | Cómo se midió | Arreglo |
|---|---|---|
| **La sesión dura 12 horas y la página abierta no vuelve a preguntar.** Lo de afuera envejece a la vista y nada dice que es la página, no las fuentes. Ingresar en otra pestaña no la despierta, y sigue corriendo el programa del día en que se abrió | El documento de producción de las 00:54, mirado a +24 h, da los cinco «s/d» de la captura; a +0 h, ninguno. La captura decía «Sin escala», retirado un día antes | `regreso.js`: pregunta si hay sesión cada 5 minutos y al volver a mirarla; una página de más de una hora se carga de nuevo. Un solo aviso, que dice qué pasó y qué hacer |
| **Un «s/d» no decía de cuánto era el número** | «No llegó un dato más nuevo» en los cinco | `ultimo.js`: «decía 55; no llegó otro», con su hora y sin color |
| **Los umbrales de lluvia vencían en cada vuelta** | Plazo de 2 h, dato por hora cerrada y una lectura cada hora y media: vencida a las 2,9 h en las corridas del 29 de diciembre | Plazo de 3 h. Cada estación sigue contando como muda a las 2 h |
| **Dos reportes del COEN no se leían** | «2 reportes llegaron con otra forma»: al 17955 (Pasco, 24 afectados) le faltaba una barra en la cabecera; al 17977 (Tacna), el «EN» del título | `ext_coen.py`: separadores libres, y el título por su sitio cuando no tiene la frase de siempre |
| **Cinco filas que nunca tendrán dato** | `impacto-*` del INDECI, de clase `manual`: lo anotado sale como un hecho aparte | Salen de «Indicadores» y de lo que se ofrece al elegir. La consola las conserva |
| **Nada miraba el número que ve la gente** | Las revisiones miran fuentes: con otra familia, la fuente queda «ok» y el número, «s/d» | `tablero-numeros.mjs` calcula los números grandes en cada corrida, con el código de la página, y los pone en la incidencia de las fuentes |

No eran fallas nuestras, y quedan dichas en pantalla: la leptospirosis esperaba la bajada diaria; el MTC publica de noche; tres embalses y las empresas de
agua de Piura e Ica no actualizan su registro; y con menos de 5 personas no se da el número. El reloj de n8n nunca pidió una corrida: el de Cloudflare
sostiene la vuelta de hora y media.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas anteriores que tocan: un rojo de anoche que pasaba por el de hoy, y listas que comparaban con sí mismas. De ahí que lo vencido siga sin color | `test_sin_sesion_ni_datos_nuevos_lo_de_ayer_no_pasa_por_lo_de_hoy` |
| R1 | Meta: con todo funcionando, ningún número grande en «s/d»; si falta, dice cuánto era, por qué y qué hacer. Roles: DOM, SRE, QRE y UX | `tablero-sin-dato.test.mjs` |
| R2 | Se leyeron las 45 fuentes con el lector (44 dieron dato), 60 corridas de producción y la misma página de 0 h a 40 días | `tablero-sin-dato.test.mjs`, con ese documento |
| R3 | Rutas, abajo. Cada una se corrió con el documento real antes de elegir | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `regreso.js`, `ultimo.js`, `avisos.js`, `ext_coen.py`, `ext_senamhi.py`, `tablero-numeros.mjs` | `test_los_dos_que_se_perdian_se_leen_con_sus_cifras_su_hora_y_su_lugar`, `test_ninguna_fuente_vence_antes_de_que_toque_leerla_otra_vez` |
| R6 | 23 errores puestos a mano, con la copia intacta en verde primero: las pruebas vieron los 23. La simulación rompe cada fuente de cuatro formas (no llega, llega vacía, cambia de nombre, pierde el total del país) | `tablero-sin-dato.test.mjs` |
| R7 | La página abierta 24 horas en 1366×768, 1366×600, 1100×800, 390, 320 y la sala: nada se sale de lo que ya se salía, y vuelve sola | `test_una_pagina_abierta_desde_ayer_vuelve_sola_y_mientras_tanto_dice_que_decia` |
| R8 | Retrospectiva en AGENT.md, sección 6. No lo revisó ningún rol aparte: lo escribió y lo probó el mismo agente | Sin prueba: es un informe |

## Decision red team

### La página que quedó abierta

| Ruta | Por qué se descarta o se elige |
|---|---|
| Alargar los plazos de las fuentes | Escondería un atraso de verdad: a las 24 horas el aviso de lluvia ya es otro |
| Alargar la sesión, o renovarla con el uso | Cambia quién puede ver lo interno en una pantalla sola. Es una decisión de seguridad del dueño; [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) recomienda un tope absoluto |
| Seguir con el documento público, sin sesión | Trae menos que el de la cuenta: mezclaría dos lecturas en la misma pantalla |
| Borrar todo al vencer | En un televisor quita lo que todavía vale |
| **Preguntar si hay sesión y volver sola** | Elegida. No da datos a quien no ingresó y no cambia cuánto dura la sesión |

1. Podría devolver la sesión a quien salió a propósito. Fixed: solo pregunta si la sesión venció, y una respuesta en camino tampoco lo devuelve (`test_quien_sale_a_proposito_no_vuelve_a_entrar_solo`).
2. Una página que se recarga sin parar. Fixed: solo se recarga si tiene más de una hora, y la nueva acaba de abrirse.
3. Recargar quita la pantalla completa del televisor, que el navegador da solo a quien toca algo. Trade-off T691.
4. Más pedidos al servidor. Does not apply: es un `me` cada 5 minutos, solo con la pestaña a la vista, contra uno por minuto con sesión.
5. Si nadie ingresa, la página sigue sin datos. Trade-off T690.

### Lo último que dijo un número

| Ruta | Por qué se descarta o se elige |
|---|---|
| Dejar el número con la marca «atrasado» | Un aviso de ayer se leería como el de hoy |
| Volver a contar las filas vencidas | Se probó y daba 14 tramos donde la pantalla mostró 16: con las horas, unos hechos pasan a otra lista |
| **Armar los temas a la hora del documento** | Elegida: da el mismo número que se vio, y solo se calcula si a alguno le falta el dato |

1. «Decía 0» se leería como calma. Fixed: un cero no se repite. Trade-off T692.
2. Se podría tomar por vigente. Fixed: el grande sigue en «s/d», sin color, y la hora es la de esa cifra.
3. Presentar como último lo que la fuente ya daba por perdido. Fixed: solo vale lo que estaba al día cuando llegó.
4. El texto podría no entrar. Fixed: es más corto que el de antes, y se midió en seis pantallas.
5. La unidad pudo cambiar (distritos o departamentos). Fixed: lo que se cuenta va con la cifra.

### El plazo de los umbrales de lluvia

| Ruta | Por qué se descarta o se elige |
|---|---|
| Correr cada hora | Ayuda, pero no alcanza: hasta 1 h del dato, 1 h de la vuelta y lo que tarda la corrida pasan de 2. Además cambia el reloj de producción |
| **3 horas** | Elegida: 1 + 1,25 + 0,25 + 0,25 = 2,75 |

1. `externo.md` prohíbe ampliar un plazo para que una fuente parezca al día. Does not apply: el SENAMHI no estaba atrasado; el plazo era menor que nuestra propia vuelta. Una estación muda sigue contándose a las 2 h (`test_una_estacion_que_calla_dos_horas_sigue_contando_como_muda`).
2. Alguien puede hacer más lento el reloj y volver al mismo error. Fixed: la prueba lee el número del reloj y lo compara con las 45 fuentes.
3. Una lluvia de hace 3 h podría parecer de ahora. Trade-off T693.
4. ¿Cambia un corte o un color? Does not apply: solo hasta cuándo vale la lectura.
5. Una corrida lenta puede pasar de 3 h. Gap: una de cada diez tarda más; entonces dice «Atrasada», y es cierto.

### Los reportes del COEN

1. Una cabecera más tolerante podría aceptar otro documento. Fixed: siguen haciendo falta la fecha, «COEN», «INDECI», la hora y la sección «HECHOS» (`test_sin_fecha_sin_hora_de_otra_institucion_o_sin_secciones_se_dice_que_no_se_entiende`).
2. El título por su sitio podría llevarse otro renglón. Fixed: hasta cinco renglones entre la cabecera y «1. HECHOS», y solo si el de siempre no se halla.
3. Los totales suben al leerlos y parecería que hubo más daños ese día. Trade-off T694.
4. El de Tacna no trae cuadro. Does not apply: cuenta la emergencia, y no suma personas.
5. Mañana escribirán otra cosa. Fixed: lo que no se entiende sigue saliendo en el aviso de la corrida, con su cuenta.

### La revisión de los números grandes

1. Avisaría cada hora. Fixed: usa la misma incidencia y comenta solo cuando se suma uno.
2. Si la revisión falla, nadie lo sabría. Fixed: sin su lista, la corrida lo dice y la incidencia conserva lo anotado; antes la cerraba como resuelta (lo halló la revisión automática del PR).
3. Podría impedir que se envíe el documento. Fixed: va con `continue-on-error`; un dato que falta no frena los demás.
4. Un número en «s/d» por culpa de la institución también sale. Trade-off T695.
5. No ve lo que pasa en una página abierta. Does not apply: de eso se ocupa `regreso.js`.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T690 | La sesión sigue durando 12 horas | Una pantalla donde nadie ingresa se queda sin datos nuevos. Lo dice arriba, con lo que hay que hacer |
| T691 | En pantalla completa no se recarga: solo entra | El televisor sigue con el programa del día en que se abrió hasta que alguien lo recargue |
| T692 | Un cero vencido no se repite | Ese número dice solo «No llegó un dato más nuevo» |
| T693 | Los umbrales de lluvia valen 3 horas | La lectura puede ser de hace 3 horas; su hora va al lado |
| T694 | Los reportes recuperados entran al total de hoy | Suben los afectados por lluvias sin que haya pasado hoy. El nombre ya dice «al menos» y desde qué día |
| T695 | La incidencia nombra todo número en «s/d», sea de quien sea la falla | Puede nombrar dos veces la misma causa: el número y su fuente |
| T696 | Quien ya había puesto una de las cinco cifras a mano ve que se quitó | Tiene que elegir la del COEN, que es un mínimo y no el acumulado |

Not reviewed by DOM, SRE, QRE or UX: los revisa quien aprueba el PR.
