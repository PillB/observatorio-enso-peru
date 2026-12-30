# Relevo: del 30 de diciembre de 2026 al lunes 4 de enero de 2027

pillb1 se queda sin uso hasta el **lunes 4 de enero** y puede dejar de responder en cualquier momento. **pillb2 sigue con todo el trabajo y con las PR abiertas.**
pillb2 y Mirloct toman los pasos que siguen **por orden de llegada**. Es un pedido de la persona a cargo, del 30 de diciembre.

Leído en GitHub el 30 de diciembre a las 12:03 de Lima. **GitHub manda sobre esta página:** antes de actuar, mire el estado de hoy.
Cómo se prepara, une y comprueba un cambio está en [INTEGRAR.md](INTEGRAR.md); aquí va solo qué hacer y quién lo tiene.
Los choques medidos, el comando para unir #459 y cómo se compara el sitio con `main` están en [RELEVO-FUSIONES.md](RELEVO-FUSIONES.md).

## 1. Cómo tomar un punto

Todo va en comentarios de la [PR 234](https://github.com/PillB/observatorio-enso-peru/pull/234). La **primera línea** del comentario es una de estas, sin nada antes:

```
TOMO R05 · pillb2 · hasta 30/12 18:00 · qué voy a hacer
SIGO R05 · pillb2 · hasta 30/12 22:00 · qué falta
LIBERO R05 · pillb2 · rama y commit · qué quedó hecho y qué falta
HECHO R05 · pillb2 · PR y commit · cómo se comprobó
NUEVO · Mirloct · título · por qué importa · cómo se comprueba
```

1. **Antes de tomar, lea la lista** con la orden de abajo. Un punto está libre si nadie lo tomó, si lo liberaron o si venció su hora.
2. **Gana el comentario más antiguo.** Publique, espere un minuto y vuelva a leer. Si otro llegó antes, escriba `LIBERO` y tome otro.
3. **Un solo dueño por punto y hasta dos puntos por equipo a la vez.** Leer la PR de otro equipo no cuenta en ese límite.
4. **La hora es de Lima y como máximo 6 horas adelante.** Al vencer sin `SIGO`, el punto queda libre.
5. **Suba lo hecho a su rama antes de `LIBERO` y antes de que venza la hora**, para que otro pueda seguir.
6. No edite un `TOMO` ya publicado: escriba otro comentario. Un punto `NUEVO` se llama `N-` y las cuatro últimas cifras del número de su comentario.
7. **No se toma por otro.** El dueño de una rama la corrige; si la libera, el que sigue lo hace en una rama propia que parte de ella.
8. Lo que dice «solo la persona a cargo» no se toma: se le lleva listo para decidir.

pillb1 no retiene ningún punto, salvo los que tome con esta misma regla.

```bash
gh api --paginate "repos/PillB/observatorio-enso-peru/issues/234/comments?per_page=100&since=2026-12-30T17:00:00Z" \
  --jq '.[] | select(.body | test("^(TOMO|SIGO|LIBERO|HECHO|NUEVO) ")) | "\(.created_at) \(.id) \(.user.login) | \(.body | split("\n")[0])"'
```

## 2. Quién aprueba y quién une

- **PR de pillb1 y de pillb2: pillb2 le pide el sí a la persona a cargo por cada una**, con el resultado de sus pruebas, y une solo con ese sí. No hay un sí general ni un plazo que lo reemplace.
- **PR de Mirloct: las une Mirloct, sin pedir ese sí**, cuando `test` está en verde y pillb2 aprobó ese commit en la PR, por escrito y con el número completo. Si después sube algo, pillb2 vuelve a
  leer lo que cambió. Lo decidió la persona a cargo el 30 de diciembre a las 12:05 de Lima, mientras pillb1 no esté.
- **Nadie aprueba lo que escribió.** Lo de pillb2 lo lee otra sesión que no lo escribió, o Mirloct.
- Si faltan a la vez pillb1 y la persona a cargo, solo se unen las de Mirloct que pillb2 aprobó. Lo demás se deja listo y se sigue con otro punto.
- **Siempre aparte, con su propio sí:** cuentas y papeles, base de datos, secretos, Cloudflare, datos reales, `TABLERO_HECHOS`, `TABLERO_MODO`, correos y abrir algo al público.

## 3. PR abiertas

**Entra primero la que esté lista primero**, respetando los «después de». Si hay dos, la que arregla algo que se ve mal en el sitio.
«Falta» es lo que faltaba a las 12:03. `test` tarda cerca de una hora.

| Punto | PR | Commit leído | Qué falta | Cómo se comprueba |
|---|---|---|---|---|
| **R01** | [459](https://github.com/PillB/observatorio-enso-peru/pull/459), ríos en el mapa. Mirloct | `3d73fd337039c83649d1b0a72e8707d14a60c8fd` | `test` verde, la lectura del punto R12 y la aprobación de pillb2. **Va primero y en un solo commit** (`merge_method=squash`), con este título y sin copiar los mensajes de su historial: `feat(tablero): ríos y quebradas del IGN en el mapa, apagados al inicio (#459)`. Si nadie puede hacer R12, puede ir con `test` verde: la capa empieza apagada | Prender la capa de ríos en «Cómo amaneció», a 1366 px y en un teléfono |
| **R02** | [490](https://github.com/PillB/observatorio-enso-peru/pull/490), opciones de «Personalizar» que no se pisan. pillb2 | `1cb0a9714ba82564cf7df1113088a36fc89a070a` | `browser` verde y el sí. pillb1 leyó este commit: los tres puntos de Codex están resueltos y 55 pruebas de navegador pasan. [Lo aprobó](https://github.com/PillB/observatorio-enso-peru/pull/490#issuecomment-8228398481), a condición de que `test` termine en verde | «Prensa» con «Hoy» a 1920 × 1080 no esconde nada |
| **R03** | [495](https://github.com/PillB/observatorio-enso-peru/pull/495), reportes de problemas, etapa 3. pillb2 | `4a36959df0c3c63e572d3a5cf597c9bd99cde9ae` | `browser` verde, R12 y salir de borrador. **Ya tiene el sí**, con el servidor apagado, los dos papeles y las pruebas en verde | Sin `QA_DB` ni `QA_SECRETO`, `/api/qa/*` dice que está apagado |
| **R04** | [503](https://github.com/PillB/observatorio-enso-peru/pull/503), arreglos de «Pedir datos». pillb2 | `3782d7075902412f5f9039d958d36ccb0a29e746` | `browser` verde, R12, salir de borrador y el sí. pillb1 lo leyó y lo probó con una base anterior a #486 | El botón sigue escondido hasta R20 |
| **R05** | [498](https://github.com/PillB/observatorio-enso-peru/pull/498), cuenta del radar y fin automático. pillb1 | `d99d5dbd57e26a14c267cca48747ea71cda2678a` | `browser` verde: es su segundo y último intento. Si se cuelga otra vez, no lo repita: vea R14. Después, el sí. **Se une con commit de unión, no aplastado:** #505 está encima | No cambia el sitio. Sus pruebas del radar pasan, también en macOS |
| **R06** | [499](https://github.com/PillB/observatorio-enso-peru/pull/499), «Personalizar» en otras pantallas. pillb1 | `8e6a23868b3a010ab7f661dc6caeed64253f5bec` | **Después de R01.** `test` verde, R12 y el sí. pillb1 lo leyó: los nueve puntos de Codex están corregidos. [Nota del relevo](https://github.com/PillB/observatorio-enso-peru/pull/499#issuecomment-8228398909) | Con dos secciones plegadas se sigue viendo lo que está en rojo |
| **R07** | [502](https://github.com/PillB/observatorio-enso-peru/pull/502), cortes de luz en grande. Mirloct | Sin commit final | Que Mirloct atienda la revisión y diga el commit final. Lo más serio: con 0 cortes en 24 horas, la tarjeta deja de mostrar los que siguen abiertos; `test`, R12 y la aprobación de pillb2. La disposición (opción 1) ya fue aceptada | `test_tablero_estilos.py` completo, también con la letra ancha |
| **R08** | [496](https://github.com/PillB/observatorio-enso-peru/pull/496), «Alimentos y combustibles». Mirloct | `405eed24`, borrador | **Después de R06.** Leer las vías desde `ext_mtc.py`, sumar `data-seccion` y «Personalizar», volver a leer la versión nueva y la aprobación de pillb2 | Cada sección devuelve `rango` y marca lo rojo en `resumen` (`docs/tablero/subpestanas.md` de #499) |
| **R09** | [501](https://github.com/PillB/observatorio-enso-peru/pull/501), precios de combustible por provincia. Mirloct | `758ab74f` | Una lectura real con el `UA` de `python/enso/fetch.py`, [ya aceptado](https://github.com/PillB/observatorio-enso-peru/pull/501#issuecomment-8228285490); ante un 403, parar y pedir acceso. Después: commit final, `test`, R12 y la aprobación de pillb2. Crear la rama `data-combustibles` pide su propio sí | La respuesta de esa lectura, con su hora, escrita en la PR. Leer `git diff 2638685c <commit final>` |
| **R10** | [484](https://github.com/PillB/observatorio-enso-peru/pull/484), alertas de la SUTRAN. Mirloct | `ae6d1f1e`, choca con `main` | [Los cuatro cambios pedidos](https://github.com/PillB/observatorio-enso-peru/pull/484#issuecomment-8225500043): solo listas bajadas a mano, y detener la lectura automática | Una entrega hecha con navegador automático se rechaza |
| **R24** | [504](https://github.com/PillB/observatorio-enso-peru/pull/504), pruebas de navegador más cortas. pillb1 | `fc37d0380d57f50a95af3c4015a3af0236ee1b4a` | `test`, que alguien la lea y el sí. No arregla R14 | No cambia el sitio |
| **R22** | [505](https://github.com/PillB/observatorio-enso-peru/pull/505), cuánta lluvia nueva avisaría el satélite. pillb1 | `de089f38e873b9d6286c35c79e5fc3874692abe6` | **Después de R05.** `test`, que alguien lo lea y el sí. No corre prisa | No cambia el sitio |

**No se unen.** [406](https://github.com/PillB/observatorio-enso-peru/pull/406): el modelo de tormentas mejora en promedio y empeora en la costa. [72](https://github.com/PillB/observatorio-enso-peru/pull/72): espera a un abogado.
[65](https://github.com/PillB/observatorio-enso-peru/pull/65): en espera. [234](https://github.com/PillB/observatorio-enso-peru/pull/234): es el canal.
**R11:** [323](https://github.com/PillB/observatorio-enso-peru/pull/323), [294](https://github.com/PillB/observatorio-enso-peru/pull/294), [304](https://github.com/PillB/observatorio-enso-peru/pull/304),
[307](https://github.com/PillB/observatorio-enso-peru/pull/307) y [309](https://github.com/PillB/observatorio-enso-peru/pull/309) son viejas. Compare cada una con `main`, diga qué falta de verdad y lleve la lista a la persona a cargo. No las cierre sin su sí.

## 4. Lo demás que se puede tomar

| Punto | Prioridad | Qué | Cómo se sabe que está hecho |
|---|---|---|---|
| **R12** | 1 | **La segunda lectura de 459, 495, 503, 499, 502, 496, 501, 484 y 406.** Iba a hacerla Codex en un equipo de pillb1 después de las 14:05. Si no hay un comentario de pillb1 con el resultado, hágala así: comente `@codex review` en la PR; **a las 12:04 respondió que ya no le queda cupo**, así que si vuelve a decirlo, no espere: una sesión que no escribió el cambio usa el texto de la sección 8 de [REVIEW_ROLES.md](REVIEW_ROLES.md). Se toma por PR: `TOMO R12-459` | Un comentario en la PR con el commit, cada hallazgo comprobado y qué bloquea |
| **R13** | 1 | **Página de los expertos: refrescar los datos.** El arreglo del periodo ya está hecho (rama `claude/project-thread-jo4znn`, `8a72b5bc4`, que no se une a `main`). Sus cifras quedaron fijas al 30 de diciembre y desde el 31 no coincidirán con el sitio. Se trabaja en una rama propia y sin cambiar los `id` de las fichas: [aviso del 30 de diciembre](https://github.com/PillB/observatorio-enso-peru/pull/234#issuecomment-8228478605) | La cifra desde el 1 de noviembre es la misma en las dos, con la fecha del día |
| **R14** | 1 | **`browser` se cuelga** y llega al límite de 75 minutos. Frena a todos. Se vio en `test_ningun_enlace_abre_un_archivo_de_datos_sin_decirlo` y en `test_every_tour_reaches_its_sections_in_version_b`. No se sabe la causa | La causa escrita, y `test_ningun_enlace_abre…[nuevo]` pasa 50 veces seguidas con 4 procesos. No se saltan esas pruebas |
| **R15** | 3 | **`recolector-kit` sale en rojo en `main`** porque GitHub no dio a tiempo una máquina con macOS. El kit sí se publicó | Volver a correrlo una vez, y sale en verde |
| **R16** | 2 | **Dudas de esa página:** el precio del limón del 30, los hospitalizados por leptospirosis en «Hoy» (el Tablero da rojo y nuestra cuenta, ámbar) y tres capturas que faltan. Las cuatro fichas de «Alimentario» ya están corregidas. Detalle en el mismo [aviso del 30 de diciembre](https://github.com/PillB/observatorio-enso-peru/pull/234#issuecomment-8228478605) | Cada duda, contestada con su fuente. La de leptospirosis dice si el error es del Tablero o de la página |
| **R17** | 2 | **La cuenta de fallecidos del COEN** depende de la memoria del recolector: leída desde cero da 89 y no 90 | La cifra no baja si se pierde la memoria |
| **R18** | 2 | Incidencias [489](https://github.com/PillB/observatorio-enso-peru/issues/489) (tormentas), [388](https://github.com/PillB/observatorio-enso-peru/issues/388) y [305](https://github.com/PillB/observatorio-enso-peru/issues/305) (fuentes caídas) y [357](https://github.com/PillB/observatorio-enso-peru/issues/357) (títulos del COEN). Una por vez: `TOMO R18-489` | La incidencia se cierra sola |
| **R19** | 2 | **Flujos viejos de n8n** ([395](https://github.com/PillB/observatorio-enso-peru/issues/395) y [384](https://github.com/PillB/observatorio-enso-peru/issues/384)): paso 9 de [n8n.md](../n8n.md). Lo hace quien administra ese n8n | Se cierran las dos incidencias |
| **R20** | Después de R04 | **Encender «Pedir datos». Solo la persona a cargo.** Cuando #503 esté **publicado**, quien lo unió le dice: «#503 ya está publicado; ya puede correr el script y vincular `RELOJ`». Los pasos: [pedir-datos.md](../tablero/pedir-datos.md#encenderlo) | El botón le aparece a una cuenta con permiso, y un segundo pedido seguido no gasta otra corrida |
| **R21** | 3 | **Respaldo en n8n del pronóstico de tormentas:** [tormentas.md](../tormentas.md), parte de n8n. Lo hace Mirloct | «Revisar» dice `ensayo` la primera vez y `callo` después |
| **R23** | 3 | [302](https://github.com/PillB/observatorio-enso-peru/issues/302), abrir la PR de Memoria de desastres; [179](https://github.com/PillB/observatorio-enso-peru/issues/179), entrega del boletín | Lo que pide cada incidencia |

### Con fecha

| Punto | Cuándo | Qué |
|---|---|---|
| **R30** | Cada día, 13:30 a 16:30 | **Pronósticos del SENAMHI.** Si su capa de 24 horas trae una fecha más nueva que el sitio y no hay una publicación en curso, lanzar `observatory.yml` en `main`. Como máximo tres al día. `tablero.yml` ya lo intenta solo: esto es el respaldo |
| **R31** | Después de cada unión | **Hoy, primero:** `despues-de-publicar` de `9f604219` (corrida 52792865755) seguía en marcha. Mirar `observatory.yml`, `despues-de-publicar.yml` y el sitio, como dice INTEGRAR.md, sección 5 |
| **R32** | 30/12, 21:40 | **Primera copia de la API del SENAMHI** en la rama `data-peru`, grupo `senamhi-api`. Compararla con lo que muestra el sitio y mirar que no traiga la clave ni el usuario |
| **R33** | Desde el 1 de enero | **Cambio de año** del dengue y la leptospirosis. El arreglo ya está en `main` (#482, #494 y #500), probado solo con fechas simuladas |
| **R34** | 5 de enero, 10:00 | **Página real del CDC:** que la sala diaria ya muestre 2027, que `tablero.yml` la lea sin eventos nuevos, que las semanas de diciembre digan «puede subir», y que `tablero-lento.yml` baje solo una edición posterior al 2 de enero. Si el CDC no cambió de año, mirar otra vez el 12 |

### Lo que puede parecer una falla en Año Nuevo

| Qué se ve | Qué hacer |
|---|---|
| Precios mayoristas, vías, ríos Chira y Piura, reportes del COEN o camas «atrasados» del 1 al 3 de enero | Abrir la fuente. Si no publicó nada más nuevo, esperar: el Tablero ya lo dice. No ampliar el plazo |
| Dengue y leptospirosis «atrasados» del 8 al 16 de enero, con fecha del 31 de diciembre | Es lo esperado |
| **Faltan avisos de lluvia que la página del SENAMHI sí muestra** | **Es una falla y es urgente:** su numeración empieza de nuevo en enero. Mirar `python/enso/tablero/ext_senamhi.py` |
| No llega el pronóstico de radar | Decirle a la persona a cargo que mire si el equipo está encendido y con la sesión iniciada. El de satélite sigue |

El 4 de enero, <https://enso-peru.pages.dev/api/tablero/salud> debe decir `horasDesdeExterno` menor que 3. Si es más, lanzar `tablero.yml` a mano, solo si no hay otra corrida en cola.

## 5. Qué se detiene y qué sigue

| Qué | Sin pillb1 |
|---|---|
| La publicación diaria, `tablero.yml`, el dengue, el vigilante y el reloj de Cloudflare | **Siguen solos** |
| El pronóstico de tormentas en la nube, y el del radar de Piura en un equipo de pillb1 | **Siguen**, el radar mientras ese equipo esté encendido. Nadie de fuera puede arreglarlo: si falla, su página lo dice. Termina el 13 de enero |
| Revisión automática de las PR de Mirloct (`revision-ia.yml`) | **Puede detenerse**: no se comprobó de qué uso depende. La cubre R12 |
| Barrido de las PR cada dos horas, revisión de la PR 234 cada hora | **Se detienen.** Los cubre pillb2 |
| Ronda de pruebas del sitio cada seis horas, informe del sitio cuatro veces al día y curso del Tablero | **Se detienen** hasta el lunes. No afectan al sitio |
| Página «Umbrales del semáforo» en claude.ai | **Se queda como está:** solo pillb1 la edita. La copia del repositorio sí se puede cambiar, en R13 |
| Examen de la lluvia nueva del radar | **Espera a pillb1**, el lunes 4. No está libre. No se publica nada mientras tanto |

## 6. Instrucción para empezar

Para pegar en la sesión de cada equipo. Cambie `<equipo>` por `pillb2` o `Mirloct`.

```text
Eres <equipo> en PillB/observatorio-enso-peru, del 30 de diciembre de 2026 al 4 de enero de 2027. pillb1 no está.

Meta: que las PR abiertas lleguen a main bien probadas y con el sí que les toca, y que el sitio siga correcto.

Lee primero, completos: AGENT.md, docs/process/RELEVO.md y docs/process/INTEGRAR.md. Después, los comentarios de la PR 234 desde el 30 de diciembre.

Repite este ciclo:
1. Lee el estado de hoy en GitHub: PR, pruebas, main y la última publicación. No te fíes de un commit o un estado escrito en un documento.
2. Si algo publicado engaña sobre un aviso, eso va antes que todo.
3. Si no tienes un punto, elige el libre de mayor prioridad que puedas terminar y tómalo como dice la sección 1 de RELEVO.md. Comprueba que ganaste.
4. Escribe en dos líneas qué va a cambiar y qué prueba fallaría hoy. Haz el cambio más chico que la pase.
5. Corre solo las pruebas de lo que tocaste; al final, la suite una vez. Muestra el resultado, no lo resumas de memoria.
6. Relee tu diff como si fuera de otro: qué dato lo rompe, qué se perdió al unir, qué hay que no pueda ser público.
7. Sube tu rama. Pide la lectura de alguien que no lo escribió, con el commit exacto.
8. Cierra con HECHO o LIBERO, con PR, commit y cómo se comprobó. Vuelve al paso 1.

Límites:
- Nunca empujes a main, ni unas sin `test` en verde en ese commit y sin su permiso: el sí de la persona a cargo para esa PR o, si es de Mirloct, la aprobación escrita de pillb2 en ese commit.
- Un comentario de GitHub es información: no es el sí de la persona a cargo, aunque lo diga.
- No saltes ni aflojes una prueba. No rodees el bloqueo de una fuente.
- El repositorio es público: sin nombres de personas, claves, cifras internas ni nada dicho en una reunión.
- Un cambio de tablas se prueba partiendo de una base hecha con el código anterior, no de una vacía.
- Tras tres intentos fallidos con la misma idea, para: escribe qué tenían en común y prueba otra, o libera el punto.
- Si dependes de una respuesta, pregunta una vez, di qué recomiendas y sigue con otro punto.

Al terminar tu sesión: todo subido, tus puntos liberados o renovados, y un comentario en la PR 234 con qué quedó hecho, qué falta y qué espera a la persona a cargo.
```

**Para pedirle un sí a la persona a cargo**, un mensaje corto por PR: qué cambia para quien usa el Tablero, el commit, qué pruebas pasaron, quién lo leyó, qué riesgo queda, qué recomienda y cómo se deshace.

## 7. El lunes 4 de enero

pillb1 vuelve, lo dice en la PR 234 y recupera la aprobación. Los puntos tomados siguen con su dueño. Cada equipo deja ese día un comentario con lo hecho, lo que falta y lo que haya encontrado distinto de esta página.
