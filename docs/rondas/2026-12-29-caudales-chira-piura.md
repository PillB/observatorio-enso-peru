# 2026-12-29 · Los caudales del Chira y del Piura, en el tablero

Pedido del dueño: revisar qué fuentes públicas le faltan al tablero, probarlas en vivo y sumar las que sirvan, primero la más útil.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El tablero decía si un río pasó su umbral, pero no su caudal ni cuánto suelta Poechos. La ficha de cada sede ya sabía comparar un caudal en m³/s con el umbral acordado, y ninguna fuente se lo daba | Sin prueba: revisión de lo que existe |
| R1 | Sirve si trae el dato de hoy, de forma estable, con la hora de la medición y sin inventar un nivel | `test_los_caudales_y_poechos_son_los_del_informe` |
| R2 | 21 informes leídos, de 2017 a 2026: siempre las mismas 27 filas. El llenado de Poechos coincide con el que publica el SENAMHI | `test_un_informe_de_2017_se_lee_igual`, `test_poechos_cuadra_con_el_llenado_que_publica_el_senamhi` |
| R3 | Rutas comparadas: este informe; la capa del SENAMHI, que ya se usa y no trae el caudal; el registro del SIREED, que se comparó con el COEN y no se suma; los sismos del IGP y los mapas del SIGRID, que quedan para después | Sin prueba: comparación en `externo.md` |
| R4 | Nueve objeciones abajo | Las que nombra cada una |
| R5 | `ext_pechp.py`, su lugar en la corrida, su ritmo, el catálogo y el enlace en «Ríos y embalses» | `test_tablero_externo_pechp.py` |
| R6 | De 27 cambios puestos a propósito en el lector, las pruebas notaron 23. Los cuatro que se escaparon tienen ahora su prueba, y se notan los 27. Los tres cambios de formato que simula `deriva_tablero` en el CSV se notan | `test_poechos_puede_perder_agua`, `test_un_informe_sin_ningun_caudal_es_una_fuente_caida`, `test_lo_que_faltaba_sigue_faltando_cuando_el_informe_envejece`, `test_el_tablero_lo_lee_en_cada_corrida` |
| R7 | El informe del 28 de diciembre se contradice en Poechos: ese día la entrada sale sin dato. El servidor no manda su certificado intermedio | `test_si_las_cuentas_de_poechos_no_cuadran_no_se_publica_lo_que_entro`, `test_el_intermedio_que_el_servidor_no_manda_esta_en_el_archivo_y_llega_a_una_raiz_conocida` |
| R8 | Visto en pantalla de escritorio y de teléfono con el informe del 24 de diciembre. Sin verificar: a qué hora sale el informe cada día y si responde desde GitHub Actions. Not reviewed by DOM, DSV, UXA, QRE. Lo hizo un solo autor | Sin prueba: informe |

## Decision red team

Decisión: publicar los caudales sin nivel, una fila por punto. Otras rutas: ponerles un umbral propio, o dejar solo un enlace al informe.

1. Un número sin color puede no decirle nada a quien no conoce el río. Trade-off T490: no hay un caudal de desborde del Chira que se sostenga.
2. Una lluvia en blanco se leería como cero. Fixed: no sale, y el detalle dice cuántos puntos la traen, `test_una_lluvia_en_blanco_no_es_un_cero`.
3. Una cifra mal escrita por el operador llegaría a la pantalla. Fixed: la que no puede ser deja sin dato solo a su punto, `test_una_cifra_que_no_puede_ser_deja_sin_dato_solo_a_su_punto`, y Poechos se comprueba con sus propias cuentas. Gap: una equivocada pero posible no se nota.
4. El dato de las 07:00 se leería como el de ahora. Fixed: el nombre dice «a las 07:00» y va aparte el máximo de 24 horas.
5. Si el informe no llega, una sede con todo verde quedaría «sin dato» por una fuente que no da nivel. Fixed: su falta solo cuenta en la sede que acordó un umbral para ese punto, `el caudal del PECHP no trae nivel` en `tablero-contraste.test.mjs`. La misma prueba halló que un caudal bajo el umbral acordado se rotulaba «Sobre el umbral»; ya no.
6. Sumar un certificado al archivo podría debilitar la verificación. Does not apply: es un intermedio público que llega a una raíz ya conocida; sin él la conexión falla, y no se apaga nada.
7. El documento crece 15 kB y el tope de la prueba sube de 640 000 a 660 000 bytes. Trade-off T491.
8. El plazo de 36 horas se puso sin medir la hora de salida. Trade-off T492.
9. Por una cifra mala se perdía el informe entero (lo vio el otro equipo al revisar). Fixed: hasta dos quitan solo su punto; con tres se toma por cambio de formato, `test_dos_cifras_malas_son_de_su_punto_y_tres_un_cambio_de_formato`. En los 59 informes de noviembre y diciembre no hubo ninguna.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T490 | 2026-12-29 | Caudales sin nivel | Quien no conoce el río no sabe si 2 350 m³/s es mucho | Hay desbordes registrados con mucho menos de lo que se suele citar para el Chira; un umbral mal puesto da una calma falsa | Cuando un hidrólogo o el operador confirme un caudal por punto |
| T491 | 2026-12-29 | Hasta 32 filas más en cada corrida | El documento pesa más y la lista de ríos es más larga | La ingesta acepta 1,5 MB, y son los ríos de la zona más afectada | Si el documento real pasa de 1,3 MB |
| T492 | 2026-12-29 | Vence a las 36 horas de las 07:00 | Un informe que falta se nota recién a las 19:00 del día siguiente; desde las 13:00 la fila ya dice que el atraso es del PECHP | No se midió a qué hora sale | Con dos semanas de corridas |
| T493 | 2026-12-29 | Más de dos cifras imposibles en un informe lo descartan entero | Un día con tres errores sueltos del operador no se vería | Con las columnas cambiadas de sitio, los puntos donde los dos datos coinciden pasarían como buenos | Si pasa alguna vez |
