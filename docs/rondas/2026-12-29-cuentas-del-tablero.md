# 2026-12-29 · Cuentas y accesos desde la consola del Tablero

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las cuentas vivían solo en el secreto `TABLERO_USERS`: cambiar una pedía entrar a Cloudflare y publicar de nuevo, todas veían todo y no se sabía quién era quién. Falla pasada que toca: un despliegue anterior sigue abierto con la misma base (la ingesta ya lo rechazaba) | `en la dirección de un despliegue no se entra, no se abre una invitación ni sirve una sesión; lo público sí se lee` |
| R1 | El propietario pidió ver quién tiene acceso, dar permisos por pantalla y sin lo interno, accesos temporales, nombre y correo para el registro, y desde dónde entra cada cuenta. Papeles: SEC, PRL, UXA, QRE | `test_de_la_cuenta_nueva_al_primer_ingreso` |
| R2 | OWASP ASVS 5.0, NIST SP 800-63B-4, el reglamento de la Ley 29733 y la documentación de Cloudflare; abajo | Ninguna: es lectura |
| R3 | Tres rutas comparadas; abajo | `una fila en la tabla con el nombre de una cuenta de rescate no la reemplaza` |
| R4 | Abajo, con lo que hallaron las dos revisiones de pillb1 | Las pruebas que se nombran |
| R5 | Servidor `tablero-cuentas*.js`, `tablero-invitaciones.js`, `tablero-ingresos.js`; consola `tablero-cuentas-*.js` y `acceso.html`; Tablero `acceso.js` | `js/tablero_cuentas.test.mjs`, `js/tablero-acceso.test.mjs` |
| R6 | Cada pantalla sola, con y sin lo interno, y cuatro mezclas, en teléfono y en computadora; todas las combinaciones de permisos contra la salud del personal; cambios al código a mano para ver si una prueba falla | `test_solo_sus_pestanas_y_ninguna_puerta_que_no_abre`, `la consola avisa justo cuando la cuenta la puede leer de verdad, en todas las combinaciones de permisos` |
| R7 | T580 a T589 | Ver abajo |
| R8 | Falta: contar las filas de `auditoria` antes de publicar, ver que Cloudflare entregue ciudad y red en el sitio publicado, y que una persona de afuera cree una cuenta sin ayuda | Ninguna: se hace al publicar |

## Qué dicen las fuentes

- **ASVS 5.0** (OWASP): quien administra no conoce la contraseña de nadie (6.4.6); al quitar el acceso se cierran las sesiones (7.4.2); un cambio de permisos vale enseguida (8.3.2); los cambios delicados piden la contraseña otra vez (7.5.1); se anotan los ingresos, buenos y fallidos (16.3.1).
- **Reglamento de la Ley 29733** (DS 016-2024-JUS): art. 46, manejo de accesos, revisión al menos cada seis meses y registros por dos años o más; la ubicación y los identificadores en línea son datos personales. Es lectura nuestra, no de un abogado.
- **Cloudflare**: el cortafuegos, el límite de solicitudes y el modo contra robots son de una zona, y `pages.dev` no lo es nuestra. Access sí puede ir delante de `pages.dev`; en el plan gratuito guarda sus registros 24 horas.

## Decision red team

**1. Cloudflare Access con grupos.** Descartada como única puerta: (1) no sabe de pantallas; (2) no sabe de lo interno; (3) sus registros duran 24 horas en el plan gratuito; (4) da un acceso que solo se ve fuera del sitio; (5) quien administra el Tablero necesitaría entrar a Cloudflare, que es lo que se quería evitar. Sigue siendo un buen segundo candado.

**2. Que el sitio reescriba el secreto.** Descartada: (1) pide guardar en el sitio una llave que administra Cloudflare; (2) quien tome el sitio tomaría la cuenta de Cloudflare; (3) cada cambio espera otra publicación; (4) dos cambios a la vez se pisan; (5) no deja historial.

**3. Una tabla al lado del secreto** (elegida). Cómo puede fallar:

1. Alguien toma una cuenta que administra y deja afuera a los demás. Fixed: las de rescate no se cambian desde el sitio, y nadie cambia la suya (`sin cuentas de rescate, siempre queda alguien que administra sin plazo`).
2. Una cuenta de rescate con una fila vieja en la tabla no podía entrar (503). Lo halló pillb1. Fixed (`una fila en la tabla con el nombre de una cuenta de rescate no la reemplaza`, que ahora sí ingresa).
3. Una cuenta suspendida entra por un despliegue anterior. Fixed: esta versión no atiende ahí y la base rechaza a la anterior; el disparador se repone solo (`si alguien quitó el disparador para volver atrás, la limpieza de cada hora lo repone`).
4. Se da la salud del personal sin querer. La plantilla «Administra» la abría: lo halló pillb1. Fixed (`de las plantillas, solo «Solo ver, todo» la abre: administrar no, y una cuenta nueva no empieza viéndola`, `test_dar_la_salud_del_personal_se_avisa_antes_y_queda_a_la_vista`).
5. La vista guardada en el navegador muestra lo que la cuenta ya no incluye. Fixed (`test_el_permiso_manda_sobre_la_vista_guardada_y_no_la_borra`, `test_al_quitarle_lo_interno_desaparece_en_la_consulta_siguiente`).
6. Una ventana abierta conservaba las cifras internas después de quitarlas: lo halló pillb1. Fixed (`test_la_ventana_abierta_con_datos_internos_se_cierra_si_se_le_quitan`).
7. Un dato que no se envía se lee como «nadie reportó». Fixed (`con solo «Lo que viene», un bloque del que no se envían datos no cuenta como vencido`).

## Compensaciones

- **T580.** En `demo`, dar acceso a la salud del personal lo hace una sola persona que administra: la consola lo avisa, lo marca en la lista y lo anota. Con datos reales debería aprobarlo otra, como pidió pillb1; mientras eso no exista, el servidor no la da a nadie desde la consola (`en demostración la da una sola persona; con datos reales, ninguna, ni al crear ni al cambiar`). Se cede que, en modo real, un acceso urgente a esos totales pasa por Cloudflare. Una cuenta de la consola que la tenga desde `demo` queda cerrada al pasar a `real`, hasta que se le quite (`con datos reales, la cuenta de la consola que ya la leía queda cerrada hasta que se le quita`).
- **T581.** Nombre y correo son opcionales, cada uno por separado. Primero fueron obligatorios, porque el propietario los pidió para el registro; son datos personales reales aunque el Tablero esté en `demo`, y al decidir la publicación eligió que no se exijan. Se cede que, sin nombre, la lista y el registro solo dicen el usuario: quien administra debe saber de quién es. Se borran dos años después de la baja (`el nombre y el correo son opcionales: cuatro cuentas con uno, otro, los dos o ninguno conviven`).
- **T582.** No hay segundo factor. Lo compensan contraseñas de 16 caracteres al azar, el bloqueo, la contraseña otra vez a los 15 minutos y el aviso de país nuevo. Access lo agrega con un ajuste.
- **T583.** El sitio no envía correos: quien administra manda la invitación. Quien abra el enlace primero se queda con la cuenta; por eso sirve una vez y 72 horas.
- **T584.** Lo externo va entero a cualquier pantalla: no se puede dar «solo lluvia». Son datos ya publicados, y una alerta no se esconde.
- **T585.** «Editar» y «cargar» son el mismo permiso, por área: cada guardado es una revisión que queda, y nada se borra.
- **T586.** El lugar de un ingreso es aproximado y se compara solo con los últimos 30 días, que es lo que se guarda. Avisa y no bloquea.
- **T587.** Si no se puede anotar que alguien miró una pantalla, se sigue: en plena emergencia el Tablero no se apaga porque se llenó el cupo del registro.
- **T588.** Ya no se puede entrar en la dirección de un despliegue, tampoco para probar una versión antes de publicarla. Se prueba en el equipo de quien la hace.
- **T589.** Quien sabe un usuario puede bloquearle el ingreso 15 minutos con intentos fallidos. Ya era así. Y la consola de lugares (`GEO_USERS`) sigue con sus propias cuentas.

## Revisión

pillb1 revisó el servidor dos veces en `01b7c156` y otras en `f6452690` y `b894ad46`, con la pestaña «Cuentas» y la invitación, y las pantallas por cuenta en `a525e1de`. Está hecho todo lo que pidió.
